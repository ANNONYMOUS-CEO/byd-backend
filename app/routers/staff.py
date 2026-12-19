from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr

from app.db import db
from app.security import MANAGERS, STAFF_ROLES, current_staff, hash_secret, require_roles
from app.utils import clean, new_id, now

router = APIRouter(prefix="/staff", tags=["staff"])


class StaffIn(BaseModel):
    name: str
    email: EmailStr
    phone: str = ""
    role: str
    password: str


class StaffPatch(BaseModel):
    name: str | None = None
    phone: str | None = None
    role: str | None = None
    active: bool | None = None
    onDuty: bool | None = None


@router.get("")
async def list_staff(user: dict = Depends(current_staff)):
    out = []
    async for u in db.users.find({}).sort("name", 1):
        c = clean(u)
        c["customers"] = await db.customers.count_documents({"staffId": u["_id"]})
        out.append(c)
    return out


@router.post("")
async def add_staff(body: StaffIn, user: dict = Depends(require_roles(*MANAGERS))):
    if body.role not in STAFF_ROLES:
        raise HTTPException(400, "Unknown role.")
    if body.role == "md" and user["role"] != "md":
        raise HTTPException(403, "Only the MD can add another MD.")
    if await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(400, "That email is already used.")
    doc = {"_id": new_id(), "name": body.name, "email": body.email.lower(), "phone": body.phone,
           "role": body.role, "passwordHash": hash_secret(body.password), "active": True,
           "onDuty": body.role == "service", "createdAt": now()}
    await db.users.insert_one(doc)
    return clean(doc)


@router.patch("/{staff_id}")
async def update_staff(staff_id: str, body: StaffPatch, user: dict = Depends(current_staff)):
    is_self = staff_id == user["_id"]
    data = {k: v for k, v in body.model_dump().items() if v is not None}
    if not is_self and user["role"] not in MANAGERS:
        raise HTTPException(403, "You don't have permission for this.")
    if is_self and user["role"] not in MANAGERS:
        data = {k: v for k, v in data.items() if k in ("phone", "onDuty")}
    await db.users.update_one({"_id": staff_id}, {"$set": data})
    return clean(await db.users.find_one({"_id": staff_id}))


class DeviceToken(BaseModel):
    token: str
    platform: str = "web"


@router.post("/device-token")
async def staff_device(body: DeviceToken, user: dict = Depends(current_staff)):
    await db.device_tokens.update_one({"token": body.token}, {"$set": {"owner": user["_id"], "platform": body.platform}}, upsert=True)
    return {"ok": True}
