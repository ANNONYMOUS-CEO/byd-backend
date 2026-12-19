from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.bookings_service import active_package
from app.config import settings
from app.db import db
import asyncio

from app.notify import device_tokens, notify_in_app, push, send_email_batch, send_sms
from app.security import MANAGERS, current_staff, make_token
from app.utils import clean, first_name, new_id, now

router = APIRouter(prefix="/broadcasts", tags=["broadcasts"])

SEGMENTS = {
    "mine": "My customers",
    "all": "All customers",
    "package_active": "Customers with an active package",
    "package_expiring": "Packages ending in 30 days",
    "no_package": "Customers without a package",
}


async def resolve_segment(segment: str, user: dict, model: str = "") -> list[dict]:
    if segment != "mine" and user["role"] not in MANAGERS:
        raise HTTPException(403, "You can only broadcast to your own customers.")
    q: dict = {}
    if segment == "mine":
        q["staffId"] = user["_id"]
    if model:
        q["vehicles.model"] = model
    customers = [c async for c in db.customers.find(q)]
    if segment in ("package_active", "package_expiring", "no_package"):
        out = []
        soon = now() + timedelta(days=30)
        for c in customers:
            p = await active_package(c["_id"])
            if segment == "no_package" and not p:
                out.append(c)
            elif segment == "package_active" and p:
                out.append(c)
            elif segment == "package_expiring" and p:
                end = p["endDate"] if p["endDate"].tzinfo else p["endDate"].replace(tzinfo=soon.tzinfo)
                if end <= soon:
                    out.append(c)
        customers = out
    return customers


@router.get("/segments")
async def segments(user: dict = Depends(current_staff)):
    keys = ["mine"] if user["role"] not in MANAGERS else list(SEGMENTS.keys())
    models: set[str] = set()
    res = []
    for k in keys:
        res.append({"key": k, "label": SEGMENTS[k], "count": len(await resolve_segment(k, user))})
    async for c in db.customers.find({}):
        for v in c.get("vehicles", []):
            models.add(v["model"])
    return {"segments": res, "models": sorted(models)}


class BroadcastIn(BaseModel):
    segment: str
    model: str = ""
    subject: str
    body: str
    channels: list[str] = ["email", "push", "inapp"]


def render(text: str, c: dict) -> str:
    first = first_name(c.get("name")) or "there"
    return text.replace("{{name}}", first).replace("{{ownerId}}", c.get("ownerId", ""))


@router.post("")
async def send(body: BroadcastIn, user: dict = Depends(current_staff)):
    if body.segment not in SEGMENTS:
        raise HTTPException(400, "Unknown audience.")
    customers = await resolve_segment(body.segment, user, body.model)
    emails = []
    inapp = 0
    for c in customers:
        if "inapp" in body.channels:
            await notify_in_app(c["_id"], render(body.subject, c), render(body.body, c)[:240], f"/o/{c['ownerId']}", "broadcast")
            inapp += 1
        if "email" in body.channels and c.get("email") and c.get("consent", {}).get("marketing", True):
            unsub = f"{settings.PUBLIC_WEB_URL}/unsubscribe?t={make_token(c['_id'], 'unsub', 365)}"
            paragraphs = "".join(f"<p>{line}</p>" for line in render(body.body, c).split("\n") if line.strip())
            html = f"""<div style="font-family:Arial,sans-serif;max-width:560px;color:#111">
<div style="font-weight:bold;color:#0f766e;margin-bottom:12px">{settings.COMPANY_NAME}</div>
{paragraphs}
<p><a href="{settings.PUBLIC_WEB_URL}/o/{c['ownerId']}" style="background:#0f766e;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none">Open my account</a></p>
<p style="color:#888;font-size:11px">{settings.COMPANY_ADDRESS} · {settings.COMPANY_PHONE}<br>
<a href="{unsub}" style="color:#888">Unsubscribe from updates</a></p></div>"""
            emails.append({"to": c["email"], "subject": render(body.subject, c), "html": html})
    sent = await send_email_batch(emails) if emails else 0
    texted = 0
    if "text" in body.channels:
        phones = [(c.get("phone"), render(body.body, c)) for c in customers if c.get("phone") and c.get("consent", {}).get("marketing", True)][:300]
        for i in range(0, len(phones), 10):  # 10 at a time to stay within Twilio limits
            res = await asyncio.gather(*[send_sms(p, f"{body.subject}\n{t}") for p, t in phones[i:i + 10]])
            texted += sum(1 for r in res if r)
    pushed = 0
    if "push" in body.channels:
        pushed = await push(await device_tokens([c["_id"] for c in customers]), body.subject, body.body[:120])
    doc = {"_id": new_id(), "subject": body.subject, "body": body.body, "segment": body.segment, "model": body.model,
           "senderId": user["_id"], "senderName": user["name"], "recipients": len(customers),
           "emailsQueued": len(emails), "emailsSent": sent, "pushSent": pushed, "textsSent": texted, "inApp": inapp, "createdAt": now()}
    await db.broadcasts.insert_one(doc)
    return clean(doc)


@router.get("")
async def history(user: dict = Depends(current_staff)):
    q = {} if user["role"] in MANAGERS else {"senderId": user["_id"]}
    return [clean(b) async for b in db.broadcasts.find(q).sort("createdAt", -1).limit(100)]
