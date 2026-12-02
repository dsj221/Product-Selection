from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import catalog
from app.schemas.catalog import (
    DatasetProvenance,
    ProductDetailResponse,
    ProductDetails,
    ProductItem,
    ProductPage,
)


class CatalogNotFound(LookupError):
    """Requested record does not belong to an available snapshot."""


async def get_products(
    session: AsyncSession, version: str | None, page: int, page_size: int
) -> ProductPage:
    dataset = await catalog.find_dataset(session, version)
    if dataset is None:
        if version is not None:
            raise CatalogNotFound
        return ProductPage(mode="api", page=page, page_size=page_size)

    products, total = await catalog.product_page(session, dataset.id, page, page_size)
    return ProductPage(
        mode="api",
        items=[ProductItem.model_validate(product) for product in products],
        total=total,
        page=page,
        page_size=page_size,
        dataset_version=dataset.version,
        dataset=DatasetProvenance.from_record(dataset),
    )


async def get_product(
    session: AsyncSession, product_id: int, version: str | None
) -> ProductDetailResponse:
    result = await catalog.find_product(session, product_id, version)
    if result is None:
        raise CatalogNotFound
    product, dataset = result
    return ProductDetailResponse(
        dataset=DatasetProvenance.from_record(dataset),
        product=ProductDetails.model_validate(product),
        stored_reviews=await catalog.stored_review_count(session, product.id),
    )
