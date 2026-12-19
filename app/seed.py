"""Realistic sample data for the demo. Runs once, only when the database is empty."""
import random
from datetime import timedelta

from app.catalog import BENEFIT_LABELS, SERVICE_BY_KEY, VAT_RATE
from app.db import db
from app.security import hash_secret
from app.utils import new_id, now, short_code

DEMO_PASSWORD = "Demo@2026"

STAFF = [
    ("md", "MD (demo account)", "md@demo.autosuite", "+2348030000001"),
    ("manager", "Aisha Bello", "manager@demo.autosuite", "+2348030000002"),
    ("sales", "Chinedu Okafor", "sales@demo.autosuite", "+2348030000003"),
    ("sales", "Fatima Yusuf", "fatima@demo.autosuite", "+2348030000004"),
    ("service", "Musa Ibrahim", "service@demo.autosuite", "+2348030000005"),
    ("service", "Grace Eze", "grace@demo.autosuite", "+2348030000006"),
    ("technician", "Samuel Danjuma", "tech@demo.autosuite", "+2348030000007"),
    ("frontdesk", "Blessing Okon", "desk@demo.autosuite", "+2348030000008"),
]

VEHICLES = [
    dict(model="BYD Seal", trim="Premium AWD", powertrain="EV", bodyType="Sedan", price=None, colorHex="#1f4f94", color="Atlantis Blue", rangeKm=520, seats=5, powerHp=523, featured=True,
         description="A low, fast electric saloon with a quiet cabin and long range."),
    dict(model="BYD Sealion 7", trim="Excellence AWD", powertrain="EV", bodyType="SUV", price=None, colorHex="#6b7f8e", color="Shark Grey", rangeKm=502, seats=5, powerHp=523, featured=True,
         description="A coupe-style electric SUV with space for the family and serious performance."),
    dict(model="BYD Atto 3", trim="Extended Range", powertrain="EV", bodyType="SUV", price=42000000, colorHex="#e8e8e8", color="Ski White", rangeKm=420, seats=5, powerHp=201,
         description="The easy-to-live-with electric SUV for city and weekend drives."),
    dict(model="BYD Dolphin", trim="Design", powertrain="EV", bodyType="Hatchback", price=33000000, colorHex="#c0392b", color="Coral Red", rangeKm=427, seats=5, powerHp=201,
         description="Compact, clever and simple to park, made for daily Abuja driving."),
    dict(model="BYD Song Plus DM-i", trim="Flagship", powertrain="PHEV", bodyType="SUV", price=47000000, colorHex="#20262c", color="Time Grey", rangeKm=1100, seats=5, powerHp=218,
         description="Electric for daily trips, petrol for long journeys: no range worries."),
    dict(model="BYD Leopard 5", trim="Ultra 4WD", powertrain="PHEV", bodyType="SUV", price=None, colorHex="#2f5d3a", color="Forest Green", rangeKm=1200, seats=5, powerHp=677, featured=True,
         description="A rugged plug-in hybrid off-roader with huge power and comfort."),
    dict(model="BYD Ti7 DM-p", trim="7-seat AWD", powertrain="PHEV", bodyType="SUV", price=None, colorHex="#8a8f94", color="Silver", rangeKm=1000, seats=7, powerHp=402,
         description="A boxy seven-seat family SUV with all-wheel drive and plug-in flexibility."),
    dict(model="BYD Seagull", trim="Freedom", powertrain="EV", bodyType="Hatchback", price=39000000, colorHex="#9ad3c8", color="Mint", rangeKm=405, seats=4, powerHp=74,
         description="The small, smart electric city car."),
]

PLANS = [
    dict(name="CarePlus 2-Year EV", vehicleClass="ev", durationMonths=24, price=1350000, tier="black",
         benefits=[("maintenance", 6), ("fluids", 2), ("car_wash", 100), ("roadside", 6), ("inspection", 6), ("ac_service", 6), ("charging", 24)],
         discounts={"labour": 20, "parts": 20, "nextCar": 10}),
    dict(name="CarePlus 2-Year Hybrid", vehicleClass="standard_hybrid", durationMonths=24, price=2150000, tier="black",
         benefits=[("maintenance", 6), ("fluids", 2), ("car_wash", 100), ("roadside", 6), ("inspection", 3), ("ac_service", 4), ("charging", 20)],
         discounts={"labour": 20, "parts": 20, "nextCar": 10}),
    dict(name="CarePlus 1-Year EV", vehicleClass="ev", durationMonths=12, price=850000, tier="gold",
         benefits=[("maintenance", 3), ("fluids", 1), ("car_wash", 50), ("roadside", 3), ("inspection", 3), ("ac_service", 3), ("charging", 12)],
         discounts={"labour": 10, "parts": 10, "nextCar": 5}),
    dict(name="CarePlus 1-Year Hybrid", vehicleClass="standard_hybrid", durationMonths=12, price=1200000, tier="gold",
         benefits=[("maintenance", 3), ("fluids", 1), ("car_wash", 50), ("roadside", 3), ("inspection", 1), ("ac_service", 2), ("charging", 10)],
         discounts={"labour": 10, "parts": 10, "nextCar": 5}),
]

CUSTOMERS = [
    ("Tobi Adeyemi", "+2348031112222", "tobi@example.com", "BYD Seal", "ABJ 482 KD", "TOBI-SEAL"),
    ("Hauwa Sani", "+2348032223333", "hauwa@example.com", "BYD Atto 3", "ABJ 115 GW", "AB-7K4Q9"),
    ("Emeka Nwosu", "+2348033334444", "emeka@example.com", "BYD Song Plus DM-i", "KUJ 903 AA", None),
    ("Zainab Lawal", "+2348034445555", "zainab@example.com", "BYD Dolphin", "ABJ 776 MT", None),
    ("Ifeanyi Obi", "+2348035556666", "ifeanyi@example.com", "BYD Leopard 5", "RBC 221 AB", None),
    ("Ngozi Udo", "+2348036667777", "ngozi@example.com", "BYD Sealion 7", "ABJ 330 WZ", None),
    ("Abdullahi Musa", "+2348037778888", "", "BYD Seagull", "GWA 512 KD", None),
    ("Kemi Bankole", "+2348038889999", "kemi@example.com", "BYD Ti7 DM-p", "ABJ 909 AS", None),
    ("Yusuf Garba", "+2348039990000", "yusuf@example.com", "BYD Atto 3", "BWR 144 AB", None),
    ("Chiamaka Ibe", "+2348031230001", "chiamaka@example.com", "BYD Seal", "ABJ 601 MA", None),
    ("Olumide Ajayi", "+2348031230002", "olumide@example.com", "BYD Song Plus DM-i", "ABJ 287 GK", None),
    ("Halima Ahmed", "+2348031230003", "halima@example.com", "BYD Dolphin", "ABJ 450 JB", None),
]

LEADS = [
    ("test_drive", "Rasheed Bello", "+2348051110001", "BYD Sealion 7", "new"),
    ("quote", "Amaka Eze", "+2348051110002", "BYD Seal", "contacted"),
    ("video_walkaround", "Dr. Kunle Ade", "+2348051110003", "BYD Leopard 5", "test_drive"),
    ("test_drive", "Maryam Idris", "+2348051110004", "BYD Atto 3", "negotiation"),
    ("trade_in", "Segun Ola", "+2348051110005", "BYD Song Plus DM-i", "reserved"),
    ("quote", "Federal Agency Fleet Unit", "+2348051110006", "BYD Dolphin x 5", "negotiation"),
    ("package", "Peter Okon", "+2348051110007", "CarePlus 2-Year EV", "new"),
    ("test_drive", "Bisi Coker", "+2348051110008", "BYD Seagull", "sold"),
    ("quote", "Usman Bala", "+2348051110009", "BYD Ti7 DM-p", "sold"),
    ("contact", "Joy Nnaji", "+2348051110010", "", "lost"),
]


async def seed_if_empty() -> bool:
    if await db.users.count_documents({}) > 0:
        return False
    t = now()
    rnd = random.Random(7)

    staff_ids = {}
    for role, name, email, phone in STAFF:
        uid = new_id()
        staff_ids.setdefault(role, []).append(uid)
        await db.users.insert_one({"_id": uid, "role": role, "name": name, "email": email, "phone": phone,
                                   "passwordHash": hash_secret(DEMO_PASSWORD), "active": True,
                                   "onDuty": role == "service", "createdAt": t - timedelta(days=200)})

    for i, v in enumerate(VEHICLES):
        await db.vehicles.insert_one({"_id": new_id(), **v, "year": 2026, "status": "available", "images": [], "spin": [],
                                      "panorama": "", "published": True, "createdAt": t - timedelta(days=30 - i)})

    plan_docs = []
    for p in PLANS:
        doc = {"_id": new_id(), **{k: v for k, v in p.items() if k != "benefits"},
               "benefits": [{"key": k, "qty": q} for k, q in p["benefits"]], "extras": ["24-hour support line"],
               "active": True, "createdAt": t - timedelta(days=120)}
        plan_docs.append(doc)
        await db.package_plans.insert_one(doc)

    sales = staff_ids["sales"]
    service_ids = staff_ids["service"]
    names = {u["_id"]: u["name"] async for u in db.users.find({})}
    for idx, (name, phone, email, model, plate, owner_id) in enumerate(CUSTOMERS):
        cid = new_id()
        joined = t - timedelta(days=rnd.randint(10, 300))
        oid = owner_id if owner_id and owner_id.startswith("AB-") else f"AB-{''.join(rnd.choice('ABCDEFGHJKMNPQRSTUVWXYZ23456789') for _ in range(5))}"
        history = []
        changed = False
        if owner_id and not owner_id.startswith("AB-"):
            history, oid, changed = [oid], owner_id, True
        staff_id = sales[idx % len(sales)]
        await db.customers.insert_one({
            "_id": cid, "ownerId": oid, "ownerIdHistory": history, "ownerIdChanged": changed,
            "name": name, "phone": phone, "email": email or None, "address": "Abuja", "birthday": "", "notes": "",
            "consent": {"marketing": True, "at": joined, "by": staff_id},
            "vehicles": [{"id": new_id()[:10], "model": model, "plate": plate, "vin": "", "color": "", "year": 2025}],
            "staffId": staff_id, "cardStatus": "active", "createdAt": joined, "createdBy": staff_id})

        is_hybrid = "DM" in model or "Leopard" in model
        if idx < 8:  # most owners bought a package
            plan = [p for p in plan_docs if (p["vehicleClass"] != "ev") == is_hybrid][idx % 2]
            start = joined + timedelta(days=1)
            used = {"maintenance": rnd.randint(0, 2), "car_wash": rnd.randint(2, 20), "charging": rnd.randint(0, 6)}
            await db.customer_packages.insert_one({
                "_id": new_id(), "customerId": cid, "planId": plan["_id"], "planName": plan["name"], "tier": plan["tier"],
                "price": plan["price"], "startDate": start, "endDate": start + timedelta(days=30 * plan["durationMonths"]),
                "benefits": [{"key": b["key"], "label": BENEFIT_LABELS[b["key"]], "total": b["qty"],
                              "used": min(b["qty"], used.get(b["key"], 0))} for b in plan["benefits"]],
                "discounts": plan["discounts"], "extras": plan["extras"], "status": "active",
                "soldBy": staff_id, "soldByName": names[staff_id], "paymentRef": ""})

        # past service history with ratings
        for k in range(rnd.randint(0, 2)):
            svc = SERVICE_BY_KEY[rnd.choice(["maintenance", "car_wash", "ac_service", "charging", "inspection"])]
            when = joined + timedelta(days=20 + k * 40)
            if when > t:
                continue
            adv = service_ids[k % len(service_ids)]
            total = round(svc["price"] * (1 + VAT_RATE))
            await db.bookings.insert_one({
                "_id": new_id(), "ref": short_code("SV"), "customerId": cid, "ownerId": oid, "customerName": name,
                "customerPhone": phone, "vehicle": {"model": model, "plate": plate}, "service": svc["key"],
                "serviceLabel": svc["label"], "mode": "branch", "scheduledAt": when, "location": None, "notes": "",
                "coverage": {"covered": False, "packageId": None, "planName": None, "benefit": svc["benefit"]},
                "document": {"type": "invoice", "number": short_code("INV"),
                             "items": [{"label": svc["label"], "amount": svc["price"]}], "subtotal": svc["price"],
                             "vat": total - svc["price"], "total": total, "issuedAt": when},
                "status": "collected",
                "timeline": [{"status": s, "at": when + timedelta(minutes=m), "by": names[adv]}
                             for s, m in [("booked", 0), ("accepted", rnd.randint(2, 9)), ("checked_in", 40),
                                          ("in_service", 55), ("ready", 150), ("collected", 200)]],
                "assignedTo": adv, "assignedName": names[adv], "acceptedAt": when + timedelta(minutes=rnd.randint(2, 9)),
                "staffOwner": staff_id, "alert": {"callPlaced": False, "escalated": False},
                "rating": {"stars": rnd.choice([4, 5, 5, 5]), "comment": "", "at": when + timedelta(hours=5)},
                "redeemed": True, "createdAt": when})

    for i, (kind, name, phone, model, stage) in enumerate(LEADS):
        await db.leads.insert_one({"_id": new_id(), "type": kind, "name": name, "phone": phone, "email": None,
                                   "model": model, "vehicleId": "", "preferredDate": "", "message": "",
                                   "source": rnd.choice(["website", "instagram", "walk-in", "referral"]),
                                   "stage": stage, "staffId": None if stage == "new" else sales[i % len(sales)],
                                   "stageAt": t - timedelta(days=rnd.randint(0, 20)), "notes": [], "ip": "seed",
                                   "createdAt": t - timedelta(days=rnd.randint(0, 25))})
    return True
