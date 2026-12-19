# AutoSuite: BYD Abuja dealer platform: project notes

Built by UASE Tech Studio (USTY). Working demo brand: **Volt Motors Abuja**. Change the name, phone and address in `backend/.env` for the real branch.

## 1. How we got here
- The Abuja branch MD's son and a friend built a one-page concept site (amir100-cpu.github.io/BYD-NG). USTY reviewed it (review, briefing, call guide and plan documents).
- They wanted ideas rather than a builder, so USTY is building **his own platform** for the company. He will pitch it to the MD through his sister, who works at the branch, with a working demo plus an AI video.
- No contract or price yet. Their site was used only as a source of information (About BYD, technology, charging, training, fleet). None of their code was copied.

## 2. What the website is for
**Main purpose: get people excited about switching to electric.** Every section answers a reason people hesitate:

| Worry | Where the site answers it |
|---|---|
| "Is it right for me?" | Should I switch? quiz (4 taps → EV or plug-in hybrid, a model and a saving) |
| "It's too expensive" | Savings calculator in Naira, payment-plan estimator, trade-in |
| "Where do I charge? NEPA?" | Charging section, FAQ, 40-minute branch fast charger, solar and inverter bundles, plug-in hybrid back-up |
| "Who will fix it?" | Trained EV technicians, packages, Owner QR, Help on the road |
| "Is BYD real?" | About BYD, technology |
| "Show me the car" | Virtual showroom: real photos, videos, 360° view, interior 360°, live video walkaround |

Also in place: no fake testimonials (add real ones with the customer's permission), and no login links anywhere on the public site.

## 3. The website (public, no registration needed)
- **Home:** animated hero with a car driving round a circular road. It sometimes "races" (boost with a light trail and an "Instant torque" tag). There is an EV motor sound that users switch on or off (off by default, and it pauses when off-screen or for reduced-motion users). Then come these sections: saving stats, quiz, swipeable car slider, myths vs facts, savings calculator, ownership, Switch in 4 steps, payment estimator, technology, charging, About BYD and a final "Ready to switch?" call to action.
- **Quick start:** a rainbow "disco" frame that spins, pulses and bobs up and down. It is in the header on every page and in the hero, and opens the focused step-by-step screen (8 tasks).
- **Home button** on every inner page (bottom left). The Quick start screen has a Home button too.
- **Swipe:** car slider (arrows plus swipe), photo gallery (swipe, dots, thumbnails) and booking steps (slide in, swipe right to go back).
- Other pages: Showroom, car page (gallery plus enquiry tabs), Book a service (4 steps, account optional), Packages, Charging, About, Contact (test drive, price, video walkaround, fleet, partnership), Trade-in, Help on the road (shares location), private booking tracker for guests.

## 4. Real photos and videos
- In the staff app, open **Showroom stock** and press **Photos and videos** on any car. Staff can:
  - upload photos (the first one is the cover),
  - upload a 360° set (24–36 photos taken walking round the car),
  - upload an interior 360° photo,
  - upload video files (mp4/webm),
  - paste YouTube or Vimeo links.
- Files go to Cloudinary when `CLOUDINARY_URL` is set; otherwise they are stored on the server under `/media`. Render's disk is wiped on redeploy, so set Cloudinary for production.
- **Use the branch's own photos and videos, or BYD's official dealer media.** Do not use pictures from Google: they belong to other people. Shooting the real cars at the branch on a phone also makes the best showroom.

## 5. Staff operations app (web, iOS, Android)
- Roles: MD, manager, sales, service advisor, technician, front desk. Each sees its own home screen and menu.
- Every staff member has an account and registers their own customers. Guests from the website can be registered or linked in one tap.
- **Owner ID and QR:** AB-XXXXX, can be changed once to something memorable (e.g. TOBI-SEAL). Printed on a windscreen sticker or Owner Card. Scanning it lets the owner sign in with a code, book a service and get a voucher, invoice or estimate with the address. **The service desk phone rings** (in-app ring, then a phone call after 2 minutes, then escalation to the managers and MD). A stranger who scans it sees no personal data and can only send "contact the owner".
- Packages (CarePlus Basic/Plus/Premium/Fleet), inspired by the Ozlim Autos flyer: services, washes and charging sessions are counted down automatically.
- Broadcast centre: email through Resend, plus in-app and push. Sales staff can only send to their own customers; managers can send to everyone or to segments (package expiring, no package, by model). An unsubscribe link is in every email.
- Buyers (leads) pipeline, service board, technician job cards, dashboard for the MD.

## 6. Stack
- Backend: FastAPI, MongoDB (Motor), Socket.IO, JWT, Resend, Twilio, Firebase push, Cloudinary. Hosted on Render.
- Frontend: Next.js 14 plus Capacitor 7 for iOS and Android (same as CARSTRIMS). Hosted on Vercel.
- Demo data: 10 staff (password `Demo@2026`), 10 cars, 30 customers, packages, a live service board, 24 leads and 3 broadcasts. Reset with `python -m app.seed --reset`.

## 7. Still to do before going live
1. Real branch name, address, phones, logo and BYD dealer approval for brand use.
2. Real photos and videos of the cars, and real prices.
3. Keys: Resend (verified domain), Twilio (Nigerian number), Firebase, Cloudinary, MongoDB Atlas.
4. Confirm package contents and prices with the service manager.
5. App Store and Play Store listings (same process as CARSTRIMS).
6. A privacy notice that follows Nigeria's data protection law (NDPA). Consent is already recorded at registration.
