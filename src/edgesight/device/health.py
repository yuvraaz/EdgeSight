"""Build a secret-free application health payload."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from edgesight import __version__
from edgesight.camera.interfaces import CameraStatus, ConnectionState
from edgesight.camera.stream_manager import StreamManager
from edgesight.core.config import RuntimeConfig


def _serialize_camera(status: CameraStatus) -> dict[str, Any]:
    return {
        "id": status.id,
        "name": status.name,
        "enabled": status.enabled,
        "state": status.state.value,
        "last_frame_at": status.last_frame_at.isoformat() if status.last_frame_at else None,
        "reconnect_attempts": status.reconnect_attempts,
        "last_error": status.last_error,
    }


def application_status(cameras: list[CameraStatus]) -> str:
    enabled = [camera for camera in cameras if camera.enabled]
    if not enabled:
        return "ok"
    unhealthy = {
        ConnectionState.DISCONNECTED,
        ConnectionState.CONNECTING,
        ConnectionState.UNCONFIGURED,
        ConnectionState.STOPPED,
    }
    if any(camera.state in unhealthy for camera in enabled):
        return "degraded"
    return "ok"


def build_health_payload(runtime: RuntimeConfig, manager: StreamManager) -> dict[str, Any]:
    cameras = manager.statuses()
    return {
        "status": application_status(cameras),
        "service": "edgesight",
        "version": __version__,
        "checked_at": datetime.now(UTC).isoformat(),
        "warnings": runtime.warnings,
        "cameras": [_serialize_camera(status) for status in cameras],
    }
