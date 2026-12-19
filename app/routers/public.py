"""Everything the public website and the windscreen QR can reach without signing in."""
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, EmailStr

from datetime import datetime

from app.bookings_service import create_booking
from app.catalog import SERVICES, STATUS_LABELS
from app.config import settings
from app.db import db
from app.notify import notify_in_app, send_sms
from app.realtime import emit_to
from app.routers.customers import qr_png
from app.security import decode_token
from app.utils import clean, first_name, new_id, normalise_owner_id, now

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/company")
async def company():
    return {"name": settings.COMPANY_NAME, "phone": settings.COMPANY_PHONE, "whatsapp": settings.COMPANY_WHATSAPP,
            "address": settings.COMPANY_ADDRESS, "mapsUrl": settings.COMPANY_MAPS_URL}


@router.get("/vehicles")
async def vehicles():
    return [clean(v) async for v in db.vehicles.find({"published": True, "status": {"$ne": "sold"}}).sort("featured", -1)]


@router.get("/vehicles/{vid}")
async def vehicle(vid: str):
    v = await db.vehicles.find_one({"_id": vid, "published": True})
    if not v:
        raise HTTPException(404, "Vehicle not found.")
    return clean(v)


@router.get("/packages")
async def packages():
    return [clean(p) async for p in db.package_plans.find({"active": True}).sort([("durationMonths", -1), ("price", -1)])]


@router.get("/services")
async def services():
    return SERVICES


class LeadIn(BaseModel):
    type: str = "contact"   # test_drive, quote, video_walkaround, package, trade_in, service, contact
    name: str
    phone: str
    email: EmailStr | None = None
    model: str = ""
    vehicleId: str = ""
    preferredDate: str = ""
    message: str = ""
    source: str = "website"


LEAD_LABELS = {"test_drive": "Test drive", "quote": "Quote request", "video_walkaround": "Live video walkaround",
               "package": "Package enquiry", "trade_in": "Trade-in", "service": "Service enquiry", "contact": "Enquiry"}


@router.post("/leads")
async def new_lead(body: LeadIn, request: Request):
    ip = request.client.host if request.client else "?"
    recent = await db.leads.count_documents({"ip": ip, "createdAt": {"$gte": now() - timedelta(hours=1)}})
    if recent >= 10:
        raise HTTPException(429, "Too many requests. Please call us instead.")
    doc = {"_id": new_id(), **body.model_dump(), "stage": "new", "staffId": None, "notes": [], "ip": ip,
           "createdAt": now()}
    await db.leads.insert_one(doc)
    label = LEAD_LABELS.get(body.type, "Enquiry")
    payload = {"lead": clean(doc), "title": f"New lead: {label}", "body": f"{body.name} · {body.model or body.phone}"}
    for role in ("sales", "manager", "md"):
        await emit_to(f"role:{role}", "lead:new", payload)
    async for u in db.users.find({"role": {"$in": ["sales", "manager", "md"]}, "active": True}):
        await notify_in_app(u["_id"], payload["title"], payload["body"], "/ops/leads", "lead")
    return {"ok": True, "message": "Thank you. Our team will contact you shortly."}


async def _find_owner(owner_id: str) -> dict | None:
    oid = normalise_owner_id(owner_id)
    return await db.customers.find_one({"$or": [{"ownerId": oid}, {"ownerIdHistory": oid}]})


@router.get("/o/{owner_id}")
async def owner_public(owner_id: str, request: Request):
    """What a stranger sees after scanning a windscreen sticker: almost nothing personal."""
    c = await _find_owner(owner_id)
    if not c:
        raise HTTPException(404, "This code is not active.")
    await db.scan_log.insert_one({"_id": new_id(), "ownerId": c["ownerId"], "ip": request.client.host if request.client else "?",
                                  "kind": "public", "at": now()})
    # No name, phone, plate or model here: this is what anyone scanning a windscreen sees.
    return {"ownerId": c["ownerId"], "company": settings.COMPANY_NAME,
            "redirectFrom": normalise_owner_id(owner_id) if normalise_owner_id(owner_id) != c["ownerId"] else None}


@router.get("/o/{owner_id}/qr.png")
async def owner_qr(owner_id: str):
    c = await _find_owner(owner_id)
    if not c:
        raise HTTPException(404, "Not found")
    return qr_png(f"{settings.PUBLIC_WEB_URL}/o/{c['ownerId']}")


class ContactOwner(BaseModel):
    reason: str        # lights_on, blocking, window_open, alarm, other
    message: str = ""


REASONS = {"lights_on": "Your car's lights are on.", "blocking": "Your car is blocking someone. Please move it.",
           "window_open": "A window on your car is open.", "alarm": "Your car alarm is going off.",
           "other": "Someone near your car sent you a message."}


@router.post("/o/{owner_id}/contact")
async def contact_owner(owner_id: str, body: ContactOwner, request: Request):
    """Anonymous message to the owner. Neither side sees the other's number."""
    c = await _find_owner(owner_id)
    if not c:
        raise HTTPException(404, "This code is not active.")
    ip = request.client.host if request.client else "?"
    recent = await db.owner_messages.count_documents({"ip": ip, "at": {"$gte": now() - timedelta(hours=1)}})
    if recent >= 3:
        raise HTTPException(429, "Message limit reached. Please try later.")
    text = REASONS.get(body.reason, REASONS["other"])
    if body.message:
        text += f' Message: "{body.message[:140]}"'
    await db.owner_messages.insert_one({"_id": new_id(), "customerId": c["_id"], "reason": body.reason,
                                        "text": text, "ip": ip, "at": now()})
    await notify_in_app(c["_id"], "Message about your car", text, f"/o/{c['ownerId']}", "contact")
    await emit_to(f"customer:{c['_id']}", "owner:message", {"text": text})
    await send_sms(c.get("phone"), f"{settings.COMPANY_NAME} car alert: {text}")
    return {"ok": True, "message": "Sent. The owner has been notified privately."}


@router.get("/unsubscribe")
async def unsubscribe(t: str):
    data = decode_token(t)
    if not data or data.get("kind") != "unsub":
        raise HTTPException(400, "This link is not valid.")
    await db.customers.update_one({"_id": data["sub"]}, {"$set": {"consent.marketing": False, "consent.at": now()}})
    return {"ok": True, "message": "You will no longer receive update emails."}


class ServiceRequest(BaseModel):
    """Anyone can book a service from the website: no account, Owner ID or QR needed."""
    service: str
    vehicleModel: str = ""
    plate: str = ""
    mode: str = "branch"            # branch, now, come_to_me
    scheduledAt: datetime | None = None
    location: dict | None = None
    notes: str = ""
    name: str
    phone: str
    email: EmailStr | None = None
    createAccount: bool = False     # "Create my owner account" (consent given on the form)


def _digits(phone: str) -> str:
    import re
    d = re.sub(r"\D", "", phone or "")
    return d[-10:]


@router.post("/service-requests")
async def service_request(body: ServiceRequest, request: Request):
    from app.routers.customers import unique_owner_id
    if len(_digits(body.phone)) < 10 or not body.name.strip():
        raise HTTPException(400, "Please enter your name and a valid phone number.")
    ip = request.client.host if request.client else "?"
    recent = await db.bookings.count_documents({"ip": ip, "createdAt": {"$gte": now() - timedelta(hours=1)}})
    if recent >= 5:
        raise HTTPException(429, "Too many requests. Please call us instead.")

    # Already a customer? Don't apply their package from an unverified form (anyone could type a phone number).
    # Book as a guest and flag the match for staff, who confirm with the Owner QR at check-in.
    existing = None
    async for c in db.customers.find({}):
        if _digits(c.get("phone", "")) == _digits(body.phone):
            existing = c
            break
    created = None
    if not existing and body.createAccount:
        cust = {"_id": new_id(), "ownerId": await unique_owner_id(), "ownerIdHistory": [], "ownerIdChanged": False,
                "name": body.name.strip(), "phone": body.phone.strip(), "email": (body.email or "").lower() or None,
                "address": "", "birthday": "", "notes": "Registered from the website",
                "consent": {"marketing": True, "at": now(), "by": "website"},
                "vehicles": [{"id": new_id()[:10], "model": body.vehicleModel or "Not specified", "plate": body.plate.upper(),
                              "vin": "", "color": "", "year": None}] if body.vehicleModel or body.plate else [],
                "staffId": None, "cardStatus": "active", "createdAt": now(), "createdBy": "website"}
        await db.customers.insert_one(cust)
        created = cust
    else:
        cust = {"_id": None, "ownerId": None, "name": body.name.strip(), "phone": body.phone.strip(),
                "email": (body.email or "").lower() or None, "staffId": None,
                "vehicles": [{"id": "guest", "model": body.vehicleModel or "Not specified", "plate": body.plate.upper()}]}

    b = await create_booking(cust, body.service, body.mode, body.scheduledAt, None, body.notes, body.location,
                             created_by="website")
    extra = {"ip": ip, "guestEmail": cust.get("email")}
    if existing:
        extra.update({"matchedCustomerId": existing["_id"], "matchedOwnerId": existing["ownerId"]})
    await db.bookings.update_one({"_id": b["_id"]}, {"$set": extra})
    out = {"bookingId": b["_id"], "ref": b["ref"], "trackUrl": f"/r/{b['_id']}?t={b['trackToken']}"}
    if created:
        out["ownerId"] = created["ownerId"]
    return out


@router.get("/track/{booking_id}")
async def track(booking_id: str, t: str):
    b = await db.bookings.find_one({"_id": booking_id, "trackToken": t})
    if not b:
        raise HTTPException(404, "This tracking link is not valid.")
    d = b["document"]
    return {
        "id": b["_id"], "ref": b["ref"], "serviceLabel": b["serviceLabel"], "status": b["status"],
        "statusLabel": STATUS_LABELS.get(b["status"], b["status"]), "mode": b["mode"],
        "scheduledAt": clean({"x": b["scheduledAt"]})["x"], "timeline": clean({"t": b["timeline"]})["t"],
        "assignedName": b.get("assignedName"), "firstName": first_name(b.get("customerName")),
        "vehicle": b.get("vehicle"), "document": clean(d), "hasAccount": bool(b.get("ownerId")),
        "ownerId": b.get("ownerId") if not b.get("guest") else None,
        "company": {"name": settings.COMPANY_NAME, "address": settings.COMPANY_ADDRESS,
                    "phone": settings.COMPANY_PHONE, "mapsUrl": settings.COMPANY_MAPS_URL},
    }
