from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import Settings


def create_mysql_engine(settings: Settings, *, pooled: bool = False) -> AsyncEngine:
    return create_async_engine(
        settings.mysql_url,
        poolclass=None if pooled else NullPool,
        pool_pre_ping=pooled,
        hide_parameters=True,
        connect_args={
            "connect_timeout": settings.health_timeout_seconds,
            "init_command": "SET time_zone = '+00:00'",
        },
    )
