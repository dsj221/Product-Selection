import json
from collections import Counter
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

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
    counts: DashboardCounts
    category_coverage: list[CategoryCount]


@cache
def get_dashboard_summary(mode: Literal["api", "fixture"]) -> DashboardSummary:
    if mode == "api":
        return DashboardSummary(mode=mode, counts=DashboardCounts(), category_coverage=[])

    fixture = json.loads(FIXTURE_FILE.read_text(encoding="utf-8"))
    products = fixture["products"]
    category_counts = Counter(product["category"] for product in products)
    return DashboardSummary(
        mode=mode,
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
