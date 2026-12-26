"""Prueba la salida de los manejadores reales de cada microservicio."""

import io
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from app.core.telemetry import REQUEST_ID, configure_telemetry, trace_headers
from app.main import SERVICE, app
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def output(monkeypatch):
    stream = io.StringIO()
    handler = logging.getLogger("migaraje").handlers[0]
    monkeypatch.setattr(handler, "stream", stream)
    return stream


def events(output):
    return [json.loads(line) for line in output.getvalue().splitlines()]


def test_real_app_access_once_and_no_secrets(output):
    rid = str(uuid4())
    private = "PRIVATE_matricula_7734"
    headers = {
        "X-Request-ID": rid,
        "Authorization": "Bearer " + private,
        "Cookie": "session=" + private,
        "X-Internal-Key": private,
    }
    with TestClient(app) as client:
        response = client.get("/health/live?password=" + private, headers=headers)
        assert response.status_code == 200
        assert response.headers["X-Request-ID"] == rid
        headers["X-Request-ID"] = private
        result = client.post("/" + private, json={"body": private}, headers=headers)
        assert result.status_code in {401, 404, 405}
        assert UUID(result.headers["X-Request-ID"]).version == 4
    assert private not in output.getvalue()
    records = [e for e in events(output) if e["event"] == "http.request"]
    assert len(records) == 2
    first, second = records
    assert first["request_id"] == rid
    assert second["request_id"] == result.headers["X-Request-ID"] != rid
    assert first["status"] == 200 and first["route"] == "/health/live"
    assert first["method"] == "GET" and first["level"] == "INFO"
    assert first["service"] == SERVICE
    assert datetime.fromisoformat(first["timestamp"]).utcoffset() == timedelta(0)
    assert isinstance(first["duration_ms"], (int, float))
    assert first["duration_ms"] >= 0
    assert second["route"] == "<unmatched>"
    assert logging.getLogger("uvicorn.access").disabled
    assert REQUEST_ID.get() is None


def test_template_correlation_and_failure(monkeypatch):
    example = FastAPI()
    configure_telemetry(example, SERVICE)
    stream = io.StringIO()
    monkeypatch.setattr(logging.getLogger("migaraje").handlers[0], "stream", stream)
    marker = "PRIVATE_password"

    @example.get("/example/{plate}")
    def raises(plate: str):
        assert trace_headers()["X-Request-ID"] == rid
        try:
            raise RuntimeError(f"postgresql://test:{marker}@db/db")
        except RuntimeError:
            logging.getLogger("uvicorn.error").exception(marker)
            raise

    rid = str(uuid4())
    with TestClient(example, raise_server_exceptions=False) as client:
        response = client.get("/example/" + marker, headers={"X-Request-ID": rid})
    assert response.status_code == 500 and marker not in response.text
    assert response.headers["X-Request-ID"] == rid
    assert marker not in stream.getvalue()
    error, access = events(stream)
    assert error["event"] == "server.error"
    assert error["request_id"] == access["request_id"] == rid
    assert access["status"] == 500 and access["route"] == "/example/{plate}"
    assert access["level"] == "ERROR"


def test_telemetry_in_isolated_build_contexts():
    root = Path(__file__).resolve().parents[2] / "services"
    files = list(root.glob("*-service/app/core/telemetry.py"))
    assert len(files) == 6
    assert len({file.read_text(encoding="utf-8") for file in files}) == 1
