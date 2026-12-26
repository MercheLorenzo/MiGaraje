"""Registros JSON por lista permitida. Código autónomo por contexto Docker."""

import json
import logging
import re
import sys
import time
from contextvars import ContextVar
from datetime import UTC, datetime
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

REQUEST_ID = ContextVar("request_id", default=None)
REQUEST_LOG = logging.getLogger("migaraje.http")
UUID4 = re.compile(
    r"[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-4[a-fA-F0-9]{3}-[89aAbB]"
    r"[a-fA-F0-9]{3}-[a-fA-F0-9]{12}"
)
METHODS = {"GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"}


def trace_headers():
    value = REQUEST_ID.get()
    return {"X-Request-ID": value} if value else {}


class JsonFormatter(logging.Formatter):
    def __init__(self, service):
        super().__init__()
        self.service = service

    def format(self, record):
        # Ni getMessage(), ni traceback, ni URL en bruto. Un error de SQL,
        # validación o transporte puede contener datos privados.
        data = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "service": self.service,
            "event": "runtime.error" if record.levelno >= 40 else "runtime.log",
            "request_id": REQUEST_ID.get(),
        }
        if record.name == REQUEST_LOG.name and hasattr(record, "http"):
            data["event"] = "http.request"
            for field in ("method", "route", "status", "duration_ms"):
                data[field] = record.http[field]
        elif record.name == "app.worker":
            data["event"] = "notifications.scan_failed"
        elif record.name.startswith("uvicorn"):
            data["event"] = "server.error" if record.levelno >= 40 else "server.log"
        return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


class RequestLog:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        values = Headers(scope=scope).getlist("x-request-id")
        value = values[0] if len(values) == 1 else ""
        rid = value if UUID4.fullmatch(value) else str(uuid4())
        token = REQUEST_ID.set(rid)
        scope.setdefault("state", {})["request_id"] = rid
        start = time.perf_counter()
        status = 500

        async def respond(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = rid
            await send(message)

        try:
            await self.app(scope, receive, respond)
        finally:
            try:
                method = scope["method"]
                http = {
                    "method": method if method in METHODS else "OTHER",
                    "route": getattr(scope.get("route"), "path", "<unmatched>"),
                    "status": status,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 3),
                }
                level = logging.ERROR if status >= 500 else logging.INFO
                REQUEST_LOG.log(level, "http.request", extra={"http": http})
            finally:
                REQUEST_ID.reset(token)


async def server_error(request, exc):
    return JSONResponse(
        {"detail": "Error interno"},
        status_code=500,
        headers={"X-Request-ID": request.state.request_id},
    )


def configure_telemetry(app, service):
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    for name in ("migaraje", "app", "fastapi", "uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = [handler]
        logger.propagate = False
        logger.setLevel(logging.INFO)
    # httpx registra direcciones completas en INFO. Solo se conserva el evento
    # de la aplicación, incluso si hay un identificador o filtros en la URL.
    for name in ("httpx", "httpcore", "sqlalchemy", "asyncio", "py.warnings"):
        logger = logging.getLogger(name)
        logger.handlers = [handler]
        logger.propagate = False
        logger.setLevel(logging.WARNING)
    logging.captureWarnings(True)
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.propagate = False
    access.disabled = True
    app.add_middleware(RequestLog)
    app.add_exception_handler(Exception, server_error)
