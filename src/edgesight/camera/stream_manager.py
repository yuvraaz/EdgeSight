"""Independent camera workers with bounded buffers and reconnect backoff."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import UTC, datetime

from edgesight.camera.frames import is_valid_frame, resize_frame
from edgesight.camera.interfaces import CameraClient, CameraStatus, ConnectionState, Frame
from edgesight.camera.rtsp_client import RtspClient
from edgesight.core.config import AppSettings, CameraConfig
from edgesight.core.logging import get_logger
from edgesight.core.redact import redact_secrets

logger = get_logger(__name__)

ClientFactory = Callable[[CameraConfig, AppSettings], CameraClient]
Sleeper = Callable[[float], None]


class LatestFrameBuffer:
    """Size-1 buffer that drops stale frames instead of growing without bound."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._frame: Frame | None = None

    def put(self, frame: Frame) -> None:
        with self._lock:
            self._frame = frame

    def get(self) -> Frame | None:
        with self._lock:
            return self._frame

    def clear(self) -> None:
        with self._lock:
            self._frame = None


def next_backoff_seconds(
    attempt: int,
    *,
    initial: float,
    multiplier: float,
    maximum: float,
) -> float:
    """Return bounded exponential backoff for a 0-based reconnect attempt."""
    exponent = min(max(attempt, 0), 16)
    delay = initial * (multiplier**exponent)
    return min(maximum, delay)


def default_client_factory(camera: CameraConfig, settings: AppSettings) -> CameraClient:
    if not camera.stream_url:
        raise ValueError(f"Camera {camera.id} has no RTSP URL")
    return RtspClient(
        camera.stream_url,
        open_timeout_ms=settings.open_timeout_ms,
        read_timeout_ms=settings.read_timeout_ms,
        camera_id=camera.id,
    )


class CameraWorker:
    """Capture loop for one camera. Failures stay isolated to this worker."""

    def __init__(
        self,
        camera: CameraConfig,
        settings: AppSettings,
        *,
        client_factory: ClientFactory = default_client_factory,
        sleeper: Sleeper | None = None,
    ) -> None:
        self.camera = camera
        self.settings = settings
        self._client_factory = client_factory
        self._stop = threading.Event()
        self._sleeper = sleeper
        self._thread: threading.Thread | None = None
        self._buffer = LatestFrameBuffer()
        self._lock = threading.Lock()
        self._state = self._initial_state()
        self._last_frame_at: datetime | None = None
        self._reconnect_attempts = 0
        self._last_error: str | None = None
        self._client: CameraClient | None = None

    def _initial_state(self) -> ConnectionState:
        if not self.camera.enabled:
            return ConnectionState.DISABLED
        if not self.camera.configured:
            return ConnectionState.UNCONFIGURED
        return ConnectionState.DISCONNECTED

    def start(self) -> None:
        if not self.camera.enabled or not self.camera.configured:
            logger.warning(
                "Camera worker not started",
                extra={
                    "edgesight": {
                        "camera_id": self.camera.id,
                        "state": self._state.value,
                    }
                },
            )
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name=f"edgesight-{self.camera.id}",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=timeout)
        self._release_client()
        self._buffer.clear()
        with self._lock:
            if self._state not in {ConnectionState.DISABLED, ConnectionState.UNCONFIGURED}:
                self._state = ConnectionState.STOPPED
        self._thread = None

    def latest_frame(self) -> Frame | None:
        return self._buffer.get()

    def status(self) -> CameraStatus:
        with self._lock:
            return CameraStatus(
                id=self.camera.id,
                name=self.camera.name,
                enabled=self.camera.enabled,
                state=self._state,
                last_frame_at=self._last_frame_at,
                reconnect_attempts=self._reconnect_attempts,
                last_error=self._last_error,
            )

    def _set_state(
        self,
        state: ConnectionState,
        *,
        error: str | None = None,
        reset_attempts: bool = False,
    ) -> None:
        with self._lock:
            self._state = state
            if error is not None:
                self._last_error = redact_secrets(error)
            if reset_attempts:
                self._reconnect_attempts = 0
                self._last_error = None

    def _increment_attempts(self) -> int:
        with self._lock:
            self._reconnect_attempts += 1
            return self._reconnect_attempts

    def _wait(self, seconds: float) -> None:
        if self._sleeper is not None:
            self._sleeper(seconds)
            return
        self._stop.wait(seconds)

    def _release_client(self) -> None:
        client = self._client
        self._client = None
        if client is None:
            return
        try:
            client.release()
        except Exception as exc:  # noqa: BLE001 - cleanup must not raise
            logger.warning(
                "Failed to release camera client",
                extra={"edgesight": {"camera_id": self.camera.id, "error": str(exc)}},
            )

    def _run(self) -> None:
        consecutive_failures = 0
        while not self._stop.is_set():
            try:
                if self._client is None or not self._client.is_open:
                    self._connect()
                    consecutive_failures = 0
                image = self._client.read() if self._client is not None else None
                if not is_valid_frame(image):
                    consecutive_failures += 1
                    if consecutive_failures >= 3:
                        raise RuntimeError("RTSP stream returned empty or invalid frames")
                    self._stop.wait(0.05)
                    continue
                consecutive_failures = 0
                assert image is not None
                processed = resize_frame(image, self.settings.frame_max_width)
                captured_at = datetime.now(UTC)
                height, width = processed.shape[:2]
                frame = Frame(
                    camera_id=self.camera.id,
                    image=processed,
                    captured_at=captured_at,
                    width=width,
                    height=height,
                )
                self._buffer.put(frame)
                with self._lock:
                    self._last_frame_at = captured_at
                    self._state = ConnectionState.CONNECTED
                    self._reconnect_attempts = 0
                    self._last_error = None
            except Exception as exc:  # noqa: BLE001 - isolate camera failures
                if self._stop.is_set():
                    break
                self._handle_disconnect(str(exc))
        self._release_client()

    def _connect(self) -> None:
        self._set_state(ConnectionState.CONNECTING)
        self._release_client()
        client = self._client_factory(self.camera, self.settings)
        try:
            client.open()
        except Exception:
            try:
                client.release()
            except Exception as release_exc:  # noqa: BLE001 - cleanup must not raise
                logger.warning(
                    "Failed to release camera client after open error",
                    extra={
                        "edgesight": {
                            "camera_id": self.camera.id,
                            "error": str(release_exc),
                        }
                    },
                )
            raise
        self._client = client

    def _handle_disconnect(self, error: str) -> None:
        self._release_client()
        self._buffer.clear()
        attempt = self._increment_attempts()
        delay = next_backoff_seconds(
            attempt - 1,
            initial=self.settings.reconnect_initial_seconds,
            multiplier=self.settings.reconnect_multiplier,
            maximum=self.settings.reconnect_max_seconds,
        )
        self._set_state(ConnectionState.DISCONNECTED, error=error)
        logger.warning(
            "Camera stream interrupted; reconnect scheduled",
            extra={
                "edgesight": {
                    "camera_id": self.camera.id,
                    "attempt": attempt,
                    "backoff_seconds": delay,
                    "error": redact_secrets(error),
                }
            },
        )
        self._wait(delay)


class StreamManager:
    """Start and stop one worker per configured camera."""

    def __init__(
        self,
        cameras: list[CameraConfig],
        settings: AppSettings,
        *,
        client_factory: ClientFactory = default_client_factory,
        sleeper: Sleeper | None = None,
    ) -> None:
        self.settings = settings
        self._workers = {
            camera.id: CameraWorker(
                camera,
                settings,
                client_factory=client_factory,
                sleeper=sleeper,
            )
            for camera in cameras
        }

    def start(self) -> None:
        for worker in self._workers.values():
            worker.start()

    def stop(self) -> None:
        for worker in self._workers.values():
            worker.stop()

    def statuses(self) -> list[CameraStatus]:
        return [worker.status() for worker in self._workers.values()]

    def latest_frame(self, camera_id: str) -> Frame | None:
        worker = self._workers.get(camera_id)
        if worker is None:
            return None
        return worker.latest_frame()

    def worker(self, camera_id: str) -> CameraWorker | None:
        return self._workers.get(camera_id)
