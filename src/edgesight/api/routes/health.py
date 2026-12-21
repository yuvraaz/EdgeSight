"""Health endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from edgesight.device.health import build_health_payload

router = APIRouter()


@router.get("/health")
def health(request: Request) -> dict:
    runtime = request.app.state.runtime
    manager = request.app.state.stream_manager
    return build_health_payload(runtime, manager)
