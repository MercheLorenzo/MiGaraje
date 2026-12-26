from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.maintenance_rules import router as rules_router
from app.api.routes.maintenance_tasks import router as tasks_router
from app.core.config import settings
from app.core.db_health import ensure_ready
from app.core.internal_auth import require_internal_key
from app.core.telemetry import configure_telemetry
from app.db.session import engine as engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://localhost:8081",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.middleware("http")(require_internal_key)

app.include_router(rules_router)
app.include_router(tasks_router)


SERVICE = "maintenance-planning-service"
configure_telemetry(app, SERVICE)


@app.get("/health/live", tags=["Health"], summary="Comprobar el proceso")
async def live():
    return {"status": "ok", "service": SERVICE}


@app.get("/health/ready", tags=["Health"], summary="Comprobar dependencias")
async def ready():
    await ensure_ready(SERVICE)
    return {"status": "ok", "service": SERVICE, "database": "ok"}


@app.get("/health", tags=["Health"], summary="Comprobar disponibilidad")
async def health():
    await ensure_ready(SERVICE)
    return {"status": "ok"}
