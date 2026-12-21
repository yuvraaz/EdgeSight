"""OpenCV/FFmpeg RTSP client isolated from the rest of the application."""

from __future__ import annotations

import os

import cv2
import numpy as np

from edgesight.camera.frames import is_valid_frame
from edgesight.core.logging import get_logger
from edgesight.core.redact import redact_rtsp_url

logger = get_logger(__name__)


class RtspClientError(RuntimeError):
    """Raised when an RTSP stream cannot be opened."""


class RtspClient:
    """Blocking RTSP reader backed by OpenCV's FFmpeg capture."""

    def __init__(
        self,
        stream_url: str,
        *,
        open_timeout_ms: int = 5000,
        read_timeout_ms: int = 5000,
        camera_id: str = "camera",
    ) -> None:
        self._stream_url = stream_url
        self._open_timeout_ms = open_timeout_ms
        self._read_timeout_ms = read_timeout_ms
        self._camera_id = camera_id
        self._capture: cv2.VideoCapture | None = None

    @property
    def is_open(self) -> bool:
        return self._capture is not None and self._capture.isOpened()

    def open(self) -> None:
        self.release()
        os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
        capture = cv2.VideoCapture(self._stream_url, cv2.CAP_FFMPEG)
        capture.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, float(self._open_timeout_ms))
        capture.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, float(self._read_timeout_ms))
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not capture.isOpened():
            capture.release()
            raise RtspClientError(
                f"Unable to open RTSP stream for {self._camera_id} "
                f"({redact_rtsp_url(self._stream_url)})"
            )
        self._capture = capture
        logger.info(
            "Opened RTSP stream",
            extra={
                "edgesight": {
                    "camera_id": self._camera_id,
                    "stream": redact_rtsp_url(self._stream_url),
                }
            },
        )

    def read(self) -> np.ndarray | None:
        if not self.is_open or self._capture is None:
            return None
        ok, frame = self._capture.read()
        if not ok or not is_valid_frame(frame):
            return None
        return frame

    def release(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None
