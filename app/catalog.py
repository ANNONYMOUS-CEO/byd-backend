"""Services a customer can book from their QR page, and the package benefit each one uses."""

SERVICES = [
    {"key": "maintenance", "label": "Maintenance", "benefit": "maintenance", "price": 150000,
     "icon": "wrench", "minutes": 120, "desc": "Scheduled service and full check"},
    {"key": "car_wash", "label": "Car wash", "benefit": "car_wash", "price": 15000,
     "icon": "droplet", "minutes": 45, "desc": "Exterior and interior wash"},
    {"key": "ac_service", "label": "AC service", "benefit": "ac_service", "price": 60000,
     "icon": "snow", "minutes": 60, "desc": "Air-conditioning check and clean"},
    {"key": "inspection", "label": "Electric-system check", "benefit": "inspection", "price": 80000,
     "icon": "bolt", "minutes": 60, "desc": "Battery, motor and electronics inspection"},
    {"key": "charging", "label": "Charging", "benefit": "charging", "price": 25000,
     "icon": "plug", "minutes": 40, "desc": "Fast charge at the branch"},
    {"key": "repair", "label": "Repair", "benefit": None, "price": 0,
     "icon": "tools", "minutes": 120, "desc": "Tell us the problem; we quote after inspection"},
    {"key": "roadside", "label": "I'm stuck", "benefit": "roadside", "price": 50000,
     "icon": "sos", "minutes": 0, "desc": "Roadside help where you are"},
]
SERVICE_BY_KEY = {s["key"]: s for s in SERVICES}

BENEFIT_LABELS = {
    "maintenance": "Maintenance visits",
    "fluids": "Fluid replacements",
    "car_wash": "Car washes",
    "roadside": "Roadside assistance",
    "inspection": "Electric-system checks",
    "ac_service": "AC services",
    "charging": "Charging sessions",
}

STATUS_FLOW = ["booked", "accepted", "checked_in", "in_service", "ready", "collected"]
STATUS_LABELS = {
    "booked": "Booked", "accepted": "Accepted", "checked_in": "Checked in",
    "in_service": "In service", "ready": "Ready", "collected": "Collected", "cancelled": "Cancelled",
}
LEAD_STAGES = ["new", "contacted", "test_drive", "negotiation", "reserved", "sold", "lost"]
VAT_RATE = 0.075
