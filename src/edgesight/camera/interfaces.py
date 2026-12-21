"""Vendor-agnostic camera stream contracts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

import numpy as np


class ConnectionState(StrEnum):
    DISABLED = "disabled"
    UNCONFIGURED = "unconfigured"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    STOPPED = "stopped"


@dataclass(frozen=True)
class Frame:
    """A captured video frame with capture metadata."""

    camera_id: str
    image: np.ndarray
    captured_at: datetime
    width: int
    height: int


@dataclass(frozen=True)
class CameraStatus:
    """Secret-free camera connection summary."""

    id: str
    name: str
    enabled: bool
    state: ConnectionState
    last_frame_at: datetime | None
    reconnect_attempts: int
    last_error: str | None = None


class CameraClient(Protocol):
    """Open, read, and release a single camera stream."""

    def open(self) -> None: ...

    def read(self) -> np.ndarray | None: ...

    def release(self) -> None: ...

    @property
    def is_open(self) -> bool: ...
