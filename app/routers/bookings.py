from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.bookings_service import create_booking, set_status
from app.catalog import STATUS_FLOW
from app.db import db
from app.realtime import emit_to
from app.security import MANAGERS, SERVICE_DESK, current_staff
from app.utils import clean

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.get("")
async def list_bookings(status: str = "", user: dict = Depends(current_staff)):
    q: dict = {}
    if status == "open":
        q["status"] = {"$in": STATUS_FLOW[:-1]}
    elif status:
        q["status"] = status
    if user["role"] == "technician":
        q["technicianId"] = user["_id"]
    elif user["role"] == "sales":
        q["staffOwner"] = user["_id"]
    return [clean(b) async for b in db.bookings.find(q).sort("createdAt", -1).limit(300)]


@router.get("/{booking_id}")
async def get_booking(booking_id: str, user: dict = Depends(current_staff)):
    b = await db.bookings.find_one({"_id": booking_id})
    if not b:
        raise HTTPException(404, "Booking not found.")
    return clean(b)


class StatusIn(BaseModel):
    status: str


@router.post("/{booking_id}/status")
async def change_status(booking_id: str, body: StatusIn, user: dict = Depends(current_staff)):
    b = await db.bookings.find_one({"_id": booking_id})
    if not b:
        raise HTTPException(404, "Booking not found.")
    if body.status not in STATUS_FLOW + ["cancelled"]:
        raise HTTPException(400, "Unknown status.")
    if user["role"] not in SERVICE_DESK + ("technician",):
        raise HTTPException(403, "Only the service team can update bookings.")
    if b["status"] == "booked" and body.status not in ("accepted", "cancelled"):
        raise HTTPException(400, "Accept the booking first.")
    return clean(await set_status(b, body.status, user))


class AssignIn(BaseModel):
    staffId: str


@router.post("/{booking_id}/assign")
async def assign(booking_id: str, body: AssignIn, user: dict = Depends(current_staff)):
    if user["role"] not in SERVICE_DESK:
        raise HTTPException(403, "Only the service team can assign jobs.")
    tech = await db.users.find_one({"_id": body.staffId})
    if not tech:
        raise HTTPException(404, "Staff member not found.")
    await db.bookings.update_one({"_id": booking_id}, {"$set": {"technicianId": tech["_id"], "technicianName": tech["name"]}})
    b = await db.bookings.find_one({"_id": booking_id})
    await emit_to("service-desk", "booking:updated", {"booking": clean(b)})
    await emit_to(f"user:{tech['_id']}", "booking:assigned", {"booking": clean(b)})
    return clean(b)


class StaffBooking(BaseModel):
    customerId: str
    service: str
    mode: str = "branch"
    scheduledAt: datetime | None = None
    vehicleId: str | None = None
    notes: str = ""


@router.post("")
async def staff_create(body: StaffBooking, user: dict = Depends(current_staff)):
    cust = await db.customers.find_one({"_id": body.customerId})
    if not cust:
        raise HTTPException(404, "Customer not found.")
    b = await create_booking(cust, body.service, body.mode, body.scheduledAt, body.vehicleId, body.notes,
                             created_by=user["name"])
    return clean(b)


@router.post("/{booking_id}/register")
async def register_guest(booking_id: str, user: dict = Depends(current_staff)):
    """Turn a website guest into a registered customer (gets an Owner ID and QR), owned by this staff member."""
    from app.routers.customers import unique_owner_id
    from app.utils import new_id, now
    b = await db.bookings.find_one({"_id": booking_id})
    if not b:
        raise HTTPException(404, "Booking not found.")
    if b.get("matchedCustomerId") and not b.get("customerId"):
        c = await db.customers.find_one({"_id": b["matchedCustomerId"]})
        if c:
            await db.bookings.update_one({"_id": b["_id"]}, {"$set": {"customerId": c["_id"], "ownerId": c["ownerId"], "guest": False}})
            return {"customerId": c["_id"], "ownerId": c["ownerId"], "note": "Linked to the existing customer."}
    if b.get("customerId"):
        c = await db.customers.find_one({"_id": b["customerId"]})
        if c and not c.get("staffId"):
            await db.customers.update_one({"_id": c["_id"]}, {"$set": {"staffId": user["_id"]}})
        return {"customerId": b["customerId"], "ownerId": b.get("ownerId"), "note": "Already registered."}
    v = b.get("vehicle") or {}
    cust = {"_id": new_id(), "ownerId": await unique_owner_id(), "ownerIdHistory": [], "ownerIdChanged": False,
            "name": b["customerName"], "phone": b.get("customerPhone"), "email": b.get("guestEmail"),
            "address": "", "birthday": "", "notes": f"Registered from website request {b['ref']}",
            "consent": {"marketing": False, "at": now(), "by": user["_id"]},
            "vehicles": [{"id": new_id()[:10], "model": v.get("model", ""), "plate": v.get("plate", ""), "vin": "",
                          "color": "", "year": None}] if v.get("model") else [],
            "staffId": user["_id"], "cardStatus": "active", "createdAt": now(), "createdBy": user["_id"]}
    await db.customers.insert_one(cust)
    await db.bookings.update_one({"_id": b["_id"]}, {"$set": {"customerId": cust["_id"], "ownerId": cust["ownerId"],
                                                             "staffOwner": user["_id"]}})
    return {"customerId": cust["_id"], "ownerId": cust["ownerId"]}
