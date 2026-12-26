"""Sondas de base de datos. El presupuesto es menor que el de Compose (3 s)."""

import asyncio

import psycopg
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import engine

BUDGET = 1.5


def _local_check():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


async def check_database():
    if engine.dialect.name != "postgresql":
        # SQLite de las pruebas locales utiliza el mismo motor que la aplicación.
        await asyncio.to_thread(_local_check)
        return

    # Conexión de vida corta. No esperamos al pool síncrono ni modificamos
    # los límites de las consultas de negocio. El DSN nunca se registra.
    params = engine.url.translate_connect_args(username="user", database="dbname")
    params.update(engine.url.query)
    params.update(connect_timeout=2, options="-c statement_timeout=900")
    async with await psycopg.AsyncConnection.connect(**params) as connection:
        await connection.execute("SELECT 1")


async def ensure_ready(service: str):
    try:
        async with asyncio.timeout(BUDGET):
            await check_database()
    except (TimeoutError, OSError, SQLAlchemyError, psycopg.Error) as exc:
        raise HTTPException(
            status_code=503,
            detail={"status": "error", "service": service, "database": "unavailable"},
        ) from exc
