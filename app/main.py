import asyncio
import logging
from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.alerts import escalation_loop
from app.config import settings
from app.db import create_indexes
from app.realtime import sio
from app.routers import (auth, bookings, broadcasts, customers, dashboard, leads, notifications, owner, packages,
                         public, staff, vehicles)
from app.seed import seed_if_empty

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await create_indexes()
    if settings.SEED_DEMO and await seed_if_empty():
        logging.info("Demo data loaded. Staff password: Demo@2026")
    task = asyncio.create_task(escalation_loop())
    yield
    task.cancel()


app = FastAPI(title="AutoSuite API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list or ["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth, staff, customers, vehicles, leads, packages, bookings, broadcasts, notifications, dashboard, public, owner):
    app.include_router(r.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"ok": True, "company": settings.COMPANY_NAME}


# Socket.IO and the API share one server
asgi_app = socketio.ASGIApp(sio, other_asgi_app=app, socketio_path="socket.io")
