import json
from collections import Counter
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import catalog
from app.schemas.catalog import DatasetProvenance, UtcDateTime
from app.services.catalog import CatalogNotFound

FIXTURE_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "dashboard.json"


class DashboardCounts(BaseModel):
    products: int | None = None
    reviews: int | None = None
    categories: int | None = None
    research_tasks: int | None = None


class CategoryCount(BaseModel):
    category: str
    count: int


class DashboardSummary(BaseModel):
    mode: Literal["api", "fixture"]
    dataset_version: str | None = None
    source: str | None = None
    dataset: DatasetProvenance | None = None
    latest_observed_at: UtcDateTime | None = None
    counts: DashboardCounts
    category_coverage: list[CategoryCount]


@cache
def get_fixture_summary() -> DashboardSummary:
    fixture = json.loads(FIXTURE_FILE.read_text(encoding="utf-8"))
    products = fixture["products"]
    category_counts = Counter(product["category"] for product in products)
    return DashboardSummary(
        mode="fixture",
        dataset_version=fixture["dataset_version"],
        source=fixture["source"],
        counts=DashboardCounts(
            products=len(products), reviews=len(fixture["reviews"]), categories=len(category_counts)
        ),
        category_coverage=[
            CategoryCount(category=category, count=count)
            for category, count in category_counts.most_common()
        ],
    )


async def get_dashboard_summary(session: AsyncSession, version: str | None) -> DashboardSummary:
    dataset = await catalog.find_dataset(session, version)
    if dataset is None:
        if version is not None:
            raise CatalogNotFound
        return DashboardSummary(mode="api", counts=DashboardCounts(), category_coverage=[])

    buckets, reviews = await catalog.catalog_metrics(session, dataset.id)
    coverage = [
        CategoryCount(category=category, count=count)
        for category, count, _ in buckets
        if category is not None
    ]
    return DashboardSummary(
        mode="api",
        dataset_version=dataset.version,
        source=dataset.name,
        dataset=DatasetProvenance.from_record(dataset),
        latest_observed_at=max(
            (observed for _, _, observed in buckets if observed is not None), default=None
        ),
        counts=DashboardCounts(
            products=sum(count for _, count, _ in buckets),
            reviews=reviews,
            categories=len(coverage),
        ),
        category_coverage=coverage,
    )
