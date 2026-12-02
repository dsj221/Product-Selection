import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.mark.integration
def test_all_compose_dependencies_are_reachable() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health/ready", timeout=30)

    assert response.status_code == 200, response.json()
    assert response.json()["checks"] == {"mysql": "up", "redis": "up", "milvus": "up"}
