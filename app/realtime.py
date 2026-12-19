"""Live updates over Socket.IO: new bookings ring staff phones, customers watch their job move."""
import socketio

from app.config import settings
from app.db import db
from app.security import SERVICE_DESK, decode_token

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=settings.cors_list or "*")


@sio.event
async def connect(sid, environ, auth):
    auth = auth or {}
    # Guests follow one booking with its private tracking token (no account needed)
    if auth.get("track") and auth.get("t"):
        b = await db.bookings.find_one({"_id": auth["track"], "trackToken": auth["t"]})
        if not b:
            return False
        await sio.enter_room(sid, f"track:{b['_id']}")
        return True
    token = auth.get("token")
    data = decode_token(token) if token else None
    if not data:
        return False
    if data["kind"] == "staff":
        user = await db.users.find_one({"_id": data["sub"], "active": True})
        if not user:
            return False
        await sio.enter_room(sid, f"user:{user['_id']}")
        await sio.enter_room(sid, f"role:{user['role']}")
        if user["role"] in SERVICE_DESK:
            await sio.enter_room(sid, "service-desk")
    else:
        await sio.enter_room(sid, f"user:{data['sub']}")
        await sio.enter_room(sid, f"customer:{data['sub']}")
    return True


async def emit_to(room: str, event: str, payload: dict) -> None:
    await sio.emit(event, payload, room=room)
