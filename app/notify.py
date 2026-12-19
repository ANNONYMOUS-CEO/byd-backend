"""Outbound messages: email (Resend), SMS + voice calls (Twilio), push (FCM).

Every channel is optional. When keys are missing the message is logged instead,
so the demo works offline and goes live by adding keys to .env.
"""
import asyncio
import json
import logging

import httpx

from app.config import settings
from app.db import db
from app.utils import new_id, now

log = logging.getLogger("notify")


# ---------- Email ----------
async def send_email(to: str, subject: str, html: str) -> bool:
    if not to:
        return False
    if not settings.RESEND_API_KEY:
        log.info("[email:dev] to=%s subject=%s", to, subject)
        return False
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                json={"from": settings.RESEND_FROM, "to": [to], "subject": subject, "html": html},
            )
        return r.status_code < 300
    except Exception as e:  # pragma: no cover
        log.warning("Resend error: %s", e)
        return False


async def send_email_batch(messages: list[dict]) -> int:
    """messages: [{to, subject, html}] - sent through Resend's batch endpoint, 100 at a time."""
    if not messages:
        return 0
    if not settings.RESEND_API_KEY:
        log.info("[email:dev] batch of %d emails", len(messages))
        return 0
    sent = 0
    async with httpx.AsyncClient(timeout=30) as c:
        for i in range(0, len(messages), 100):
            chunk = [
                {"from": settings.RESEND_FROM, "to": [m["to"]], "subject": m["subject"], "html": m["html"]}
                for m in messages[i : i + 100]
            ]
            try:
                r = await c.post(
                    "https://api.resend.com/emails/batch",
                    headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                    json=chunk,
                )
                if r.status_code < 300:
                    sent += len(chunk)
            except Exception as e:  # pragma: no cover
                log.warning("Resend batch error: %s", e)
    return sent


# ---------- SMS and voice ----------
def _twilio_ready() -> bool:
    return bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER)


def _to_intl(n: str) -> str:
    d = "".join(ch for ch in n if ch.isdigit())
    if d.startswith("0") and len(d) == 11:
        d = "234" + d[1:]
    return "+" + d


async def send_whatsapp(to: str, body: str) -> bool:
    if not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_WA_FROM and to):
        return False
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(url, auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                             data={"To": "whatsapp:" + _to_intl(to), "From": settings.TWILIO_WA_FROM, "Body": body})
        if r.status_code >= 300:
            log.warning("Twilio WhatsApp %s: %s", r.status_code, r.text[:200])
        return r.status_code < 300
    except Exception as e:  # pragma: no cover
        log.warning("Twilio WhatsApp error: %s", e)
        return False


async def send_sms(to: str, body: str) -> bool:
    """Send a text to a customer or staff phone: SMS and, when set up, WhatsApp too."""
    if not to:
        return False
    wa = settings.WHATSAPP_ENABLED and settings.TWILIO_WA_FROM
    if not _twilio_ready():
        if wa:
            return await send_whatsapp(to, body)
        log.info("[sms:dev] to=%s body=%s", to, body)
        return False
    sms_ok = await _send_sms_only(to, body)
    wa_ok = await send_whatsapp(to, body) if wa else False
    return sms_ok or wa_ok


async def _send_sms_only(to: str, body: str) -> bool:
    if not _twilio_ready():
        log.info("[sms:dev] to=%s body=%s", to, body)
        return False
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(url, auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                             data={"To": _to_intl(to), "From": settings.TWILIO_SMS_SENDER or settings.TWILIO_FROM_NUMBER, "Body": body})
        return r.status_code < 300
    except Exception as e:  # pragma: no cover
        log.warning("Twilio SMS error: %s", e)
        return False


async def place_call(to: str, message: str) -> bool:
    """Automated voice call that reads a short message (used when a booking is not accepted)."""
    if not to:
        return False
    if not _twilio_ready():
        log.info("[call:dev] to=%s message=%s", to, message)
        return False
    twiml = f'<Response><Say voice="alice">{message}</Say><Pause length="1"/><Say voice="alice">{message}</Say></Response>'
    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Calls.json"
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(url, auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                             data={"To": _to_intl(to), "From": settings.TWILIO_FROM_NUMBER, "Twiml": twiml})
        return r.status_code < 300
    except Exception as e:  # pragma: no cover
        log.warning("Twilio call error: %s", e)
        return False


# ---------- Push (FCM HTTP v1) ----------
_fcm_creds = None


def _fcm_token() -> str | None:
    global _fcm_creds
    if not (settings.FCM_PROJECT_ID and settings.FCM_SERVICE_ACCOUNT_JSON):
        return None
    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account

        if _fcm_creds is None:
            info = json.loads(settings.FCM_SERVICE_ACCOUNT_JSON)
            _fcm_creds = service_account.Credentials.from_service_account_info(
                info, scopes=["https://www.googleapis.com/auth/firebase.messaging"])
        if not _fcm_creds.valid:
            _fcm_creds.refresh(Request())
        return _fcm_creds.token
    except Exception as e:  # pragma: no cover
        log.warning("FCM auth error: %s", e)
        return None


async def push(tokens: list[str], title: str, body: str, data: dict | None = None, urgent: bool = False) -> int:
    if not tokens:
        return 0
    access = await asyncio.to_thread(_fcm_token)
    if not access:
        log.info("[push:dev] %d devices: %s - %s", len(tokens), title, body)
        return 0
    url = f"https://fcm.googleapis.com/v1/projects/{settings.FCM_PROJECT_ID}/messages:send"
    sent = 0
    async with httpx.AsyncClient(timeout=15) as c:
        for t in tokens:
            msg = {"token": t, "notification": {"title": title, "body": body},
                   "data": {k: str(v) for k, v in (data or {}).items()}}
            if urgent:
                # Loud, call-style alert: custom sound, max priority, time-sensitive on iPhone
                msg["android"] = {"priority": "high", "notification": {
                    "channel_id": "bookings_urgent", "sound": "booking_ring", "default_vibrate_timings": True}}
                msg["apns"] = {"headers": {"apns-priority": "10"}, "payload": {"aps": {
                    "sound": "booking_ring.caf", "interruption-level": "time-sensitive"}}}
            try:
                r = await c.post(url, headers={"Authorization": f"Bearer {access}"}, json={"message": msg})
                sent += r.status_code < 300
            except Exception as e:  # pragma: no cover
                log.warning("FCM send error: %s", e)
    return sent


async def device_tokens(owner_ids: list[str]) -> list[str]:
    cur = db.device_tokens.find({"owner": {"$in": owner_ids}})
    return [d["token"] async for d in cur]


# ---------- In-app notifications ----------
async def notify_in_app(to: str, title: str, body: str, link: str = "", kind: str = "info") -> None:
    doc = {"_id": new_id(), "to": to, "title": title, "body": body, "link": link,
           "kind": kind, "read": False, "createdAt": now()}
    await db.notifications.insert_one(doc)
    from app.realtime import emit_to
    await emit_to(f"user:{to}", "notification", {"title": title, "body": body, "link": link, "kind": kind})
