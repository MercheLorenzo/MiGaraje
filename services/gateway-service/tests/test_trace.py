"""Verifica el salto al cliente HTTP con una identidad de pruebas."""

from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.clients import services_client
from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.services.auth import current_user


def test_gateway_forwards_authenticated_request_id(monkeypatch, capfd):
    fake_db = MagicMock()
    fake_db.scalars.return_value.all.return_value = []
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: fake_db)
    monkeypatch.setitem(app.dependency_overrides, current_user, lambda: SimpleNamespace(id=1))
    marker = "PRIVATE_INTERNAL_KEY"
    monkeypatch.setattr(settings, "internal_api_key", marker)
    rid = str(uuid4())
    sent = []

    def forward(self, method, url, **kwargs):
        assert method == "GET" and url.endswith("/vehicles")
        sent.append(kwargs["headers"])
        return httpx.Response(200, json=[])

    # TestClient también usa httpx. Limita la sustitución al cliente interno.
    class InternalClient(httpx.Client):
        request = forward

    monkeypatch.setattr(
        services_client,
        "httpx",
        SimpleNamespace(Client=InternalClient, RequestError=httpx.RequestError),
    )
    with TestClient(app) as client:
        response = client.get("/api/vehicles", headers={"X-Request-ID": rid})
    assert response.status_code == 200 and response.headers["X-Request-ID"] == rid
    assert sent == [{"X-Internal-Key": marker, "X-Request-ID": rid}]
    assert marker not in capfd.readouterr().out
