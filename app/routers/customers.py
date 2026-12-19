import io

import qrcode
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr

from app.bookings_service import active_package
from app.notify import notify_in_app, send_email, send_sms
from app.config import settings
from app.db import db
from app.security import MANAGERS, can_see_customer, current_staff, require_roles
from app.utils import (clean, generate_owner_id, new_id, normalise_owner_id, now, validate_custom_owner_id)

router = APIRouter(prefix="/customers", tags=["customers"])


class VehicleIn(BaseModel):
    model: str
    plate: str = ""
    vin: str = ""
    color: str = ""
    year: int | None = None


class CustomerIn(BaseModel):
    name: str
    phone: str
    email: EmailStr | None = None
    address: str = ""
    birthday: str = ""
    consentMarketing: bool = True
    vehicle: VehicleIn | None = None
    notes: str = ""


async def unique_owner_id() -> str:
    for _ in range(20):
        oid = generate_owner_id()
        if not await db.customers.find_one({"$or": [{"ownerId": oid}, {"ownerIdHistory": oid}]}):
            return oid
    raise HTTPException(500, "Could not create an Owner ID. Try again.")


async def enrich(c: dict) -> dict:
    out = clean(c)
    staff = await db.users.find_one({"_id": c.get("staffId")}) if c.get("staffId") else None
    out["staffName"] = staff["name"] if staff else None
    pkg = await active_package(c["_id"])
    out["package"] = clean(pkg)
    out["qrUrl"] = f"{settings.PUBLIC_WEB_URL}/o/{c['ownerId']}"
    return out


def scope(user: dict) -> dict:
    return {} if user["role"] not in ("sales",) else {"staffId": user["_id"]}


@router.get("")
async def list_customers(q: str = "", mine: bool = False, user: dict = Depends(current_staff)):
    query = scope(user)
    if mine:
        query["staffId"] = user["_id"]
    if q:
        rx = {"$regex": q, "$options": "i"}
        query["$or"] = [{"name": rx}, {"phone": rx}, {"email": rx}, {"ownerId": rx}, {"vehicles.plate": rx}]
    out = []
    async for c in db.customers.find(query).sort("createdAt", -1).limit(300):
        out.append(await enrich(c))
    return out


@router.post("")
async def create_customer(body: CustomerIn, user: dict = Depends(current_staff)):
    if await db.customers.find_one({"phone": body.phone}):
        raise HTTPException(400, "A customer with this phone number already exists.")
    vehicles = []
    if body.vehicle and body.vehicle.model:
        vehicles.append({"id": new_id()[:10], **body.vehicle.model_dump()})
    doc = {"_id": new_id(), "ownerId": await unique_owner_id(), "ownerIdHistory": [], "ownerIdChanged": False,
           "name": body.name.strip(), "phone": body.phone.strip(), "email": (body.email or "").lower() or None,
           "address": body.address, "birthday": body.birthday, "notes": body.notes,
           "consent": {"marketing": body.consentMarketing, "at": now(), "by": user["_id"]},
           "vehicles": vehicles, "staffId": user["_id"], "cardStatus": "active", "createdAt": now(),
           "createdBy": user["_id"]}
    await db.customers.insert_one(doc)
    await db.activity.insert_one({"_id": new_id(), "by": user["_id"], "action": "customer.create",
                                  "target": doc["_id"], "at": now()})
    return await enrich(doc)


async def _get_visible(customer_id: str, user: dict) -> dict:
    c = await db.customers.find_one({"_id": customer_id})
    if not c:
        raise HTTPException(404, "Customer not found.")
    if not can_see_customer(user, c):
        raise HTTPException(403, "This customer belongs to another staff member.")
    return c


@router.get("/by-owner/{owner_id}")
async def by_owner(owner_id: str, user: dict = Depends(current_staff)):
    oid = normalise_owner_id(owner_id.split("/")[-1])
    c = await db.customers.find_one({"$or": [{"ownerId": oid}, {"ownerIdHistory": oid}]})
    if not c:
        raise HTTPException(404, "No customer with that Owner ID.")
    return await detail(c["_id"], user)


@router.get("/{customer_id}")
async def detail(customer_id: str, user: dict = Depends(current_staff)):
    c = await _get_visible(customer_id, user)
    out = await enrich(c)
    out["packages"] = [clean(p) async for p in db.customer_packages.find({"customerId": c["_id"]}).sort("startDate", -1)]
    out["bookings"] = [clean(b) async for b in db.bookings.find({"customerId": c["_id"]}).sort("createdAt", -1).limit(50)]
    out["messages"] = (c.get("messages") or [])[-10:]
    return out


class CustomerPatch(BaseModel):
    name: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    address: str | None = None
    notes: str | None = None
    consentMarketing: bool | None = None


@router.patch("/{customer_id}")
async def update_customer(customer_id: str, body: CustomerPatch, user: dict = Depends(current_staff)):
    await _get_visible(customer_id, user)
    data = {k: v for k, v in body.model_dump().items() if v is not None and k != "consentMarketing"}
    if body.consentMarketing is not None:
        data["consent"] = {"marketing": body.consentMarketing, "at": now(), "by": user["_id"]}
    await db.customers.update_one({"_id": customer_id}, {"$set": data})
    return await detail(customer_id, user)


@router.post("/{customer_id}/vehicles")
async def add_vehicle(customer_id: str, body: VehicleIn, user: dict = Depends(current_staff)):
    await _get_visible(customer_id, user)
    await db.customers.update_one({"_id": customer_id}, {"$push": {"vehicles": {"id": new_id()[:10], **body.model_dump()}}})
    return await detail(customer_id, user)


class Reassign(BaseModel):
    staffId: str


@router.post("/{customer_id}/reassign")
async def reassign(customer_id: str, body: Reassign, user: dict = Depends(require_roles(*MANAGERS))):
    if not await db.users.find_one({"_id": body.staffId}):
        raise HTTPException(404, "Staff member not found.")
    await db.customers.update_one({"_id": customer_id}, {"$set": {"staffId": body.staffId}})
    return await detail(customer_id, user)


class OwnerIdChange(BaseModel):
    newId: str


@router.post("/{customer_id}/owner-id")
async def change_owner_id(customer_id: str, body: OwnerIdChange, user: dict = Depends(current_staff)):
    c = await _get_visible(customer_id, user)
    if c.get("ownerIdChanged") and user["role"] not in MANAGERS:
        raise HTTPException(400, "The Owner ID has already been changed once.")
    return await apply_owner_id_change(c, body.newId)


async def apply_owner_id_change(c: dict, raw: str) -> dict:
    new = normalise_owner_id(raw)
    err = validate_custom_owner_id(new)
    if err:
        raise HTTPException(400, err)
    if await db.customers.find_one({"$or": [{"ownerId": new}, {"ownerIdHistory": new}], "_id": {"$ne": c["_id"]}}):
        raise HTTPException(400, "That ID is already taken. Try another.")
    await db.customers.update_one({"_id": c["_id"]}, {"$set": {"ownerId": new, "ownerIdChanged": True},
                                                       "$push": {"ownerIdHistory": c["ownerId"]}})
    return {"ownerId": new, "previous": c["ownerId"], "note": "Old QR codes still work."}


@router.post("/{customer_id}/card/{action}")
async def card_status(customer_id: str, action: str, user: dict = Depends(current_staff)):
    c = await _get_visible(customer_id, user)
    if action == "cancel":
        # Cancel a lost card: issue a fresh Owner ID so the old QR stops working
        new = await unique_owner_id()
        await db.customers.update_one({"_id": c["_id"]}, {"$set": {"ownerId": new, "cardStatus": "active",
                                                                    "cardReissuedAt": now()}})
        return {"ownerId": new, "note": "Old card cancelled. Print the new QR."}
    raise HTTPException(400, "Unknown action.")


@router.get("/{customer_id}/qr.png")
async def customer_qr(customer_id: str):
    c = await db.customers.find_one({"_id": customer_id})
    if not c:
        raise HTTPException(404, "Not found")
    return qr_png(f"{settings.PUBLIC_WEB_URL}/o/{c['ownerId']}")


def qr_png(data: str) -> StreamingResponse:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, box_size=12, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0b1d26", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


class MessageIn(BaseModel):
    body: str
    email: bool = False


@router.post("/{cid}/message")
async def message_customer(cid: str, m: MessageIn, user: dict = Depends(current_staff)):
    """Staff send a quick text (SMS + WhatsApp) to one of their customers."""
    c = await db.customers.find_one({"_id": cid})
    if not c:
        raise HTTPException(404, "Customer not found")
    if not can_see_customer(user, c):
        raise HTTPException(403, "This customer belongs to another staff member")
    body = m.body.strip()[:600]
    if len(body) < 2:
        raise HTTPException(400, "Write a message first")
    text = f"{body}\n- {user['name'].split(' ')[0]}, {settings.COMPANY_NAME}"
    texted = await send_sms(c.get("phone", ""), text)
    emailed = False
    if m.email and c.get("email"):
        emailed = await send_email(c["email"], f"Message from {settings.COMPANY_NAME}", "<p>" + body.replace("\n", "<br>") + f"</p><p>{user['name']}<br>{settings.COMPANY_NAME}<br>{settings.COMPANY_PHONE}</p>")
    await notify_in_app(cid, f"Message from {settings.COMPANY_NAME}", body[:240], f"/o/{c['ownerId']}", "message")
    await db.customers.update_one({"_id": cid}, {"$push": {"messages": {"at": now(), "by": user["_id"], "byName": user["name"], "body": body, "texted": texted, "emailed": emailed}}})
    return {"texted": texted, "emailed": emailed}
