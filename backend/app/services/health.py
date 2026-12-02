import asyncio
import logging
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import Literal

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.rag.milvus_client import check_milvus

logger = logging.getLogger(__name__)
DependencyStatus = Literal["up", "down"]


class ReadinessService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        timeout = settings.health_timeout_seconds
        self.engine = create_async_engine(
            settings.mysql_url, connect_args={"connect_timeout": timeout}, pool_pre_ping=True
        )
        self.redis = Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            socket_connect_timeout=timeout,
            socket_timeout=timeout,
            retry=Retry(NoBackoff(), 0),
        )
        self._lock = asyncio.Lock()
        self._checks: dict[str, DependencyStatus] = {}
        self._expires_at = 0.0

    async def close(self) -> None:
        await asyncio.gather(self.engine.dispose(), self.redis.aclose())

    async def _mysql(self) -> None:
        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def _redis(self) -> None:
        if not await self.redis.ping():
            raise RuntimeError("Redis did not acknowledge PING")

    async def _milvus(self) -> None:
        await asyncio.to_thread(check_milvus, self.settings)

    async def _probe(self, name: str, check: Callable[[], Awaitable[None]]) -> DependencyStatus:
        try:
            if name == "milvus":
                # PyMilvus sets its connect and RPC deadlines inside the worker thread.
                await check()
            else:
                async with asyncio.timeout(self.settings.health_timeout_seconds):
                    await check()
        except Exception as exc:
            logger.warning("dependency_unavailable service=%s error=%s", name, type(exc).__name__)
            return "down"
        return "up"

    async def check(self) -> dict[str, DependencyStatus]:
        # Concurrent callers share one probe. Cache briefly to limit connection churn.
        async with self._lock:
            if monotonic() >= self._expires_at:
                probes = {"mysql": self._mysql, "redis": self._redis, "milvus": self._milvus}
                statuses = await asyncio.gather(
                    *(self._probe(name, probe) for name, probe in probes.items())
                )
                self._checks = dict(zip(probes, statuses, strict=True))
                self._expires_at = monotonic() + 2
            return self._checks.copy()
