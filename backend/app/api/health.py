from typing import Literal

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.services.health import DependencyStatus

router = APIRouter(prefix="/health", tags=["health"])


class Liveness(BaseModel):
    status: Literal["ok"] = "ok"


class ReadinessDetails(BaseModel):
    checks: dict[str, DependencyStatus]


class Readiness(ReadinessDetails):
    status: Literal["ready"] = "ready"


class ReadinessError(BaseModel):
    code: Literal["DEPENDENCY_UNAVAILABLE"] = "DEPENDENCY_UNAVAILABLE"
    message: str = "One or more dependencies are unavailable"
    request_id: str
    details: ReadinessDetails


class NotReady(BaseModel):
    error: ReadinessError


@router.get("/live")
async def live() -> Liveness:
    return Liveness()


@router.get("/ready", response_model=Readiness, responses={503: {"model": NotReady}})
async def ready(request: Request) -> Readiness | JSONResponse:
    checks = await request.app.state.readiness.check()
    if all(value == "up" for value in checks.values()):
        return Readiness(checks=checks)

    error = NotReady(
        error=ReadinessError(
            request_id=request.state.request_id, details=ReadinessDetails(checks=checks)
        )
    )
    return JSONResponse(content=error.model_dump(), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
