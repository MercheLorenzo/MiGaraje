from fastapi import FastAPI

from app.api.routes.statistics import router
from app.core.config import settings
from app.core.telemetry import configure_telemetry
from app.core.upstream_health import ensure_ready
from app.core.internal_auth import require_internal_key

app = FastAPI(title=settings.app_name, version="1.0.0")
app.middleware("http")(require_internal_key)
app.include_router(router)


SERVICE = "statistics-service"
configure_telemetry(app, SERVICE)


@app.get("/health/live", tags=["Health"], summary="Comprobar el proceso")
async def live():
    return {"status": "ok", "service": SERVICE}


@app.get("/health/ready", tags=["Health"], summary="Comprobar dependencias")
async def ready():
    await ensure_ready()
    return {"status": "ok", "mode": "stateless", "dependencies": "ok"}


@app.get("/health", tags=["Health"], summary="Comprobar disponibilidad")
async def health():
    await ensure_ready()
    return {"status": "ok"}
