"""Booking logic shared by the owner page and the staff app."""
import secrets
from datetime import timedelta

from fastapi import HTTPException

from app.catalog import SERVICE_BY_KEY, STATUS_LABELS, VAT_RATE
from app.config import settings
from app.db import db
from app.notify import device_tokens, notify_in_app, push, send_email, send_sms
from app.realtime import emit_to
from app.security import SERVICE_DESK
from app.utils import clean, first_name, naira, new_id, now, short_code


async def active_package(customer_id: str) -> dict | None:
    t = now()
    async for p in db.customer_packages.find({"customerId": customer_id, "status": "active"}):
        end = p["endDate"]
        if end.tzinfo is None:
            end = end.replace(tzinfo=t.tzinfo)
        if end >= t:
            return p
    return None


def benefit_left(pkg: dict | None, key: str | None) -> int:
    if not pkg or not key:
        return 0
    for b in pkg.get("benefits", []):
        if b["key"] == key:
            return max(0, b["total"] - b["used"])
    return 0


async def create_booking(customer: dict, service_key: str, mode: str, scheduled_at, vehicle_id: str | None,
                         notes: str = "", location: dict | None = None, created_by: str = "owner") -> dict:
    svc = SERVICE_BY_KEY.get(service_key)
    if not svc:
        raise HTTPException(400, "Unknown service.")
    vehicles = customer.get("vehicles") or []
    vehicle = next((v for v in vehicles if v["id"] == vehicle_id), vehicles[0] if vehicles else None)

    is_guest = not customer.get("_id")
    pkg = None if is_guest else await active_package(customer["_id"])
    covered = benefit_left(pkg, svc["benefit"]) > 0
    if covered:
        items = [{"label": f"{svc['label']} ({vehicle['model'] if vehicle else 'vehicle'})", "amount": svc["price"]},
                 {"label": f"Covered by {pkg['planName']}", "amount": -svc["price"]}]
        subtotal, vat, total = 0, 0, 0
        doc_type, number = "voucher", short_code("VC")
    else:
        items = [{"label": f"{svc['label']} ({vehicle['model'] if vehicle else 'vehicle'})", "amount": svc["price"]}]
        subtotal = svc["price"]
        vat = round(subtotal * VAT_RATE)
        total = subtotal + vat
        doc_type, number = ("estimate" if svc["key"] == "repair" else "invoice"), short_code("INV")

    t = now()
    if mode in ("now", "come_to_me") or service_key == "roadside":
        when = t
    elif scheduled_at:
        when = scheduled_at
    else:
        when = t + timedelta(hours=2)

    booking = {
        "_id": new_id(), "ref": short_code("SV"), "customerId": customer.get("_id"), "ownerId": customer.get("ownerId"),
        "guest": is_guest, "trackToken": secrets.token_urlsafe(12), "source": "website" if created_by == "website" else ("owner" if created_by == "owner" else "staff"),
        "customerName": customer["name"], "customerPhone": customer.get("phone"),
        "vehicle": vehicle, "service": svc["key"], "serviceLabel": svc["label"],
        "mode": "come_to_me" if service_key == "roadside" else mode, "scheduledAt": when,
        "location": location, "notes": notes,
        "coverage": {"covered": covered, "packageId": pkg["_id"] if covered else None,
                     "planName": pkg["planName"] if covered else None, "benefit": svc["benefit"]},
        "document": {"type": doc_type, "number": number, "items": items, "subtotal": subtotal,
                     "vat": vat, "total": total, "issuedAt": t},
        "status": "booked", "timeline": [{"status": "booked", "at": t, "by": created_by}],
        "assignedTo": None, "assignedName": None, "staffOwner": customer.get("staffId"),
        "alert": {"callPlaced": False, "escalated": False}, "rating": None, "createdAt": t,
    }
    await db.bookings.insert_one(booking)
    await ring_service_desk(booking)
    await confirm_to_customer(customer, booking)
    return booking


async def ring_service_desk(booking: dict) -> None:
    """The 'phone rings' moment: live alert, urgent push and in-app notice to the service desk."""
    v = booking.get("vehicle") or {}
    when = "now" if booking["mode"] in ("now", "come_to_me") else booking["scheduledAt"].strftime("%a %d %b, %H:%M")
    title = "New booking: " + booking["serviceLabel"]
    who = booking["ownerId"] or "new customer"
    body = f"{booking['customerName']} ({v.get('model', 'vehicle')}, {who}) - {when}"
    payload = {"booking": clean(booking), "title": title, "body": body}
    await emit_to("service-desk", "booking:new", payload)
    if booking.get("staffOwner"):
        await emit_to(f"user:{booking['staffOwner']}", "booking:new", payload)

    desk = [u async for u in db.users.find({"role": {"$in": list(SERVICE_DESK)}, "active": True})]
    ids = [u["_id"] for u in desk] + ([booking["staffOwner"]] if booking.get("staffOwner") else [])
    await push(await device_tokens(ids), title, body, {"bookingId": booking["_id"], "type": "booking"}, urgent=True)
    for uid in set(ids):
        await notify_in_app(uid, title, body, f"/ops/bookings?open={booking['_id']}", "booking")


def _doc_link(booking: dict) -> str:
    """Owners track inside their account; guests get a private tracking link (no account needed)."""
    if booking.get("ownerId") and not booking.get("guest"):
        return f"{settings.PUBLIC_WEB_URL}/o/{booking['ownerId']}/booking/{booking['_id']}"
    return f"{settings.PUBLIC_WEB_URL}/r/{booking['_id']}?t={booking['trackToken']}"


async def confirm_to_customer(customer: dict, booking: dict) -> None:
    d = booking["document"]
    if booking["coverage"]["covered"]:
        total = "covered by your package"
    elif d["type"] == "estimate":
        total = "price quoted after inspection"
    else:
        total = naira(d["total"])
    sms = (f"{settings.COMPANY_NAME}: {booking['serviceLabel']} booked ({booking['ref']}), {total}. "
           f"Address: {settings.COMPANY_ADDRESS}. Track: {_doc_link(booking)}")
    await send_sms(customer.get("phone"), sms)
    if customer.get("email"):
        html = f"""<div style="font-family:Arial,sans-serif;max-width:520px">
<h2 style="margin:0 0 8px">Booking confirmed: {booking['serviceLabel']}</h2>
<p>Hello {first_name(customer['name'])}, your booking <b>{booking['ref']}</b> is received.</p>
<p><b>{d['type'].title()} {d['number']}</b>: {total}</p>
<p><b>Where:</b> {settings.COMPANY_ADDRESS}<br><a href="{settings.COMPANY_MAPS_URL}">Open in Google Maps</a></p>
<p><a href="{_doc_link(booking)}" style="background:#0f766e;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none">Track your booking</a></p>
<p style="color:#666;font-size:12px">{settings.COMPANY_NAME} · {settings.COMPANY_PHONE}</p></div>"""
        await send_email(customer["email"], f"Booking confirmed: {booking['serviceLabel']} ({booking['ref']})", html)
    if customer.get("_id"):
        await notify_in_app(customer["_id"], "Booking confirmed", f"{booking['serviceLabel']} · {booking['ref']}",
                            f"/o/{booking['ownerId']}/booking/{booking['_id']}", "booking")


async def set_status(booking: dict, status: str, user: dict) -> dict:
    t = now()
    update = {"status": status}
    if status == "accepted" and not booking.get("assignedTo"):
        update.update({"assignedTo": user["_id"], "assignedName": user["name"], "acceptedAt": t})
    if status == "collected" and booking["coverage"]["covered"] and not booking.get("redeemed"):
        pkg = await db.customer_packages.find_one({"_id": booking["coverage"]["packageId"]})
        if pkg:
            for b in pkg["benefits"]:
                if b["key"] == booking["coverage"]["benefit"]:
                    b["used"] = min(b["total"], b["used"] + 1)
            await db.customer_packages.update_one({"_id": pkg["_id"]}, {"$set": {"benefits": pkg["benefits"]}})
            await db.redemptions.insert_one({"_id": new_id(), "packageId": pkg["_id"], "customerId": booking["customerId"],
                                             "benefit": booking["coverage"]["benefit"], "bookingId": booking["_id"],
                                             "by": user["_id"], "at": t})
        update["redeemed"] = True
    await db.bookings.update_one({"_id": booking["_id"]},
                                 {"$set": update, "$push": {"timeline": {"status": status, "at": t, "by": user["name"]}}})
    fresh = await db.bookings.find_one({"_id": booking["_id"]})
    payload = {"booking": clean(fresh)}
    await emit_to("service-desk", "booking:updated", payload)
    if booking.get("customerId"):
        await emit_to(f"customer:{booking['customerId']}", "booking:updated", payload)
    await emit_to(f"track:{booking['_id']}", "booking:updated", payload)

    label = STATUS_LABELS.get(status, status)
    msg = {
        "accepted": f"{user['name']} accepted your {booking['serviceLabel']} booking.",
        "checked_in": "Your car has been checked in.",
        "in_service": "Your car is now being serviced.",
        "ready": "Your car is ready for collection.",
        "collected": "Thank you! Your receipt is ready. Please rate your visit.",
        "cancelled": "Your booking was cancelled.",
    }.get(status, label)
    if booking.get("customerId"):
        await notify_in_app(booking["customerId"], f"{booking['serviceLabel']}: {label}", msg,
                            f"/o/{booking['ownerId']}/booking/{booking['_id']}", "booking")
        await push(await device_tokens([booking["customerId"]]), f"{booking['serviceLabel']}: {label}", msg,
                   {"bookingId": booking["_id"]})
    if status in ("accepted", "ready"):
        await send_sms(booking.get("customerPhone"), f"{settings.COMPANY_NAME}: {msg} Track: {_doc_link(booking)}")
    return fresh
