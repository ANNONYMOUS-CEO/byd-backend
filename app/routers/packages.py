from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.catalog import BENEFIT_LABELS
from app.db import db
from app.notify import notify_in_app, send_sms
from app.config import settings
from app.security import MANAGERS, current_staff, require_roles
from app.utils import clean, naira, new_id, now

router = APIRouter(prefix="/packages", tags=["packages"])


class Benefit(BaseModel):
    key: str
    qty: int


class PlanIn(BaseModel):
    name: str
    vehicleClass: str = "ev"         # standard_hybrid, premium_hybrid, ev
    durationMonths: int = 12
    price: int
    tier: str = "gold"               # gold (1 year) / black (2 years) - matches Owner Card colour
    benefits: list[Benefit]
    discounts: dict = {}             # labour, parts, nextCar (percent)
    extras: list[str] = []
    active: bool = True


@router.get("/plans")
async def list_plans(user: dict = Depends(current_staff)):
    return [clean(p) async for p in db.package_plans.find({}).sort([("durationMonths", -1), ("price", -1)])]


@router.post("/plans")
async def add_plan(body: PlanIn, user: dict = Depends(require_roles(*MANAGERS))):
    doc = {"_id": new_id(), **body.model_dump(), "createdAt": now()}
    await db.package_plans.insert_one(doc)
    return clean(doc)


class Sell(BaseModel):
    customerId: str
    planId: str
    paymentRef: str = ""


@router.post("/sell")
async def sell(body: Sell, user: dict = Depends(current_staff)):
    plan = await db.package_plans.find_one({"_id": body.planId, "active": True})
    cust = await db.customers.find_one({"_id": body.customerId})
    if not plan or not cust:
        raise HTTPException(404, "Plan or customer not found.")
    # end any current package
    await db.customer_packages.update_many({"customerId": cust["_id"], "status": "active"}, {"$set": {"status": "replaced"}})
    start = now()
    doc = {"_id": new_id(), "customerId": cust["_id"], "planId": plan["_id"], "planName": plan["name"],
           "tier": plan["tier"], "price": plan["price"], "startDate": start,
           "endDate": start + timedelta(days=30 * plan["durationMonths"]),
           "benefits": [{"key": b["key"], "label": BENEFIT_LABELS.get(b["key"], b["key"]), "total": b["qty"], "used": 0}
                        for b in plan["benefits"]],
           "discounts": plan.get("discounts", {}), "extras": plan.get("extras", []),
           "status": "active", "soldBy": user["_id"], "soldByName": user["name"], "paymentRef": body.paymentRef}
    await db.customer_packages.insert_one(doc)
    await notify_in_app(cust["_id"], "Your package is active", f"{plan['name']} is now active on your account.",
                        f"/o/{cust['ownerId']}", "package")
    await send_sms(cust.get("phone"), f"{settings.COMPANY_NAME}: {plan['name']} ({naira(plan['price'])}) is active. "
                                      f"Scan your Owner QR any time to book service.")
    return clean(doc)
