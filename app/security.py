from datetime import timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.db import db
from app.utils import now

bearer = HTTPBearer(auto_error=False)

STAFF_ROLES = ("md", "manager", "sales", "service", "technician", "frontdesk")
MANAGERS = ("md", "manager")
SERVICE_DESK = ("md", "manager", "service")


def hash_secret(value: str) -> str:
    return bcrypt.hashpw(value.encode(), bcrypt.gensalt()).decode()


def check_secret(value: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(value.encode(), hashed.encode())
    except Exception:
        return False


def make_token(sub: str, kind: str, days: int) -> str:
    payload = {"sub": sub, "kind": kind, "exp": now() + timedelta(days=days)}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


async def _payload(creds: HTTPAuthorizationCredentials | None) -> dict:
    if not creds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.")
    data = decode_token(creds.credentials)
    if not data:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session has expired. Please sign in again.")
    return data


async def current_staff(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    data = await _payload(creds)
    if data.get("kind") != "staff":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Staff only.")
    user = await db.users.find_one({"_id": data["sub"], "active": True})
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found or disabled.")
    return user


async def current_customer(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    data = await _payload(creds)
    if data.get("kind") != "customer":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Owner access only.")
    cust = await db.customers.find_one({"_id": data["sub"]})
    if not cust:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Owner account not found.")
    return cust


def require_roles(*roles: str):
    async def checker(user: dict = Depends(current_staff)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have permission for this.")
        return user

    return checker


def can_see_customer(user: dict, customer: dict) -> bool:
    if user["role"] in MANAGERS + ("service", "frontdesk", "technician"):
        return True
    return customer.get("staffId") == user["_id"]
