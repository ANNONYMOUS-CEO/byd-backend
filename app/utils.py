import random
import re
import secrets
import uuid
from datetime import datetime, timezone

# Owner IDs avoid look-alike characters (O/0, I/1, L)
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_BLOCKED = {"ADMIN", "STAFF", "SUPPORT", "FUCK", "SHIT", "SEX", "NUDE", "KILL", "SCAM", "FRAUD"}


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt) -> str | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        return dt
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def new_id() -> str:
    return uuid.uuid4().hex


def generate_owner_id() -> str:
    return "AB-" + "".join(random.choice(_ALPHABET) for _ in range(5))


def normalise_owner_id(raw: str) -> str:
    return re.sub(r"\s+", "", raw or "").upper()


def validate_custom_owner_id(value: str) -> str | None:
    """Return an error message, or None if the ID is acceptable."""
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{3,13}[A-Z0-9]", value):
        return "Use 5 to 15 letters or numbers (dashes allowed in the middle)."
    plain = value.replace("-", "")
    if any(word in plain for word in _BLOCKED):
        return "That ID is not allowed. Please choose another."
    return None


def short_code(prefix: str) -> str:
    return f"{prefix}-{secrets.randbelow(900000) + 100000}"


def clean(doc: dict | None) -> dict | None:
    """Turn a Mongo document into JSON-friendly data."""
    if doc is None:
        return None
    out = {}
    for k, v in doc.items():
        if k in ("passwordHash", "pinHash", "codeHash"):
            continue
        if k == "_id":
            out["id"] = v
        elif isinstance(v, datetime):
            out[k] = iso(v)
        elif isinstance(v, list):
            out[k] = [clean(i) if isinstance(i, dict) else (iso(i) if isinstance(i, datetime) else i) for i in v]
        elif isinstance(v, dict):
            out[k] = clean(v)
        else:
            out[k] = v
    return out


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 4:
        return "your phone"
    return "•••• " + digits[-4:]


def naira(amount: float | int) -> str:
    return "₦{:,.0f}".format(amount or 0)


_TITLES = {"DR", "DR.", "MR", "MR.", "MRS", "MRS.", "MS", "MS.", "MISS", "CHIEF", "ALHAJI", "ALHAJA", "HAJIA", "ENGR",
           "ENGR.", "PROF", "PROF.", "BARR", "BARR.", "HON", "HON.", "SIR", "PASTOR", "REV", "REV."}


def first_name(full: str | None) -> str:
    """'Dr. Ada Okeke' -> 'Ada' so greetings read naturally."""
    parts = (full or "").split()
    return next((p for p in parts if p.upper() not in _TITLES), parts[0] if parts else "")
