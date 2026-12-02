from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from pydantic import HttpUrl
from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.db.models import Dataset, Product, Review
from app.schemas.catalog_import import CatalogBundle, SourceKind


class DatasetConflict(ValueError):
    """A dataset version is already bound to a different or unimportable snapshot."""


@dataclass(frozen=True)
class ImportResult:
    dataset_version: str
    dataset_id: int
    source_kind: SourceKind
    status: Literal["created", "unchanged"]
    products: int
    reviews: int


def utc_naive(value: datetime | None) -> datetime | None:
    return value.astimezone(UTC).replace(tzinfo=None) if value is not None else None


def url_text(value: HttpUrl | None) -> str | None:
    return str(value) if value is not None else None


async def reserve_dataset(session: AsyncSession, bundle: CatalogBundle, checksum: str) -> Dataset:
    metadata = bundle.dataset
    statement = insert(Dataset).values(
        version=metadata.version,
        name=metadata.name,
        source_url=url_text(metadata.source_url),
        license_note=metadata.license_note,
        checksum=checksum,
        fetched_at=utc_naive(metadata.fetched_at),
        manifest={
            "format_version": bundle.format_version,
            "source_kind": metadata.source_kind,
            "products": len(bundle.products),
            "reviews": len(bundle.reviews),
        },
        status="importing",
    )
    # MySQL takes an exclusive lock on a duplicate key here. Concurrent
    # imports of this version wait for the first transaction to finish.
    await session.execute(statement.on_duplicate_key_update(version=Dataset.version))
    return (
        await session.scalars(
            select(Dataset).where(Dataset.version == metadata.version).with_for_update()
        )
    ).one()


async def insert_catalog(session: AsyncSession, bundle: CatalogBundle, dataset_id: int) -> None:
    products = {
        product.key: Product(
            dataset_id=dataset_id,
            **product.model_dump(exclude={"image_url", "source_url", "observed_at"}),
            image_url=url_text(product.image_url),
            source_url=url_text(product.source_url),
            observed_at=utc_naive(product.observed_at),
        )
        for product in bundle.products
    }
    session.add_all(products.values())
    await session.flush()
    session.add_all(
        Review(
            product_id=products[review.product.key].id,
            source_review_id=review.resolved_source_id,
            content_hash=review.content_hash,
            **review.model_dump(exclude={"product", "source_review_id", "reviewed_at"}),
            reviewed_at=utc_naive(review.reviewed_at),
        )
        for review in bundle.reviews
    )


async def import_catalog(engine: AsyncEngine, bundle: CatalogBundle, checksum: str) -> ImportResult:
    async with async_sessionmaker(engine).begin() as session:
        dataset = await reserve_dataset(session, bundle, checksum)
        if dataset.checksum != checksum:
            raise DatasetConflict("Dataset version already exists with different content")

        status: Literal["created", "unchanged"] = "unchanged"
        if dataset.status == "importing":
            await insert_catalog(session, bundle, dataset.id)
            dataset.status = "ready"
            status = "created"
        elif dataset.status != "ready":
            raise DatasetConflict("Dataset version is not available for import")

        return ImportResult(
            dataset_version=dataset.version,
            dataset_id=dataset.id,
            source_kind=bundle.dataset.source_kind,
            status=status,
            products=len(bundle.products),
            reviews=len(bundle.reviews),
        )
