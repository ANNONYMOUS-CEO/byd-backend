import httpx, sys, time
B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/api"
c = httpx.Client(timeout=20)
def ok(r):
    if r.status_code >= 400:
        print("FAIL", r.request.method, r.request.url, r.status_code, r.text[:300]); sys.exit(1)
    return r.json()
print("health", ok(c.get(B+"/health")))
md = ok(c.post(B+"/auth/staff/login", json={"email":"md@demo.autosuite","password":"Demo@2026"}))
H = {"Authorization": "Bearer "+md["token"]}
sales = ok(c.post(B+"/auth/staff/login", json={"email":"sales@demo.autosuite","password":"Demo@2026"}))
HS = {"Authorization": "Bearer "+sales["token"]}
svc = ok(c.post(B+"/auth/staff/login", json={"email":"service@demo.autosuite","password":"Demo@2026"}))
HV = {"Authorization": "Bearer "+svc["token"]}
d = ok(c.get(B+"/dashboard", headers=H)); print("kpis", d["kpis"])
print("sales sees", len(ok(c.get(B+"/customers", headers=HS))), "md sees", len(ok(c.get(B+"/customers", headers=H))))
new = ok(c.post(B+"/customers", headers=HS, json={"name":"Demo Buyer","phone":"+2348099990000","email":"demo@example.com","vehicle":{"model":"BYD Seal","plate":"ABJ 100 XY"}}))
print("new customer", new["ownerId"], new["qrUrl"])
plans = ok(c.get(B+"/packages/plans", headers=HS))
pk = ok(c.post(B+"/packages/sell", headers=HS, json={"customerId":new["id"],"planId":plans[0]["id"]}))
print("package", pk["planName"], pk["benefits"][0])
r = c.get(B+f"/customers/{new['id']}/qr.png"); print("qr png", r.status_code, r.headers["content-type"], len(r.content))
pub = ok(c.get(B+f"/public/o/{new['ownerId']}")); print("public scan", pub)
print("old id redirect", ok(c.get(B+"/public/o/"+ok(c.get(B+"/customers/by-owner/TOBI-SEAL", headers=H))["ownerIdHistory"][0]))["ownerId"])
code = ok(c.post(B+"/auth/owner/request-code", json={"ownerId":new["ownerId"]})); print("code", code)
tok = ok(c.post(B+"/auth/owner/verify", json={"ownerId":new["ownerId"],"code":code["demoCode"]}))
HO = {"Authorization": "Bearer "+tok["token"]}
me = ok(c.get(B+"/owner/me", headers=HO)); print("me services", [(s["key"], s["covered"], s["left"]) for s in me["services"]])
bk = ok(c.post(B+"/owner/bookings", headers=HO, json={"service":"maintenance","mode":"now"}))
print("booking", bk["ref"], bk["document"]["type"], bk["document"]["total"], bk["status"])
bk2 = ok(c.post(B+"/owner/bookings", headers=HO, json={"service":"repair","mode":"branch","notes":"Noise from front"}))
print("repair", bk2["document"]["type"], bk2["document"]["total"])
for st in ["accepted","checked_in","in_service","ready","collected"]:
    b = ok(c.post(B+f"/bookings/{bk['id']}/status", headers=HV, json={"status":st}))
print("final", b["status"], b["assignedName"], len(b["timeline"]))
me = ok(c.get(B+"/owner/me", headers=HO)); print("maintenance left now", [s["left"] for s in me["services"] if s["key"]=="maintenance"])
print("rate", ok(c.post(B+f"/owner/bookings/{bk['id']}/rate", headers=HO, json={"stars":5})))
print("change id", ok(c.post(B+"/owner/owner-id", headers=HO, json={"newId":"demo-seal"})))
r = c.post(B+"/owner/owner-id", headers=HO, json={"newId":"again1"}); print("second change blocked", r.status_code)
print("contact owner", ok(c.post(B+"/public/o/DEMO-SEAL/contact", json={"reason":"lights_on"})))
print("lead", ok(c.post(B+"/public/leads", json={"type":"test_drive","name":"Web Visitor","phone":"0801","model":"BYD Seal"})))
seg = ok(c.get(B+"/broadcasts/segments", headers=HS)); print("sales segments", seg)
r = c.post(B+"/broadcasts", headers=HS, json={"segment":"all","subject":"x","body":"y"}); print("sales->all blocked", r.status_code)
bc = ok(c.post(B+"/broadcasts", headers=HS, json={"segment":"mine","subject":"Service week, {{name}}","body":"Hello {{name}}, free checks this week."})); print("broadcast", bc["recipients"], bc["emailsQueued"])
print("leads", len(ok(c.get(B+"/leads", headers=H))), "notifications md", ok(c.get(B+"/notifications", headers=H))["unread"])
print("dashboard after", ok(c.get(B+"/dashboard", headers=H))["kpis"])
print("ALL OK")
