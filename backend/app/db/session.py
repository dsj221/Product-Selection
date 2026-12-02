from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import Settings


def create_mysql_engine(settings: Settings) -> AsyncEngine:
    # The importer and Alembic run as short-lived commands.
    return create_async_engine(
        settings.mysql_url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"init_command": "SET time_zone = '+00:00'"},
    )
