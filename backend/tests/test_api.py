import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.repositories import catalog
from app.main import create_app
from app.services.health import ReadinessService


def test_liveness_does_not_probe_dependencies(monkeypatch: pytest.MonkeyPatch) -> None:
    async def unexpected_check(_self: ReadinessService) -> None:
        pytest.fail("Liveness must not probe dependencies")

    monkeypatch.setattr(ReadinessService, "check", unexpected_check)
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("milvus_status,expected_status", [("up", 200), ("down", 503)])
def test_readiness_contract(
    monkeypatch: pytest.MonkeyPatch, milvus_status: str, expected_status: int
) -> None:
    checks = {"mysql": "up", "redis": "up", "milvus": milvus_status}

    async def read_checks(_self: ReadinessService) -> dict[str, str]:
        return checks

    monkeypatch.setattr(ReadinessService, "check", read_checks)
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.get("/health/ready")

    assert response.status_code == expected_status
    body = response.json()
    if expected_status == 200:
        assert body == {"status": "ready", "checks": checks}
    else:
        assert body["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
        assert body["error"]["request_id"] == response.headers["X-Request-ID"]
        assert body["error"]["details"] == {"checks": checks}


def test_api_dashboard_uses_null_for_no_available_dataset(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_dataset(_session: AsyncSession, _version: str | None) -> None:
        return None

    monkeypatch.setattr(catalog, "find_dataset", no_dataset)
    with TestClient(create_app(Settings(_env_file=None, data_mode="api"))) as client:
        response = client.get("/api/v1/dashboard/summary")
        products = client.get("/api/v1/products")

    assert response.status_code == 200
    assert response.json() == {
        "mode": "api",
        "dataset_version": None,
        "source": None,
        "dataset": None,
        "latest_observed_at": None,
        "counts": {"products": None, "reviews": None, "categories": None, "research_tasks": None},
        "category_coverage": [],
    }
    assert products.json()["items"] == []
    assert products.json()["dataset"] is None


def test_mysql_failure_returns_503_without_falling_back(monkeypatch: pytest.MonkeyPatch) -> None:
    async def unavailable(_session: AsyncSession, _version: str | None) -> None:
        raise OperationalError("private query", {}, RuntimeError("private config"))

    monkeypatch.setattr(catalog, "find_dataset", unavailable)
    with TestClient(create_app(Settings(_env_file=None, data_mode="api"))) as client:
        for path in ["/api/v1/dashboard/summary", "/api/v1/products"]:
            response = client.get(path)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "CATALOG_UNAVAILABLE"
            assert "private" not in response.text


def test_product_pagination_errors_use_public_envelope() -> None:
    with TestClient(create_app(Settings(_env_file=None, data_mode="api"))) as client:
        response = client.get("/api/v1/products", params={"page_size": 101})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_fixture_dashboard_returns_labeled_sample_with_consistent_counts() -> None:
    with TestClient(create_app(Settings(_env_file=None, data_mode="fixture"))) as client:
        response = client.get("/api/v1/dashboard/summary")

    assert response.status_code == 200
    summary = response.json()
    assert summary["mode"] == "fixture"
    assert summary["dataset_version"] == "fixture-pet-supplies-v1"
    assert summary["source"] == "项目自建构造样例"
    assert summary["counts"] == {
        "products": 8,
        "reviews": 12,
        "categories": 4,
        "research_tasks": None,
    }
    assert (
        sum(item["count"] for item in summary["category_coverage"]) == summary["counts"]["products"]
    )


def test_unknown_http_route_uses_error_envelope() -> None:
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.get("/api/v1/unknown")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "maze bowl"},
        {"query": " \t", "dataset_version": "fixture-v1"},
        {"query": "maze bowl", "dataset_version": "宠" * 43},
        {"query": "maze bowl", "dataset_version": "fixture-v1", "page_size": 101},
        {"query": "maze bowl", "dataset_version": "fixture-v1", "page": "2"},
        {"query": "maze bowl", "dataset_version": "fixture-v1", "filters": {"unknown": "value"}},
        {"query": "maze bowl", "dataset_version": "fixture-v1", "filters": {"max_price_minor": 10}},
    ],
)
def test_search_rejects_invalid_requests(payload: dict) -> None:
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.post("/api/v1/products/search", json=payload)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert error["details"]["fields"][0]["location"][0] == "body"


def test_search_reports_unavailable_in_offline_dashboard_mode() -> None:
    with TestClient(create_app(Settings(_env_file=None, data_mode="fixture"))) as client:
        response = client.post(
            "/api/v1/products/search",
            json={"query": "maze bowl", "dataset_version": "fixture-v1"},
        )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SEARCH_REQUIRES_API_MODE"
