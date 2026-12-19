import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr

from app.config import settings
from app.db import db
from app.notify import send_email, send_sms
from app.security import check_secret, current_staff, hash_secret, make_token
from app.utils import clean, mask_phone, new_id, normalise_owner_id, now

router = APIRouter(prefix="/auth", tags=["auth"])


class StaffLogin(BaseModel):
    email: EmailStr
    password: str


@router.post("/staff/login")
async def staff_login(body: StaffLogin):
    user = await db.users.find_one({"email": body.email.lower(), "active": True})
    if not user or not check_secret(body.password, user["passwordHash"]):
        raise HTTPException(401, "Wrong email or password.")
    return {"token": make_token(user["_id"], "staff", 30), "user": clean(user)}


@router.get("/staff/me")
async def staff_me(user: dict = Depends(current_staff)):
    return clean(user)


class CodeRequest(BaseModel):
    ownerId: str


@router.post("/owner/request-code")
async def owner_request_code(body: CodeRequest, request: Request):
    oid = normalise_owner_id(body.ownerId)
    cust = await db.customers.find_one({"$or": [{"ownerId": oid}, {"ownerIdHistory": oid}]})
    if not cust or cust.get("cardStatus") == "cancelled":
        raise HTTPException(404, "Owner ID not found.")
    recent = await db.otps.count_documents({"customerId": cust["_id"], "createdAt": {"$gte": now() - timedelta(minutes=10)}})
    if recent >= 5:
        raise HTTPException(429, "Too many codes requested. Please wait a few minutes.")
    code = f"{secrets.randbelow(9000) + 1000}"
    await db.otps.insert_one({"_id": new_id(), "customerId": cust["_id"], "codeHash": hash_secret(code),
                              "attempts": 0, "createdAt": now(), "expiresAt": now() + timedelta(minutes=10)})
    text = f"{settings.COMPANY_NAME}: your access code is {code}. It expires in 10 minutes."
    sent = await send_sms(cust.get("phone"), text)
    if cust.get("email"):
        sent = await send_email(cust["email"], f"Your access code: {code}", f"<p>{text}</p>") or sent
    out = {"sentTo": mask_phone(cust.get("phone")), "ownerId": cust["ownerId"]}
    if settings.DEMO_MODE and not sent:
        out["demoCode"] = code  # shown on screen only in demo mode when SMS/email are not configured
    return out


class CodeVerify(BaseModel):
    ownerId: str
    code: str


@router.post("/owner/verify")
async def owner_verify(body: CodeVerify):
    oid = normalise_owner_id(body.ownerId)
    cust = await db.customers.find_one({"$or": [{"ownerId": oid}, {"ownerIdHistory": oid}]})
    if not cust:
        raise HTTPException(404, "Owner ID not found.")
    otps = [o async for o in db.otps.find({"customerId": cust["_id"], "used": {"$ne": True}}).sort("createdAt", -1).limit(1)]
    if not otps:
        raise HTTPException(400, "Please request a new code.")
    otp = otps[0]
    exp = otp["expiresAt"]
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=now().tzinfo)
    if exp < now() or otp["attempts"] >= 5:
        raise HTTPException(400, "This code has expired. Please request a new one.")
    if not check_secret(body.code.strip(), otp["codeHash"]):
        await db.otps.update_one({"_id": otp["_id"]}, {"$inc": {"attempts": 1}})
        raise HTTPException(400, "That code is not correct.")
    await db.otps.update_one({"_id": otp["_id"]}, {"$set": {"used": True}})
    # 90-day token = "remember this phone"
    return {"token": make_token(cust["_id"], "customer", 90), "ownerId": cust["ownerId"]}
