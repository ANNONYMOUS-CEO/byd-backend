import asyncio
import os
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import settings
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
    images: list[str] = []      # real photos (first one is the cover)
    videos: list[str] = []      # YouTube links or uploaded video files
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


MEDIA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "media")
ALLOWED = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "video/mp4": ".mp4", "video/webm": ".webm"}
FIELD = {"image": "images", "spin": "spin", "panorama": "panorama", "video": "videos"}


async def _store(file: UploadFile, data: bytes) -> str:
    ext = ALLOWED[file.content_type]
    if settings.CLOUDINARY_URL:
        import cloudinary.uploader
        res = await asyncio.to_thread(cloudinary.uploader.upload, data, folder="autosuite/vehicles",
                                      resource_type="video" if ext in (".mp4", ".webm") else "image")
        return res["secure_url"]
    os.makedirs(MEDIA_DIR, exist_ok=True)
    name = uuid.uuid4().hex + ext
    with open(os.path.join(MEDIA_DIR, name), "wb") as f:
        f.write(data)
    return f"{settings.PUBLIC_API_URL}/media/{name}"


@router.post("/{vid}/media")
async def upload_media(vid: str, kind: str = Form("image"), files: list[UploadFile] = File(...),
                       user: dict = Depends(require_roles(*MANAGERS, "sales"))):
    """Upload real photos, 360° frames, an interior panorama or videos for a showroom car."""
    if kind not in FIELD:
        raise HTTPException(400, "Unknown media type.")
    v = await db.vehicles.find_one({"_id": vid})
    if not v:
        raise HTTPException(404, "Vehicle not found.")
    urls = []
    for f in sorted(files, key=lambda x: x.filename or ""):
        if f.content_type not in ALLOWED:
            raise HTTPException(400, f"{f.filename}: use JPG, PNG, WEBP, MP4 or WEBM.")
        data = await f.read()
        if len(data) > (60 if f.content_type.startswith("video") else 12) * 1024 * 1024:
            raise HTTPException(400, f"{f.filename} is too large.")
        urls.append(await _store(f, data))
    field = FIELD[kind]
    if field == "panorama":
        await db.vehicles.update_one({"_id": vid}, {"$set": {"panorama": urls[-1]}})
    elif field == "spin":
        await db.vehicles.update_one({"_id": vid}, {"$set": {"spin": urls}})
    else:
        await db.vehicles.update_one({"_id": vid}, {"$push": {field: {"$each": urls}}})
    return clean(await db.vehicles.find_one({"_id": vid}))


class VideoLink(BaseModel):
    url: str


@router.post("/{vid}/video-link")
async def add_video_link(vid: str, body: VideoLink, user: dict = Depends(require_roles(*MANAGERS, "sales"))):
    if not body.url.startswith(("https://www.youtube.com/", "https://youtu.be/", "https://youtube.com/", "https://player.vimeo.com/", "https://vimeo.com/")):
        raise HTTPException(400, "Paste a YouTube or Vimeo link.")
    await db.vehicles.update_one({"_id": vid}, {"$push": {"videos": body.url}})
    return clean(await db.vehicles.find_one({"_id": vid}))


class RemoveMedia(BaseModel):
    field: str
    url: str


@router.post("/{vid}/media/remove")
async def remove_media(vid: str, body: RemoveMedia, user: dict = Depends(require_roles(*MANAGERS, "sales"))):
    if body.field not in ("images", "videos", "spin"):
        raise HTTPException(400, "Unknown field.")
    await db.vehicles.update_one({"_id": vid}, {"$pull": {body.field: body.url}})
    return clean(await db.vehicles.find_one({"_id": vid}))
