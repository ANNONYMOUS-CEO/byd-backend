from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.catalog import LEAD_STAGES
from app.db import db
from app.security import MANAGERS, current_staff
from app.utils import clean, now

router = APIRouter(prefix="/leads", tags=["leads"])


@router.get("")
async def list_leads(user: dict = Depends(current_staff)):
    q = {} if user["role"] in MANAGERS else {"$or": [{"staffId": user["_id"]}, {"staffId": None}]}
    out = []
    async for l in db.leads.find(q).sort("createdAt", -1).limit(500):
        c = clean(l)
        if l.get("staffId"):
            s = await db.users.find_one({"_id": l["staffId"]})
            c["staffName"] = s["name"] if s else None
        out.append(c)
    return out


class LeadPatch(BaseModel):
    stage: str | None = None
    staffId: str | None = None
    note: str | None = None
    claim: bool = False


@router.patch("/{lead_id}")
async def update_lead(lead_id: str, body: LeadPatch, user: dict = Depends(current_staff)):
    lead = await db.leads.find_one({"_id": lead_id})
    if not lead:
        raise HTTPException(404, "Lead not found.")
    upd, push = {}, {}
    if body.claim and not lead.get("staffId"):
        upd["staffId"] = user["_id"]
    if body.staffId and user["role"] in MANAGERS:
        upd["staffId"] = body.staffId
    if body.stage:
        if body.stage not in LEAD_STAGES:
            raise HTTPException(400, "Unknown stage.")
        upd["stage"] = body.stage
        upd["stageAt"] = now()
    if body.note:
        push["notes"] = {"text": body.note, "by": user["name"], "at": now()}
    ops = {}
    if upd:
        ops["$set"] = upd
    if push:
        ops["$push"] = push
    if ops:
        await db.leads.update_one({"_id": lead_id}, ops)
    return clean(await db.leads.find_one({"_id": lead_id}))


@router.post("/{lead_id}/convert")
async def convert(lead_id: str, user: dict = Depends(current_staff)):
    """Register the person behind a website form as a customer, in one tap."""
    from app.routers.customers import unique_owner_id
    from app.utils import new_id
    lead = await db.leads.find_one({"_id": lead_id})
    if not lead:
        raise HTTPException(404, "Lead not found.")
    if lead.get("customerId"):
        return {"customerId": lead["customerId"], "note": "Already registered."}
    existing = await db.customers.find_one({"phone": lead["phone"]})
    if existing:
        cid = existing["_id"]
    else:
        cid = new_id()
        await db.customers.insert_one({
            "_id": cid, "ownerId": await unique_owner_id(), "ownerIdHistory": [], "ownerIdChanged": False,
            "name": lead["name"], "phone": lead["phone"], "email": lead.get("email"), "address": "", "birthday": "",
            "notes": f"From website: {lead.get('type')} {lead.get('model', '')}".strip(),
            "consent": {"marketing": False, "at": now(), "by": user["_id"]}, "vehicles": [],
            "interest": lead.get("model"), "staffId": user["_id"], "cardStatus": "active", "createdAt": now(),
            "createdBy": user["_id"]})
    await db.leads.update_one({"_id": lead_id}, {"$set": {"customerId": cid, "staffId": lead.get("staffId") or user["_id"]}})
    return {"customerId": cid}
