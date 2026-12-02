from collections.abc import Iterator
from contextlib import contextmanager

from pymilvus import MilvusClient

from app.config import Settings


@contextmanager
def milvus_connection(settings: Settings, *, timeout: float) -> Iterator[MilvusClient]:
    client = MilvusClient(
        uri=f"http://{settings.milvus_host}:{settings.milvus_port}",
        token=settings.milvus_token.get_secret_value(),
        db_name=settings.milvus_db,
        timeout=timeout,
    )
    try:
        yield client
    finally:
        client.close()


def check_milvus(settings: Settings) -> None:
    timeout = settings.health_timeout_seconds
    with milvus_connection(settings, timeout=timeout) as client:
        client.list_collections(timeout=timeout)
