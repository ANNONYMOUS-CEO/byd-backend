"""Escalation: if nobody accepts a booking, call the advisor, then alert the next people up."""
import asyncio
import logging

from app.config import settings
from app.db import db
from app.notify import notify_in_app, place_call
from app.realtime import emit_to
from app.utils import clean, now

log = logging.getLogger("alerts")


async def check_once() -> None:
    t = now()
    async for b in db.bookings.find({"status": "booked"}):
        created = b["createdAt"]
        if created.tzinfo is None:
            created = created.replace(tzinfo=t.tzinfo)
        age = (t - created).total_seconds()
        alert = b.get("alert", {})

        if age >= settings.ALERT_CALL_SECONDS and not alert.get("callPlaced"):
            desk = [u async for u in db.users.find({"role": "service", "active": True, "onDuty": True})]
            for u in desk:
                await place_call(u.get("phone"), f"New {b['serviceLabel']} booking from {b['customerName']}. "
                                                  "Please open your staff app to accept it.")
            await db.bookings.update_one({"_id": b["_id"]}, {"$set": {"alert.callPlaced": True, "alert.callAt": t}})
            await emit_to("service-desk", "booking:reminder", {"booking": clean(b), "level": "call"})

        if age >= settings.ALERT_ESCALATE_SECONDS and not alert.get("escalated"):
            managers = [u async for u in db.users.find({"role": {"$in": ["manager", "md"]}, "active": True})]
            for m in managers:
                await notify_in_app(m["_id"], "Booking waiting too long",
                                    f"{b['customerName']} ({b['serviceLabel']}) has not been accepted.",
                                    f"/ops/bookings?open={b['_id']}", "escalation")
                await place_call(m.get("phone"), f"A {b['serviceLabel']} booking from {b['customerName']} "
                                                  "has not been accepted. Please check the staff app.")
            await db.bookings.update_one({"_id": b["_id"]}, {"$set": {"alert.escalated": True, "alert.escalatedAt": t}})
            await emit_to("service-desk", "booking:escalated", {"booking": clean(b)})


async def escalation_loop() -> None:
    while True:
        try:
            await check_once()
        except Exception as e:  # keep the loop alive
            log.warning("escalation check failed: %s", e)
        await asyncio.sleep(15)
