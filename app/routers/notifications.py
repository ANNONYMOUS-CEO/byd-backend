from fastapi import APIRouter, Depends

from app.db import db
from app.security import current_staff
from app.utils import clean

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def mine(user: dict = Depends(current_staff)):
    items = [clean(n) async for n in db.notifications.find({"to": user["_id"]}).sort("createdAt", -1).limit(50)]
    unread = await db.notifications.count_documents({"to": user["_id"], "read": False})
    return {"items": items, "unread": unread}


@router.post("/read-all")
async def read_all(user: dict = Depends(current_staff)):
    await db.notifications.update_many({"to": user["_id"], "read": False}, {"$set": {"read": True}})
    return {"ok": True}
