# AutoSuite: dealer platform demo (UASE Tech Studio)

A public website with a virtual showroom, plus a private staff app (web, iOS, Android) that runs sales,
customers and after-sales for an EV dealership. Every owner gets an Owner ID and QR: scan, tap a service,
and the branch phone rings.

Brand in the demo: **Volt Motors Abuja** (neutral placeholder). Change it in `backend/.env` and
`frontend/.env.local` to white-label for the client once they approve.

## What's inside

| Folder | What it is |
|---|---|
| `backend/` | FastAPI + MongoDB API, Socket.IO live updates, Resend email, Twilio SMS and voice calls, FCM push, alert escalation, demo data |
| `frontend/` | Next.js 14 website, owner QR pages and staff app; Capacitor config for iOS and Android |
| `docs/screenshots/` | Screens from the end-to-end test (handy for the AI video) |

## Run it on your PC (Windows PowerShell)

Needs Python 3.11+ and Node 20+.

```powershell
# 1) API
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # then edit .env (see below)
uvicorn app.main:asgi_app --reload --port 8000

# 2) Website + staff app (new PowerShell window)
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

Open:
- Website: http://localhost:3000 (no login links on it, by design)
- Staff app: http://localhost:3000/ops/login (hidden address)
- An owner page: http://localhost:3000/o/TOBI-SEAL

For a quick try without MongoDB, set `USE_MOCK_DB=true` in `backend/.env` (data resets on restart).

### Demo data

On first start (`SEED_DEMO=true`, empty database) the API loads a business already running: 10 staff, 10 cars in
stock, 4 care packages, 30 customers (22 with packages, 2 expiring soon), about 60 past service visits with ratings,
today's live workshop board (waiting, accepted, checked in, in service, ready), a website guest repair request,
24 buyer leads in every stage, past broadcasts and unread alerts. Before showing the MD, reset it to fresh data:

```powershell
cd backend
python -m app.seed --reset
```

### Demo logins (password for all: `Demo@2026`)

| Role | Email |
|---|---|
| MD | md@demo.autosuite |
| Branch manager | manager@demo.autosuite |
| Sales | sales@demo.autosuite, fatima@demo.autosuite |
| Service advisor (gets the ringing alerts) | service@demo.autosuite, grace@demo.autosuite |
| Technician | tech@demo.autosuite |
| Front desk | desk@demo.autosuite |

Sample owners: `TOBI-SEAL` (Black card, changed ID once) and `AB-7K4Q9` (Hauwa).
With `DEMO_MODE=true` and no SMS set up, the 4-digit access code is shown on screen.

## Phase 1: the public website (anyone, no account)

The website is the company's full site: home (hero, featured cars, ownership, BYD technology, "Electric makes sense
in Nigeria" with a Naira savings calculator, charging and FAQs, About BYD), plus Showroom, Service, Packages,
Charging, About, Contact and Help on the road. The **Quick start** button (header and home page) opens `/start`:
a focused "What would you like to do?" screen that leads straight into each task.

Everything on the website works without registering, a QR or an Owner ID:

| Visitor wants to... | Where | What happens |
|---|---|---|
| Find a car | `/showroom`, car pages | Browse; one form with three tabs: Test drive, Get the price, Video walkaround |
| Book a service | `/book-service` | 4 short steps: service, car, when, details. Price with VAT shown up front. The service desk's phones ring. The visitor gets a private live-tracking link. Optional "Create my owner account" tick box |
| Get help on the road | `/help` | One screen: what happened, share location, phone. Rings the desk as urgent, with a map link |
| Trade in a car | `/trade-in` | Current car details, then a sales advisor calls with an offer |
| Packages, contact, test drive | `/packages`, `/contact` | Simple forms that land in the buyers pipeline |
| Track a request | `/r/<id>?t=<token>` | Live status, price and directions, no account needed |

Staff turn any website visitor into a registered customer in one tap ("Register as customer" on the lead or the booking).
If a visitor types the phone number of an existing owner, the booking is flagged "Phone matches <Owner ID>" and the
package is not applied until staff confirm with the owner's QR (so nobody can use someone else's package).

## Focused by role

Each person sees only their tools, and lands on a home screen built for their job:

| Role | Home screen | Menu |
|---|---|---|
| MD / manager | Whole-business dashboard | Everything |
| Sales | "Call now": new website requests with Call, WhatsApp, Register; then follow-ups | Buyers, Customers, Broadcast, Stock, Packages |
| Service advisor / front desk | "Waiting to be accepted" (one big Accept button) and "In the workshop" | Service jobs, Customers, Broadcast, Packages |
| Technician | Only their assigned jobs, with one next-step button | Jobs |

## The 8 demo moments for the MD

1. **Website and showroom**: home, virtual showroom, car page, packages.
2. **A lead arrives**: submit "Book a test drive" on the website; it appears in Buyers pipeline with a pop-up for sales.
3. **Staff registers a customer** on a phone: Customers, New customer. Owner ID and QR are created instantly.
4. **Sale and package**: on the customer page, sell CarePlus 2-Year; the customer is notified.
5. **Print sticker and Owner Card**: "Print sticker and card" (windscreen sticker + bank-card size card, colour by package).
6. **Scan for service (the wow moment)**: scan the QR with a phone, "I'm the owner", enter the code, tap Maintenance, Come now, Confirm.
   The service advisor's screen rings with Accept / Later. The owner watches Booked, Accepted, Checked in, In service, Ready, Collected,
   gets a ₦0 voucher (or invoice), the address and a map link, then rates the visit. The package balance drops by one.
7. **Broadcast**: Broadcast, pick "Service week", send to my customers (email via Resend + in-app + push).
8. **MD dashboard**: customers, pipeline, jobs, response time, package and service revenue, rating, staff performance.

Extras to show: a stranger scanning sees nothing personal and can send an anonymous "your lights are on" alert;
if nobody accepts a booking, the system calls the advisors (after `ALERT_CALL_SECONDS`) and then the manager and MD
(after `ALERT_ESCALATE_SECONDS`). For a live demo set these to 30 and 60.

## Going live

| Service | What to set |
|---|---|
| MongoDB Atlas | `MONGO_URI`, `USE_MOCK_DB=false` |
| Render (API) | `render.yaml` is included; start command `uvicorn app.main:asgi_app --host 0.0.0.0 --port $PORT` |
| Vercel (web) | `NEXT_PUBLIC_API_URL=https://your-api.onrender.com` and the `NEXT_PUBLIC_COMPANY_*` branding values |
| Resend | `RESEND_API_KEY`, `RESEND_FROM` (verify the company domain in Resend first) |
| Twilio | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` (SMS codes, booking SMS, alert voice calls) |
| Firebase | `FCM_PROJECT_ID`, `FCM_SERVICE_ACCOUNT_JSON` (push to the staff and owner apps) |
| QR codes | `PUBLIC_WEB_URL` must be the real website address before printing stickers |
| Security | set a long random `JWT_SECRET`; `DEMO_MODE=false` and `SEED_DEMO=false` in production |

## iOS and Android (same approach as CARSTRIMS)

```powershell
cd frontend
$env:CAP_SERVER_URL="https://your-domain.com/ops"
npx cap add android
npx cap add ios        # on a Mac
npx cap sync
```

For the call-style alert on Android, add a sound file `booking_ring.mp3` to `android/app/src/main/res/raw/`;
on iOS add `booking_ring.caf` to the app bundle and enable Push Notifications + Time Sensitive Notifications.
The scanner uses `@capacitor-mlkit/barcode-scanning` in the apps and the browser camera on the web.

## Not in the demo yet (pilot phase)

- Apple Wallet and Google Wallet passes, NFC Owner Cards
- Uploading 360° photo sets and interior panoramas to Cloudinary (the viewers are built and waiting for photos)
- Paystack deposits, WhatsApp Business API, parts inventory, multi-branch
- Staff password reset by email (managers can add or disable staff today)

## Data protection

Consent is recorded when staff register a customer; every email has an unsubscribe link; the public QR page shows
no personal data; access codes expire after 10 minutes and are rate-limited; staff see only what their role allows
(sales see their own customers). Aligns with the Nigeria Data Protection Act 2023 basics.
