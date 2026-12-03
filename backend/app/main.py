import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from http import HTTPStatus
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker
from starlette.exceptions import HTTPException

from app.api import health
from app.api.v1 import catalog, dashboard
from app.config import Settings
from app.services.catalog import CatalogNotFound
from app.services.health import ReadinessService
from app.services.product_search import ProductSearchService, ProductSearchUnavailable

logger = logging.getLogger(__name__)


def api_error(
    request: Request,
    status: HTTPStatus,
    *,
    code: str | None = None,
    details: dict | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        headers=headers,
        content={
            "error": {
                "code": code or status.name,
                "message": status.phrase,
                "request_id": request.state.request_id,
                "details": details or {},
            }
        },
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.readiness = ReadinessService(config)
        app.state.mysql_sessions = async_sessionmaker(app.state.readiness.engine)
        app.state.product_search = ProductSearchService(config)
        try:
            yield
        finally:
            try:
                await app.state.product_search.close()
            finally:
                await app.state.readiness.close()

    app = FastAPI(title="GlobalScout AI", version="0.1.0", lifespan=lifespan)
    app.state.settings = config

    @app.middleware("http")
    async def set_response_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
        return api_error(request, HTTPStatus(error.status_code), headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        return api_error(
            request,
            HTTPStatus.UNPROCESSABLE_ENTITY,
            code="VALIDATION_ERROR",
            details={
                "fields": [
                    {"location": item["loc"], "code": item["type"]} for item in error.errors()
                ]
            },
        )

    @app.exception_handler(CatalogNotFound)
    async def handle_missing_record(request: Request, _error: CatalogNotFound) -> JSONResponse:
        return api_error(request, HTTPStatus.NOT_FOUND)

    @app.exception_handler(SQLAlchemyError)
    async def handle_catalog_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
        logger.warning(
            "catalog_read_unavailable request_id=%s error=%s",
            request.state.request_id,
            type(error).__name__,
        )
        return api_error(request, HTTPStatus.SERVICE_UNAVAILABLE, code="CATALOG_UNAVAILABLE")

    @app.exception_handler(ProductSearchUnavailable)
    async def handle_search_error(
        request: Request, error: ProductSearchUnavailable
    ) -> JSONResponse:
        logger.warning(
            "product_search_unavailable request_id=%s code=%s error=%s",
            request.state.request_id,
            error.code,
            type(error.__cause__).__name__,
        )
        return api_error(request, HTTPStatus.SERVICE_UNAVAILABLE, code=error.code)

    app.include_router(health.router)
    app.include_router(dashboard.router)
    app.include_router(catalog.router)
    return app


app = create_app()
