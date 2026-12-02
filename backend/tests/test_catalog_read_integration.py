import asyncio

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from pipelines.import_catalog import FIXTURE_PATH, load_bundle, run_import


@pytest.mark.integration
def test_dashboard_products_and_detail_read_the_same_mysql_snapshot() -> None:
    bundle, checksum = load_bundle(FIXTURE_PATH)
    asyncio.run(run_import(bundle, checksum))
    version = bundle.dataset.version
    params = {"dataset_version": version}

    with TestClient(create_app(Settings(data_mode="api"))) as client:
        summary = client.get("/api/v1/dashboard/summary", params=params)
        first = client.get("/api/v1/products", params={**params, "page_size": 2})
        second = client.get("/api/v1/products", params={**params, "page_size": 2, "page": 2})
        for response in [summary, first, second]:
            assert response.status_code == 200, response.json()
        totals = summary.json()
        first_page = first.json()
        second_page = second.json()
        assert totals["mode"] == "api"
        assert totals["dataset_version"] == first_page["dataset_version"] == version
        assert totals["dataset"] == first_page["dataset"] == second_page["dataset"]
        assert totals["dataset"]["source_kind"] == "synthetic"
        assert totals["dataset"]["checksum"] == checksum
        assert totals["dataset"]["fetched_at"] is None
        assert totals["latest_observed_at"] == "2025-05-03T04:34:56.123456Z"
        assert totals["counts"] == {
            "products": 3,
            "reviews": 4,
            "categories": 2,
            "research_tasks": None,
        }
        assert [row["count"] for row in totals["category_coverage"]] == [2, 1]
        assert first_page["total"] == second_page["total"] == 3
        assert len(first_page["items"]) == 2
        assert len(second_page["items"]) == 1

        known = first_page["items"][0]
        unknown = second_page["items"][0]
        assert known["price"] == "39.95" and known["currency"] == "USD"
        assert unknown["id"] not in {item["id"] for item in first_page["items"]}
        detail_url = f"/api/v1/products/{unknown['id']}"
        detail = client.get(detail_url, params=params)
        assert detail.status_code == 200, detail.json()
        assert detail.json()["dataset"] == totals["dataset"]
        assert detail.json()["product"]["price"] is None
        assert detail.json()["product"]["currency"] is None
        assert detail.json()["product"]["observed_at"] is None
        assert detail.json()["stored_reviews"] == 1
        assert (
            client.get(detail_url, params={"dataset_version": "missing-version"}).status_code == 404
        )
        assert (
            client.get("/api/v1/products", params={"dataset_version": "missing"}).status_code == 404
        )

    print(f"MySQL catalog reads: {version}, 3 products, 4 reviews, SHA-256 {checksum}")
