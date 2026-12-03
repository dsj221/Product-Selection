from typing import Annotated

from fastapi import APIRouter, Path, Query, Request

from app.api.catalog_deps import CatalogSession, DatasetVersion
from app.schemas.catalog import ProductDetailResponse, ProductPage
from app.schemas.errors import ApiErrorResponse
from app.schemas.product_search import ProductSearchPage, ProductSearchRequest
from app.services.catalog import CatalogNotFound, get_product, get_products

router = APIRouter(prefix="/api/v1/products", tags=["products"])


@router.get("", response_model=ProductPage)
async def list_products(
    request: Request,
    session: CatalogSession,
    dataset_version: DatasetVersion = None,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ProductPage:
    if request.app.state.settings.data_mode == "fixture":
        return ProductPage(mode="fixture", page=page, page_size=page_size)
    return await get_products(session, dataset_version, page, page_size)


@router.post(
    "/search",
    response_model=ProductSearchPage,
    responses={
        404: {"model": ApiErrorResponse, "description": "Unknown data version"},
        422: {"model": ApiErrorResponse, "description": "Invalid search parameters"},
        503: {"model": ApiErrorResponse, "description": "Search dependency unavailable"},
    },
)
async def search_products(
    request: Request,
    payload: ProductSearchRequest,
    session: CatalogSession,
) -> ProductSearchPage:
    return await request.app.state.product_search.search(session, payload)


@router.get("/{product_id}", response_model=ProductDetailResponse)
async def product_detail(
    request: Request,
    session: CatalogSession,
    product_id: Annotated[int, Path(ge=1, le=18_446_744_073_709_551_615)],
    dataset_version: DatasetVersion = None,
) -> ProductDetailResponse:
    if request.app.state.settings.data_mode == "fixture":
        raise CatalogNotFound
    return await get_product(session, product_id, dataset_version)
