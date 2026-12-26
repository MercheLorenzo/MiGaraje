import asyncio
import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.notifications import router
from app.clients.planning_client import tasks, users, vehicles
from app.core.config import settings
from app.core.telemetry import configure_telemetry
from app.core.db_health import ensure_ready
from app.core.internal_auth import require_internal_key
from app.db.session import SessionLocal
from app.services.notification_service import scan


def active_worker() -> bool:
    """En local no hay colores. En CD solo la versión activa envía recordatorios."""
    color = os.getenv("DEPLOY_COLOR")
    if not color:
        return True
    try:
        return Path("/run/migaraje/active").read_text().strip() == color
    except OSError:
        return False


async def periodic_scan():
    while True:
        await asyncio.sleep(max(60, settings.notification_interval_seconds))
        if not active_worker():
            continue
        try:
            accounts = await asyncio.to_thread(users)
            all_tasks = await asyncio.to_thread(tasks)
            all_vehicles = await asyncio.to_thread(vehicles)
            for account in accounts:
                with SessionLocal() as db:
                    await asyncio.to_thread(
                        scan,
                        db,
                        account["user_id"],
                        account["vehicle_ids"],
                        account["email"],
                        all_tasks=all_tasks,
                        all_vehicles=all_vehicles,
                    )
        except Exception:
            # Errores temporales en servicios externos no deben tumbar el proceso.
            import logging

            logging.getLogger("app.worker").exception("Fallo en el escaneo periódico")


@asynccontextmanager
async def lifespan(app):
    worker = asyncio.create_task(periodic_scan())
    yield
    worker.cancel()
    try:
        await worker
    except asyncio.CancelledError:
        pass


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.middleware("http")(require_internal_key)
app.include_router(router)


SERVICE = "notifications-service"
configure_telemetry(app, SERVICE)


@app.get("/health/live", tags=["Health"], summary="Comprobar el proceso")
async def live():
    return {"status": "ok", "service": SERVICE}


@app.get("/health/ready", tags=["Health"], summary="Comprobar dependencias")
async def ready():
    await ensure_ready(SERVICE)
    return {"status": "ok", "database": "ok"}


@app.get("/health", tags=["Health"], summary="Comprobar disponibilidad")
async def health():
    await ensure_ready(SERVICE)
    return {"status": "ok"}
