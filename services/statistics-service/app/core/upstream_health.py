"""Las dos fuentes de datos de /statistics/summary. Sin llamadas al Gateway."""

import asyncio

import httpx
from fastapi import HTTPException

from app.core.config import settings
from app.core.telemetry import trace_headers

BUDGET = 2.0


async def _check(client, base):
    response = await client.get(base.rstrip("/") + "/health/ready", headers=trace_headers())
    return response.status_code == 200 and response.json().get("status") == "ok"


async def ensure_ready():
    try:
        async with asyncio.timeout(BUDGET):
            async with httpx.AsyncClient(timeout=BUDGET, trust_env=False) as client:
                results = await asyncio.gather(
                    _check(client, settings.vehicles_service_url),
                    _check(client, settings.maintenance_service_url),
                    return_exceptions=True,
                )
                if all(value is True for value in results):
                    return
    except (TimeoutError, httpx.HTTPError):
        pass
    raise HTTPException(
        status_code=503,
        detail={
            "status": "error",
            "service": "statistics-service",
            "dependencies": "unavailable",
        },
    )
