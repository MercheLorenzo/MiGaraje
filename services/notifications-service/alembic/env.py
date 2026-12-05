from sqlalchemy import engine_from_config, pool

from alembic import context
from app.core.config import settings
from app.db.session import Base

# Registra los modelos en Base.metadata para las migraciones de Alembic.
from app.models.notification import Notification, Preference  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))


def migrate():
    if context.is_offline_mode():
        context.configure(
            url=settings.database_url, target_metadata=Base.metadata, literal_binds=True
        )
        with context.begin_transaction():
            context.run_migrations()
    else:
        engine = engine_from_config(
            config.get_section(config.config_ini_section),
            prefix="sqlalchemy.",
            poolclass=pool.NullPool,
        )
        with engine.connect() as c:
            context.configure(connection=c, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()


migrate()
