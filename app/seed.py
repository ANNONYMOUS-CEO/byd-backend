"""Realistic demo data so the app can be tested as a business already running on it.

Runs automatically on first start when SEED_DEMO=true and the database is empty.
Reset any time (works with MongoDB Atlas too):   python -m app.seed --reset
"""
import asyncio
import random
import secrets
import sys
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
    ("sales", "David Akpan", "david@demo.autosuite", "+2348030000009"),
    ("service", "Musa Ibrahim", "service@demo.autosuite", "+2348030000005"),
    ("service", "Grace Eze", "grace@demo.autosuite", "+2348030000006"),
    ("technician", "Samuel Danjuma", "tech@demo.autosuite", "+2348030000007"),
    ("technician", "Ibrahim Lawal", "tech2@demo.autosuite", "+2348030000010"),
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
    dict(model="BYD Atto 2", trim="Boost", powertrain="EV", bodyType="SUV", price=36500000, colorHex="#3a6ea5", color="Cosmos Blue", rangeKm=312, seats=5, powerHp=174, status="reserved",
         description="A compact electric SUV that's easy on the wallet."),
    dict(model="BYD Shark 6", trim="DMO 4WD", powertrain="PHEV", bodyType="SUV", price=None, colorHex="#5b5f63", color="Gunmetal", rangeKm=840, seats=5, powerHp=430,
         description="A plug-in hybrid pick-up for work and weekend adventures."),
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

FIRST = ["Tobi", "Hauwa", "Emeka", "Zainab", "Ifeanyi", "Ngozi", "Abdullahi", "Kemi", "Yusuf", "Chiamaka", "Olumide", "Halima",
         "Segun", "Amina", "Uche", "Funmi", "Bashir", "Adaeze", "Tunde", "Maryam", "Obinna", "Bisola", "Sani", "Ebere",
         "Kelechi", "Rukayat", "Femi", "Nkechi", "Aliyu", "Temitope"]
LAST = ["Adeyemi", "Sani", "Nwosu", "Lawal", "Obi", "Udo", "Musa", "Bankole", "Garba", "Ibe", "Ajayi", "Ahmed", "Ola",
        "Bello", "Okeke", "Adebayo", "Umar", "Eze", "Balogun", "Idris", "Okafor", "Coker", "Abubakar", "Onu", "Nnaji",
        "Salami", "Oyelaran", "Chukwu", "Danladi", "Afolabi"]
TITLES = ["", "", "", "", "Dr. ", "Engr. ", "Barr. ", "Chief "]
AREAS = ["Maitama", "Asokoro", "Wuse 2", "Guzape", "Gwarinpa", "Jabi", "Katampe", "Life Camp", "Lokogoma", "Kado"]
PLATE_LGAS = ["ABJ", "KUJ", "GWA", "BWR", "RBC", "AMC"]
LEAD_NAMES = ["Rasheed Bello", "Amaka Eze", "Dr. Kunle Ade", "Maryam Idris", "Segun Ola", "Federal Agency Fleet Unit",
              "Peter Okon", "Bisi Coker", "Usman Bala", "Joy Nnaji", "Hadiza Yakubu", "Victor Etim", "Grace Amadi",
              "Lanre Bakare", "Zara Mohammed", "Chidi Obi", "Ruth Abah", "Ahmed Tijani", "Patience Ekwueme",
              "NGO Logistics Desk", "Ikenna Ude", "Sadiya Bala", "Kolawole Peters", "Ese Omoregie"]
RATING_COMMENTS = ["Fast and professional.", "Car came back spotless.", "Great communication, thank you.", "", "", "Quick turnaround."]


def plate(rnd):
    return f"{rnd.choice(PLATE_LGAS)} {rnd.randint(100, 999)} {rnd.choice('ABCDEFGHJKLMNPRSTUVWXYZ')}{rnd.choice('ABCDEFGHJKLMNPRSTUVWXYZ')}"


def owner_code(rnd):
    return "AB-" + "".join(rnd.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(5))


def booking_doc(rnd, cust, svc, when, status, names, advisor, tech=None, pkg=None, staff_owner=None, guest=False):
    covered = pkg is not None
    if covered:
        items = [{"label": f"{svc['label']} ({cust['vehicles'][0]['model']})", "amount": svc["price"]},
                 {"label": f"Covered by {pkg['planName']}", "amount": -svc["price"]}]
        doc = {"type": "voucher", "number": short_code("VC"), "items": items, "subtotal": 0, "vat": 0, "total": 0, "issuedAt": when}
    elif svc["key"] == "repair":
        doc = {"type": "estimate", "number": short_code("INV"), "items": [{"label": svc["label"], "amount": 0}],
               "subtotal": 0, "vat": 0, "total": 0, "issuedAt": when}
    else:
        vat = round(svc["price"] * VAT_RATE)
        doc = {"type": "invoice", "number": short_code("INV"), "items": [{"label": svc["label"], "amount": svc["price"]}],
               "subtotal": svc["price"], "vat": vat, "total": svc["price"] + vat, "issuedAt": when}
    flow = ["booked", "accepted", "checked_in", "in_service", "ready", "collected"]
    upto = flow.index(status)
    gaps = [0, rnd.randint(2, 9), 35, 50, 150, 200]
    timeline = [{"status": s, "at": when + timedelta(minutes=gaps[i]), "by": ("website" if guest else "owner") if i == 0 else names[advisor]}
                for i, s in enumerate(flow[: upto + 1])]
    b = {
        "_id": new_id(), "ref": short_code("SV"), "customerId": None if guest else cust["_id"],
        "ownerId": None if guest else cust["ownerId"], "guest": guest, "trackToken": secrets.token_urlsafe(12),
        "source": "website" if guest else "owner", "customerName": cust["name"], "customerPhone": cust["phone"],
        "vehicle": cust["vehicles"][0], "service": svc["key"], "serviceLabel": svc["label"],
        "mode": "come_to_me" if svc["key"] == "roadside" else "branch", "scheduledAt": when,
        "location": {"lat": 9.0579, "lng": 7.4951, "address": "Near Jabi Lake Mall"} if svc["key"] == "roadside" else None,
        "notes": "", "coverage": {"covered": covered, "packageId": pkg["_id"] if pkg else None,
                                  "planName": pkg["planName"] if pkg else None, "benefit": svc["benefit"]},
        "document": doc, "status": status, "timeline": timeline,
        "assignedTo": advisor if upto >= 1 else None, "assignedName": names[advisor] if upto >= 1 else None,
        "acceptedAt": timeline[1]["at"] if upto >= 1 else None,
        "technicianId": tech, "technicianName": names.get(tech) if tech else None,
        "staffOwner": staff_owner, "alert": {"callPlaced": True, "escalated": True},
        "rating": None, "redeemed": status == "collected" and covered, "createdAt": when,
    }
    if status == "collected" and rnd.random() < 0.8:
        b["rating"] = {"stars": rnd.choice([4, 5, 5, 5, 5]), "comment": rnd.choice(RATING_COMMENTS), "at": when + timedelta(hours=5)}
    return b


async def seed_demo() -> None:
    t = now()
    rnd = random.Random(2026)

    ids, names = {}, {}
    for role, name, email, phone in STAFF:
        uid = new_id()
        ids.setdefault(role, []).append(uid)
        names[uid] = name
        await db.users.insert_one({"_id": uid, "role": role, "name": name, "email": email, "phone": phone,
                                   "passwordHash": hash_secret(DEMO_PASSWORD), "active": True,
                                   "onDuty": role == "service", "createdAt": t - timedelta(days=300)})
    sales, service, techs = ids["sales"], ids["service"], ids["technician"]

    for i, v in enumerate(VEHICLES):
        await db.vehicles.insert_one({"_id": new_id(), "status": "available", **v, "year": 2026, "images": [], "videos": [], "spin": [],
                                      "panorama": "", "published": True, "createdAt": t - timedelta(days=40 - i)})

    plans = []
    for p in PLANS:
        doc = {"_id": new_id(), **{k: v for k, v in p.items() if k != "benefits"},
               "benefits": [{"key": k, "qty": q} for k, q in p["benefits"]], "extras": ["24-hour support line"],
               "active": True, "createdAt": t - timedelta(days=200)}
        plans.append(doc)
        await db.package_plans.insert_one(doc)

    models = [v["model"] for v in VEHICLES]
    customers = []
    for i in range(30):
        name = f"{TITLES[i % len(TITLES)] if i > 1 else ''}{FIRST[i]} {LAST[i]}"
        model = "BYD Seal" if i == 0 else "BYD Atto 3" if i == 1 else rnd.choice(models)
        joined = t - timedelta(days=rnd.randint(1, 25) if i in (5, 9, 14, 21, 27) else rnd.randint(30, 330))
        staff_id = None if i in (13, 26) else sales[i % len(sales)]
        oid, history, changed = owner_code(rnd), [], False
        if i == 0:
            history, oid, changed = [oid], "TOBI-SEAL", True
        elif i == 1:
            oid = "AB-7K4Q9"
        email = None if i % 7 == 6 else f"{FIRST[i].lower()}.{LAST[i].lower()}@example.com"
        c = {"_id": new_id(), "ownerId": oid, "ownerIdHistory": history, "ownerIdChanged": changed, "name": name,
             "phone": f"+234803{1000000 + i * 7919:07d}"[:14], "email": email, "address": f"{rnd.choice(AREAS)}, Abuja",
             "birthday": "", "notes": "Registered from the website" if staff_id is None else "",
             "consent": {"marketing": i % 9 != 8, "at": joined, "by": staff_id or "website"},
             "vehicles": [{"id": new_id()[:10], "model": model, "plate": plate(rnd), "vin": f"LGXC{rnd.randint(10**12, 10**13 - 1)}",
                           "color": rnd.choice(["White", "Black", "Grey", "Blue", "Red", "Green"]), "year": rnd.choice([2024, 2025, 2026])}],
             "staffId": staff_id, "cardStatus": "active", "createdAt": joined, "createdBy": staff_id or "website"}
        customers.append(c)
        await db.customers.insert_one(c)

    # Packages: most owners have one; a few sold this month; a few about to expire
    pkgs = {}
    for i, c in enumerate(customers):
        if i % 5 == 4 or c["staffId"] is None:
            continue
        hybrid = any(k in c["vehicles"][0]["model"] for k in ("DM", "Leopard", "Shark"))
        options = [p for p in plans if (p["vehicleClass"] != "ev") == hybrid]
        plan = options[0] if i in (0, 3, 8) else rnd.choice(options)
        if i in (5, 6, 17):
            start = t - timedelta(days=rnd.randint(1, 10))          # sold this month
        elif i in (1, 2):
            start = t - timedelta(days=30 * plan["durationMonths"] - 12)  # ends in ~12 days
        else:
            start = max(c["createdAt"] + timedelta(days=1), t - timedelta(days=30 * plan["durationMonths"] - 40))
        pk = {"_id": new_id(), "customerId": c["_id"], "planId": plan["_id"], "planName": plan["name"], "tier": plan["tier"],
              "price": plan["price"], "startDate": start, "endDate": start + timedelta(days=30 * plan["durationMonths"]),
              "benefits": [{"key": b["key"], "label": BENEFIT_LABELS[b["key"]], "total": b["qty"], "used": 0} for b in plan["benefits"]],
              "discounts": plan["discounts"], "extras": plan["extras"], "status": "active",
              "soldBy": c["staffId"], "soldByName": names[c["staffId"]], "paymentRef": f"PAY-{rnd.randint(100000, 999999)}"}
        pkgs[c["_id"]] = pk

    # Service history (collected, most rated), deducting package benefits as the real app does
    for i, c in enumerate(customers):
        pk = pkgs.get(c["_id"])
        for k in range(rnd.randint(1, 4)):
            when = c["createdAt"] + timedelta(days=15 + k * rnd.randint(25, 60), hours=rnd.randint(8, 16))
            if when > t - timedelta(days=1):
                break
            svc = SERVICE_BY_KEY[rnd.choice(["maintenance", "car_wash", "car_wash", "ac_service", "charging", "inspection", "repair"])]
            use_pkg = pk if (pk and svc["benefit"] and when >= pk["startDate"]) else None
            if use_pkg:
                ben = next((b for b in use_pkg["benefits"] if b["key"] == svc["benefit"]), None)
                if ben and ben["used"] < ben["total"]:
                    ben["used"] += 1
                else:
                    use_pkg = None
            b = booking_doc(rnd, c, svc, when, "collected", names, rnd.choice(service), rnd.choice(techs), use_pkg, c["staffId"])
            await db.bookings.insert_one(b)
            if use_pkg:
                await db.redemptions.insert_one({"_id": new_id(), "packageId": use_pkg["_id"], "customerId": c["_id"],
                                                 "benefit": svc["benefit"], "bookingId": b["_id"], "by": b["assignedTo"], "at": when})
    for pk in pkgs.values():
        await db.customer_packages.insert_one(pk)

    # Today's live workshop board
    live = [(3, "maintenance", "in_service", 150), (7, "ac_service", "in_service", 95), (10, "car_wash", "ready", 180),
            (12, "inspection", "checked_in", 40), (16, "maintenance", "accepted", 20), (19, "charging", "booked", 4)]
    for idx, key, status, mins_ago in live:
        c = customers[idx]
        b = booking_doc(rnd, c, SERVICE_BY_KEY[key], t - timedelta(minutes=mins_ago), status, names,
                        service[idx % 2], techs[idx % 2] if status in ("in_service", "ready", "checked_in") else None,
                        pkgs.get(c["_id"]), c["staffId"])
        await db.bookings.insert_one(b)
    tomorrow = (t + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    b = booking_doc(rnd, customers[22], SERVICE_BY_KEY["maintenance"], tomorrow, "booked", names, service[0], None,
                    pkgs.get(customers[22]["_id"]), customers[22]["staffId"])
    b["createdAt"] = t - timedelta(minutes=30)
    await db.bookings.insert_one(b)
    guest = {"_id": None, "ownerId": None, "name": "Kunle Bakare", "phone": "+2348091234567",
             "vehicles": [{"id": "guest", "model": "BYD Song Plus DM-i", "plate": "ABJ 612 KL"}]}
    g = booking_doc(rnd, guest, SERVICE_BY_KEY["repair"], t - timedelta(minutes=12), "booked", names, service[0], guest=True)
    g["notes"] = "Squeaking noise when braking"
    g["mode"] = "now"
    await db.bookings.insert_one(g)

    # Buyer leads in every stage (some arrived today and are waiting to be called)
    types = ["test_drive", "quote", "video_walkaround", "trade_in", "package", "test_drive", "quote", "contact"]
    stages = ["new", "new", "new", "new", "contacted", "contacted", "test_drive", "test_drive", "negotiation", "negotiation",
              "reserved", "reserved", "sold", "sold", "sold", "sold", "lost", "lost", "new", "contacted", "test_drive",
              "negotiation", "sold", "lost"]
    for i, name in enumerate(LEAD_NAMES):
        stage = stages[i]
        created = t - timedelta(minutes=rnd.randint(5, 300)) if stage == "new" and i < 4 else t - timedelta(days=rnd.randint(1, 40))
        stage_at = t - timedelta(days=rnd.randint(0, 12)) if stage == "sold" and i < 15 else created + timedelta(days=rnd.randint(0, 5))
        typ = "trade_in" if i == 4 else types[i % len(types)]
        model = "BYD Dolphin x 5" if "Fleet" in name else rnd.choice(models)
        msg = "Current car: 2016 Toyota Camry, 110,000 km." if typ == "trade_in" else ""
        await db.leads.insert_one({"_id": new_id(), "type": typ, "name": name, "phone": f"+234805{2000000 + i * 3571:07d}"[:14],
                                   "email": None, "model": model, "vehicleId": "", "preferredDate": "", "message": msg,
                                   "source": rnd.choice(["website", "website", "instagram", "walk-in", "referral"]),
                                   "stage": stage, "staffId": None if stage == "new" else sales[i % len(sales)],
                                   "stageAt": stage_at, "notes": [], "ip": "seed", "createdAt": created})

    # Broadcast history and a few unread alerts for managers
    for subj, seg, days, rec in [("Free battery health check this week", "all", 21, 27), ("Your package renewal offer", "package_expiring", 9, 2),
                                 ("New arrival: BYD Shark 6", "mine", 4, 9)]:
        sender = ids["manager"][0] if seg != "mine" else sales[0]
        await db.broadcasts.insert_one({"_id": new_id(), "subject": subj, "body": subj, "segment": seg, "model": "",
                                        "senderId": sender, "senderName": names[sender], "recipients": rec,
                                        "emailsQueued": rec - 2, "emailsSent": rec - 2, "pushSent": rec // 2, "inApp": rec,
                                        "createdAt": t - timedelta(days=days)})
    for uid in ids["md"] + ids["manager"]:
        for title, body, link in [("2 packages ending this month", "Hauwa and Emeka's packages end soon. A renewal email is ready.", "/ops/broadcast"),
                                  ("New lead: Trade-in", "Segun Ola · BYD Song Plus DM-i", "/ops/leads")]:
            await db.notifications.insert_one({"_id": new_id(), "to": uid, "title": title, "body": body, "link": link,
                                               "kind": "info", "read": False, "createdAt": t - timedelta(hours=rnd.randint(1, 20))})
    await db.owner_messages.insert_one({"_id": new_id(), "customerId": customers[0]["_id"], "reason": "lights_on",
                                        "text": "Your car's lights are on.", "ip": "seed", "at": t - timedelta(days=3)})


async def seed_if_empty() -> bool:
    if await db.users.count_documents({}) > 0:
        return False
    await seed_demo()
    return True


async def reset() -> None:
    for name in ["users", "customers", "vehicles", "package_plans", "customer_packages", "redemptions", "bookings", "leads",
                 "broadcasts", "notifications", "owner_messages", "otps", "scan_log", "device_tokens", "activity"]:
        await db[name].delete_many({})
    await seed_demo()


if __name__ == "__main__":
    if "--reset" in sys.argv:
        asyncio.run(reset())
        print("Demo data reset. Staff password:", DEMO_PASSWORD)
    else:
        print("Usage: python -m app.seed --reset   (wipes the database and loads fresh demo data)")
