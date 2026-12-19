"""The owner's private page after the quick check (remembered phone or SMS code)."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.bookings_service import active_package, benefit_left, create_booking
from app.catalog import SERVICES
from app.config import settings
from app.db import db
from app.routers.customers import apply_owner_id_change
from app.security import current_customer
from app.utils import clean, now

router = APIRouter(prefix="/owner", tags=["owner"])


@router.get("/me")
async def me(c: dict = Depends(current_customer)):
    pkg = await active_package(c["_id"])
    staff = await db.users.find_one({"_id": c.get("staffId")}) if c.get("staffId") else None
    bookings = [clean(b) async for b in db.bookings.find({"customerId": c["_id"]}).sort("createdAt", -1).limit(20)]
    services = []
    for s in SERVICES:
        left = benefit_left(pkg, s["benefit"])
        services.append({**s, "covered": left > 0, "left": left})
    notes = [clean(n) async for n in db.notifications.find({"to": c["_id"]}).sort("createdAt", -1).limit(20)]
    nxt = None
    if c.get("vehicles"):
        last = next((b for b in bookings if b["service"] == "maintenance" and b["status"] == "collected"), None)
        nxt = "Due now" if not last else "In about 6 months from your last service"
    return {
        "owner": {"id": c["_id"], "ownerId": c["ownerId"], "name": c["name"], "phone": c.get("phone"),
                  "email": c.get("email"), "ownerIdChanged": c.get("ownerIdChanged", False),
                  "vehicles": c.get("vehicles", []), "memberSince": clean({"d": c["createdAt"]})["d"]},
        "package": clean(pkg), "advisor": {"name": staff["name"], "phone": staff.get("phone")} if staff else None,
        "services": services, "bookings": bookings, "notifications": notes, "nextService": nxt,
        "company": {"name": settings.COMPANY_NAME, "address": settings.COMPANY_ADDRESS, "phone": settings.COMPANY_PHONE,
                    "mapsUrl": settings.COMPANY_MAPS_URL, "whatsapp": settings.COMPANY_WHATSAPP},
    }


class OwnerBooking(BaseModel):
    service: str
    mode: str = "branch"          # branch, now, come_to_me
    scheduledAt: datetime | None = None
    vehicleId: str | None = None
    notes: str = ""
    location: dict | None = None  # {lat, lng, address}


@router.post("/bookings")
async def book(body: OwnerBooking, c: dict = Depends(current_customer)):
    open_same = await db.bookings.find_one({"customerId": c["_id"], "service": body.service,
                                            "status": {"$in": ["booked", "accepted"]}})
    if open_same:
        raise HTTPException(400, f"You already have an open {open_same['serviceLabel']} booking ({open_same['ref']}).")
    b = await create_booking(c, body.service, body.mode, body.scheduledAt, body.vehicleId, body.notes, body.location)
    return clean(b)


@router.get("/bookings/{booking_id}")
async def booking(booking_id: str, c: dict = Depends(current_customer)):
    b = await db.bookings.find_one({"_id": booking_id, "customerId": c["_id"]})
    if not b:
        raise HTTPException(404, "Booking not found.")
    out = clean(b)
    out["company"] = {"name": settings.COMPANY_NAME, "address": settings.COMPANY_ADDRESS,
                      "phone": settings.COMPANY_PHONE, "mapsUrl": settings.COMPANY_MAPS_URL}
    out["owner"] = {"name": c["name"], "phone": c.get("phone"), "email": c.get("email"), "ownerId": c["ownerId"]}
    return out


class Rating(BaseModel):
    stars: int
    comment: str = ""


@router.post("/bookings/{booking_id}/rate")
async def rate(booking_id: str, body: Rating, c: dict = Depends(current_customer)):
    if not 1 <= body.stars <= 5:
        raise HTTPException(400, "Choose 1 to 5 stars.")
    await db.bookings.update_one({"_id": booking_id, "customerId": c["_id"]},
                                 {"$set": {"rating": {"stars": body.stars, "comment": body.comment, "at": now()}}})
    return {"ok": True}


class OwnerIdIn(BaseModel):
    newId: str


@router.post("/owner-id")
async def change_id(body: OwnerIdIn, c: dict = Depends(current_customer)):
    if c.get("ownerIdChanged"):
        raise HTTPException(400, "You have already changed your Owner ID once. Ask your advisor for help.")
    return await apply_owner_id_change(c, body.newId)


class DeviceToken(BaseModel):
    token: str
    platform: str = "web"


@router.post("/device-token")
async def device(body: DeviceToken, c: dict = Depends(current_customer)):
    await db.device_tokens.update_one({"token": body.token}, {"$set": {"owner": c["_id"], "platform": body.platform}}, upsert=True)
    return {"ok": True}
