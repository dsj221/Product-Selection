from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.db.models import Dataset, Product, Review


async def find_dataset(session: AsyncSession, version: str | None) -> Dataset | None:
    query = select(Dataset).where(Dataset.status == "ready")
    if version is not None:
        return await session.scalar(query.where(Dataset.version == version))

    kind = Dataset.manifest["source_kind"].as_string()
    priority = case((kind == "real", 0), (kind == "synthetic", 1), else_=2)
    return await session.scalar(query.order_by(priority, Dataset.id.desc()).limit(1))


async def product_page(
    session: AsyncSession, dataset_id: int, page: int, page_size: int
) -> tuple[Sequence[Product], int]:
    query = select(Product).where(Product.dataset_id == dataset_id)
    products = await session.scalars(
        query.options(defer(Product.description))
        .order_by(Product.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    total = await session.scalar(
        select(func.count(Product.id)).where(Product.dataset_id == dataset_id)
    )
    return products.all(), total or 0


async def find_product(
    session: AsyncSession, product_id: int, version: str | None
) -> tuple[Product, Dataset] | None:
    query = (
        select(Product, Dataset)
        .join(Dataset, Product.dataset_id == Dataset.id)
        .where(Product.id == product_id, Dataset.status == "ready")
    )
    if version is not None:
        query = query.where(Dataset.version == version)
    return (await session.execute(query)).tuples().one_or_none()


async def catalog_metrics(
    session: AsyncSession, dataset_id: int
) -> tuple[Sequence[tuple[str | None, int, datetime | None]], int]:
    product_count = func.count(Product.id)
    buckets = await session.execute(
        select(Product.category, product_count, func.max(Product.observed_at))
        .where(Product.dataset_id == dataset_id)
        .group_by(Product.category)
        .order_by(product_count.desc(), Product.category)
    )
    reviews = await session.scalar(
        select(func.count(Review.id))
        .join(Product, Review.product_id == Product.id)
        .where(Product.dataset_id == dataset_id)
    )
    return buckets.tuples().all(), reviews or 0


async def stored_review_count(session: AsyncSession, product_id: int) -> int:
    count = await session.scalar(
        select(func.count(Review.id)).where(Review.product_id == product_id)
    )
    return count or 0
