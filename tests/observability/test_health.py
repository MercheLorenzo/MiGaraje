"""Contrato común. Ejecutar por separado desde la raíz de cada servicio."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
from app.main import SERVICE, app
from fastapi.testclient import TestClient

if SERVICE == "statistics-service":
    from app.core import upstream_health as probes
else:
    from app.core import db_health as probes


@pytest.mark.parametrize("route", ["/health", "/health/ready"])
def test_dependency_timeout_and_recovery(route, monkeypatch):
    state = {"mode": "up"}
    marker = "private-db-data"

    async def dependency(*args, **kwargs):
        if state["mode"] == "slow":
            await asyncio.sleep(0.5)
        if state["mode"] == "broken":
            raise OSError(marker)
        return httpx.Response(200, json={"status": "ok"})

    normal_budget = probes.BUDGET
    if SERVICE == "statistics-service":
        monkeypatch.setattr(httpx.AsyncClient, "get", dependency)
    else:
        monkeypatch.setattr(probes, "check_database", dependency)
    with TestClient(app) as client:
        for mode, code in [("up", 200), ("slow", 503), ("broken", 503), ("up", 200)]:
            state["mode"] = mode
            # El cliente HTTP puede tardar más de 100 ms en arrancar en CI.
            # Solo acortamos el límite al simular una dependencia lenta.
            monkeypatch.setattr(
                probes, "BUDGET", 0.1 if mode == "slow" else normal_budget
            )
            result = client.get(route)
            assert result.status_code == code
            assert marker not in result.text
            if code == 503:
                assert result.json()["detail"]["status"] == "error"
            else:
                assert result.json()["status"] == "ok"
            assert client.get("/health/live").status_code == 200


def test_required_dependencies(monkeypatch):
    if SERVICE == "statistics-service":
        from app.core.config import settings

        bases = (settings.vehicles_service_url, settings.maintenance_service_url)
        expected = {base.rstrip("/") + "/health/ready" for base in bases}
        for broken in expected:
            for failure in [
                httpx.Response(503),
                httpx.Response(200, text="invalid"),
                httpx.Response(200, json={"status": "error"}),
            ]:

                async def get(url, broken=broken, failure=failure, **kwargs):
                    if url == broken:
                        return failure
                    return httpx.Response(200, json={"status": "ok"})

                calls = AsyncMock(side_effect=get)
                monkeypatch.setattr(httpx.AsyncClient, "get", calls)
                with TestClient(app) as client:
                    assert client.get("/health").status_code == 503
                assert {call.args[0] for call in calls.await_args_list} == expected
        return

    from sqlalchemy import create_engine

    # Fuerza SQLite en memoria aunque haya un .env local de desarrollo.
    monkeypatch.setattr(probes, "engine", create_engine("sqlite://"))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health/ready").json()["database"] == "ok"


def test_identical_db_probes_in_isolated_build_contexts():
    root = Path(__file__).resolve().parents[2] / "services"
    copies = list(root.glob("*-service/app/core/db_health.py"))
    assert len(copies) == 5
    assert len({file.read_text(encoding="utf-8") for file in copies}) == 1
