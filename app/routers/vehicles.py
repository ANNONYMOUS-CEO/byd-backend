from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.db import db
from app.security import MANAGERS, current_staff, require_roles
from app.utils import clean, new_id, now

router = APIRouter(prefix="/vehicles", tags=["inventory"])


class VehicleIn(BaseModel):
    model: str
    trim: str = ""
    powertrain: str = "EV"   # EV, PHEV, Hybrid
    year: int = 2026
    color: str = ""
    colorHex: str = "#1f4f94"
    price: int | None = None  # None = price on request
    status: str = "available"
    bodyType: str = "SUV"
    rangeKm: int | None = None
    seats: int | None = None
    powerHp: int | None = None
    description: str = ""
    images: list[str] = []
    spin: list[str] = []      # 24-36 photos for the 360° view
    panorama: str = ""        # interior 360° photo
    featured: bool = False
    published: bool = True


@router.get("")
async def list_vehicles(user: dict = Depends(current_staff)):
    return [clean(v) async for v in db.vehicles.find({}).sort("createdAt", -1)]


@router.post("")
async def add_vehicle(body: VehicleIn, user: dict = Depends(require_roles(*MANAGERS, "sales"))):
    doc = {"_id": new_id(), **body.model_dump(), "createdAt": now(), "createdBy": user["_id"]}
    await db.vehicles.insert_one(doc)
    return clean(doc)


@router.patch("/{vid}")
async def update_vehicle(vid: str, body: dict, user: dict = Depends(require_roles(*MANAGERS, "sales"))):
    allowed = set(VehicleIn.model_fields.keys())
    data = {k: v for k, v in body.items() if k in allowed}
    if not await db.vehicles.find_one({"_id": vid}):
        raise HTTPException(404, "Vehicle not found.")
    await db.vehicles.update_one({"_id": vid}, {"$set": data})
    return clean(await db.vehicles.find_one({"_id": vid}))
