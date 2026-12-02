import asyncio
import json
import subprocess
import sys
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import Dataset, Product, Review
from app.db.session import create_mysql_engine
from pipelines.import_catalog import FIXTURE_PATH

BACKEND = Path(__file__).resolve().parents[1]


def run_cli(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pipelines.import_catalog", "--input", str(path)],
        cwd=BACKEND,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )


async def read_snapshot(version: str) -> tuple[str, Dataset, list[Product], list[Review]]:
    engine = create_mysql_engine(Settings())
    try:
        async with AsyncSession(engine) as session:
            server_version = (await session.execute(select(func.version()))).scalar_one()
            dataset = (
                await session.scalars(select(Dataset).where(Dataset.version == version))
            ).one()
            products = (
                await session.scalars(
                    select(Product).where(Product.dataset_id == dataset.id).order_by(Product.id)
                )
            ).all()
            reviews = (
                await session.scalars(
                    select(Review)
                    .join(Product, Review.product_id == Product.id)
                    .where(Product.dataset_id == dataset.id)
                    .order_by(Review.id)
                )
            ).all()
            return server_version, dataset, list(products), list(reviews)
    finally:
        await engine.dispose()


async def check_foreign_key() -> None:
    engine = create_mysql_engine(Settings())
    try:
        async with AsyncSession(engine) as session:
            with pytest.raises(IntegrityError) as error:
                async with session.begin():
                    session.add(
                        Review(
                            product_id=0,
                            source_review_id="fixture-invalid-reference",
                            content_hash=sha256(b"synthetic review").hexdigest(),
                            content="synthetic review",
                        )
                    )
                    await session.flush()
            assert error.value.orig.args[0] == 1452
    finally:
        await engine.dispose()


@pytest.mark.integration
def test_mysql_migration_and_two_catalog_imports(tmp_path: Path) -> None:
    payload = json.loads(FIXTURE_PATH.read_bytes())
    # A unique version lets the test repeat without deleting existing data.
    version = f"{payload['dataset']['version']}-{uuid4().hex}"
    payload["dataset"]["version"] = version
    path = tmp_path / "synthetic-catalog.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    file_checksum = sha256(path.read_bytes()).hexdigest()

    first = run_cli(path)
    assert first.returncode == 0, first.stderr
    first_result = json.loads(first.stdout)
    mysql_version, first_dataset, first_products, first_reviews = asyncio.run(
        read_snapshot(version)
    )
    assert mysql_version.startswith("8.") and "MariaDB" not in mysql_version

    second = run_cli(path)
    assert second.returncode == 0, second.stderr
    second_result = json.loads(second.stdout)
    _, dataset, products, reviews = asyncio.run(read_snapshot(version))

    assert first_result == {
        "dataset_version": version,
        "dataset_id": first_dataset.id,
        "source_kind": "synthetic",
        "status": "created",
        "products": 3,
        "reviews": 4,
    }
    assert second_result == {**first_result, "status": "unchanged"}
    assert dataset.id == first_dataset.id
    assert dataset.status == "ready"
    assert dataset.checksum == file_checksum
    assert dataset.manifest == {
        "format_version": 1,
        "source_kind": "synthetic",
        "products": 3,
        "reviews": 4,
    }
    assert len(first_products) == len(products) == 3
    assert len(first_reviews) == len(reviews) == 4
    assert [(p.id, p.updated_at) for p in products] == [
        (p.id, p.updated_at) for p in first_products
    ]
    assert [review.id for review in reviews] == [review.id for review in first_reviews]

    by_market = {product.marketplace: product for product in products}
    assert by_market["US"].price == Decimal("39.95")
    assert by_market["US"].observed_at == datetime(2025, 5, 3, 4, 34, 56, 123456)
    assert by_market["CA"].currency == "CAD" and by_market["CA"].price is None
    unknown = by_market["unknown"]
    assert (unknown.price, unknown.currency, unknown.observed_at) == (None, None, None)
    for market in ["US", "CA"]:
        assert any(
            review.product_id == by_market[market].id and review.source_review_id == "REVIEW-001"
            for review in reviews
        )
    anonymous = next(review for review in reviews if review.source_review_id.startswith("sha256:"))
    original = payload["reviews"][1]["content"]
    digest = sha256(original.encode("utf-8")).hexdigest()
    assert anonymous.content == original
    assert anonymous.content_hash == digest
    assert anonymous.source_review_id == f"sha256:{digest}"

    payload["products"][0]["title"] = "Changed synthetic title"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    conflict = run_cli(path)
    assert conflict.returncode == 3, conflict.stderr
    assert "different content" in conflict.stderr
    _, final_dataset, final_products, final_reviews = asyncio.run(read_snapshot(version))
    assert final_dataset.checksum == file_checksum
    assert [p.title for p in final_products] == [p.title for p in products]
    assert [review.id for review in final_reviews] == [review.id for review in reviews]
    asyncio.run(check_foreign_key())
    print(
        f"MySQL {mysql_version} synthetic import: "
        f"datasets 1 -> 1, products {len(first_products)} -> {len(products)}, "
        f"reviews {len(first_reviews)} -> {len(reviews)}; created -> unchanged"
    )
