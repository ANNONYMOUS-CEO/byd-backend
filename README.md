# AutoSuite API (backend)

FastAPI + MongoDB API for the AutoSuite dealer platform: public website requests, Owner ID and QR,
service bookings with ringing alerts and escalation, after-sales packages, broadcasts (Resend), staff roles.

Frontend: `UASE-TECH-STUDIO/autosuite-frontend`. Full guide: [PLATFORM-GUIDE.md](PLATFORM-GUIDE.md).

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # set USE_MOCK_DB=true for a quick local try
uvicorn app.main:asgi_app --reload --port 8000
python tests_api_smoke.py   # end-to-end API check against the running server
```

Deploy on Render with `render.yaml`. Demo staff password: `Demo@2026`.

## Car photos and videos
`POST /api/vehicles/{id}/media` (multipart: `kind` = image | spin | panorama | video, `files`), `POST /api/vehicles/{id}/video-link` (YouTube/Vimeo), `POST /api/vehicles/{id}/media/remove`.
Set `CLOUDINARY_URL` in production; without it files are saved under `media/` and served at `{PUBLIC_API_URL}/media/...`. Photos and videos: staff app → Showroom stock → **Photos and videos**.
See PROJECT-NOTES.md for the whole project story and decisions.
