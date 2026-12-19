from datetime import timedelta

from fastapi import APIRouter, Depends

from app.catalog import LEAD_STAGES
from app.db import db
from app.security import MANAGERS, current_staff
from app.utils import clean, now

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _aware(dt, ref):
    return dt if dt.tzinfo else dt.replace(tzinfo=ref.tzinfo)


@router.get("")
async def overview(user: dict = Depends(current_staff)):
    t = now()
    month_start = t.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    day_start = t.replace(hour=0, minute=0, second=0, microsecond=0)
    is_mgr = user["role"] in MANAGERS
    cq = {} if is_mgr or user["role"] != "sales" else {"staffId": user["_id"]}

    customers = [c async for c in db.customers.find(cq)]
    leads = [l async for l in db.leads.find({} if is_mgr else {"$or": [{"staffId": user["_id"]}, {"staffId": None}]})]
    bookings = [b async for b in db.bookings.find({})]
    packages = [p async for p in db.customer_packages.find({})]
    staff = [u async for u in db.users.find({"active": True})]

    open_b = [b for b in bookings if b["status"] not in ("collected", "cancelled")]
    today_b = [b for b in bookings if _aware(b["createdAt"], t) >= day_start]
    waiting = [b for b in bookings if b["status"] == "booked"]
    responses = [(_aware(b["acceptedAt"], t) - _aware(b["createdAt"], t)).total_seconds()
                 for b in bookings if b.get("acceptedAt")]
    ratings = [b["rating"]["stars"] for b in bookings if b.get("rating")]
    active_pk = [p for p in packages if p["status"] == "active" and _aware(p["endDate"], t) >= t]
    month_pk = [p for p in packages if _aware(p["startDate"], t) >= month_start]
    service_rev = sum(b["document"]["total"] for b in bookings if b["status"] == "collected")

    by_staff = []
    if is_mgr:
        for u in staff:
            by_staff.append({
                "id": u["_id"], "name": u["name"], "role": u["role"],
                "customers": sum(1 for c in customers if c.get("staffId") == u["_id"]),
                "leadsSold": sum(1 for l in leads if l.get("staffId") == u["_id"] and l["stage"] == "sold"),
                "packagesSold": sum(1 for p in packages if p.get("soldBy") == u["_id"]),
                "jobsAccepted": sum(1 for b in bookings if b.get("assignedTo") == u["_id"]),
            })
        by_staff.sort(key=lambda r: (r["leadsSold"] + r["packagesSold"] + r["jobsAccepted"]), reverse=True)

    services = {}
    for b in bookings:
        services[b["serviceLabel"]] = services.get(b["serviceLabel"], 0) + 1

    return {
        "role": user["role"],
        "kpis": {
            "customers": len(customers),
            "newCustomersMonth": sum(1 for c in customers if _aware(c["createdAt"], t) >= month_start),
            "openLeads": sum(1 for l in leads if l["stage"] not in ("sold", "lost")),
            "carsSoldMonth": sum(1 for l in leads if l["stage"] == "sold" and l.get("stageAt") and _aware(l["stageAt"], t) >= month_start),
            "openJobs": len(open_b), "bookingsToday": len(today_b), "waiting": len(waiting),
            "avgResponseMin": round(sum(responses) / len(responses) / 60, 1) if responses else None,
            "rating": round(sum(ratings) / len(ratings), 1) if ratings else None,
            "activePackages": len(active_pk),
            "packageRevenueMonth": sum(p["price"] for p in month_pk),
            "packageRevenueTotal": sum(p["price"] for p in packages),
            "serviceRevenue": service_rev,
        },
        "pipeline": [{"stage": s, "count": sum(1 for l in leads if l["stage"] == s)} for s in LEAD_STAGES],
        "services": [{"label": k, "count": v} for k, v in sorted(services.items(), key=lambda x: -x[1])],
        "staff": by_staff,
        "recentBookings": [clean(b) for b in sorted(bookings, key=lambda x: _aware(x["createdAt"], t), reverse=True)[:8]],
    }
