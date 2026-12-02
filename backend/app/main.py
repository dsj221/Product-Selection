from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from http import HTTPStatus
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api import health
from app.api.v1 import dashboard
from app.config import Settings
from app.services.health import ReadinessService


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.readiness = ReadinessService(config)
        try:
            yield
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
        status = HTTPStatus(error.status_code)
        return JSONResponse(
            status_code=status,
            headers=error.headers,
            content={
                "error": {
                    "code": status.name,
                    "message": status.phrase,
                    "request_id": request.state.request_id,
                    "details": {},
                }
            },
        )

    app.include_router(health.router)
    app.include_router(dashboard.router)
    return app


app = create_app()
