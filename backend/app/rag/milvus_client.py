from pymilvus import MilvusClient

from app.config import Settings


def check_milvus(settings: Settings) -> None:
    timeout = settings.health_timeout_seconds
    client = MilvusClient(
        uri=f"http://{settings.milvus_host}:{settings.milvus_port}",
        token=settings.milvus_token.get_secret_value(),
        db_name=settings.milvus_db,
        timeout=timeout,
    )
    try:
        client.list_collections(timeout=timeout)
    finally:
        client.close()
