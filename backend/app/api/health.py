from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.db.session import database_is_ready

router = APIRouter()


class LivenessResponse(BaseModel):
    status: str


class ReadinessResponse(BaseModel):
    status: str


@router.get("/live", response_model=LivenessResponse, tags=["health"])
def read_liveness() -> LivenessResponse:
    return LivenessResponse(status="ok")


@router.get("/ready", response_model=ReadinessResponse, tags=["health"])
def read_readiness() -> ReadinessResponse:
    if not database_is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "database_unavailable"},
        )
    return ReadinessResponse(status="ok")
