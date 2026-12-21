from __future__ import annotations

import threading
import time

import numpy as np

from edgesight.camera.interfaces import ConnectionState
from edgesight.camera.stream_manager import CameraWorker, StreamManager, next_backoff_seconds
from edgesight.core.config import AppSettings, CameraConfig


class FakeClient:
    def __init__(
        self,
        frames: list[np.ndarray | None] | None = None,
        *,
        fail_open: bool = False,
        open_failures: int = 0,
        repeat_last: bool = True,
    ) -> None:
        self.frames = list(frames or [])
        self.fail_open = fail_open
        self.open_failures = open_failures
        self.repeat_last = repeat_last
        self.open_calls = 0
        self.release_calls = 0
        self._open = False

    @property
    def is_open(self) -> bool:
        return self._open

    def open(self) -> None:
        self.open_calls += 1
        if self.fail_open or self.open_calls <= self.open_failures:
            raise RuntimeError("open failed")
        self._open = True

    def read(self) -> np.ndarray | None:
        if self.frames:
            return self.frames.pop(0)
        if self.repeat_last:
            return np.zeros((16, 16, 3), dtype=np.uint8)
        return None

    def release(self) -> None:
        self.release_calls += 1
        self._open = False


def test_backoff_is_exponential_and_bounded() -> None:
    assert next_backoff_seconds(0, initial=1, multiplier=2, maximum=30) == 1
    assert next_backoff_seconds(1, initial=1, multiplier=2, maximum=30) == 2
    assert next_backoff_seconds(2, initial=1, multiplier=2, maximum=30) == 4
    assert next_backoff_seconds(10, initial=1, multiplier=2, maximum=30) == 30
    assert next_backoff_seconds(1000, initial=1, multiplier=2, maximum=30) == 30


def test_reconnects_after_open_failure(settings: AppSettings, camera: CameraConfig) -> None:
    client = FakeClient(open_failures=1)
    sleeps: list[float] = []
    started = threading.Event()

    def factory(_camera: CameraConfig, _settings: AppSettings) -> FakeClient:
        return client

    def sleeper(seconds: float) -> None:
        sleeps.append(seconds)
        started.set()
        time.sleep(0.01)

    worker = CameraWorker(camera, settings, client_factory=factory, sleeper=sleeper)
    worker.start()
    assert started.wait(2)
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and worker.latest_frame() is None:
        time.sleep(0.01)
    frame = worker.latest_frame()
    status = worker.status()
    worker.stop()

    assert client.open_calls >= 2
    assert sleeps
    assert sleeps[0] == settings.reconnect_initial_seconds
    assert frame is not None
    assert status.state == ConnectionState.CONNECTED
    assert worker.status().state == ConnectionState.STOPPED
    assert client.release_calls >= 1


def test_invalid_frames_trigger_reconnect(settings: AppSettings, camera: CameraConfig) -> None:
    client = FakeClient(frames=[None, None, None, None, None, None], repeat_last=False)
    saw_disconnect = threading.Event()

    def factory(_camera: CameraConfig, _settings: AppSettings) -> FakeClient:
        return client

    def sleeper(_seconds: float) -> None:
        saw_disconnect.set()
        time.sleep(0.01)

    worker = CameraWorker(camera, settings, client_factory=factory, sleeper=sleeper)
    worker.start()
    assert saw_disconnect.wait(2)
    status = worker.status()
    worker.stop()
    assert status.state in {ConnectionState.DISCONNECTED, ConnectionState.CONNECTING}
    assert status.reconnect_attempts >= 1
    assert client.release_calls >= 1


def test_one_failed_camera_does_not_stop_another(settings: AppSettings) -> None:
    healthy = CameraConfig(
        id="camera_ok",
        name="Healthy",
        stream_url_env="CAM_OK",
        stream_url="rtsp://user:secret@192.168.1.10:554/stream1",
    )
    broken = CameraConfig(
        id="camera_bad",
        name="Broken",
        stream_url_env="CAM_BAD",
        stream_url="rtsp://user:secret@192.168.1.11:554/stream1",
    )
    clients = {
        "camera_ok": FakeClient(),
        "camera_bad": FakeClient(fail_open=True),
    }

    def factory(camera: CameraConfig, _settings: AppSettings) -> FakeClient:
        return clients[camera.id]

    manager = StreamManager(
        [healthy, broken],
        settings,
        client_factory=factory,
        sleeper=lambda _seconds: time.sleep(0.01),
    )
    manager.start()
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and manager.latest_frame("camera_ok") is None:
        time.sleep(0.01)
    ok_frame = manager.latest_frame("camera_ok")
    ok_status = manager.worker("camera_ok").status()
    bad_status = manager.worker("camera_bad").status()
    manager.stop()

    assert ok_frame is not None or ok_status.last_frame_at is not None
    assert ok_status.state in {ConnectionState.CONNECTED, ConnectionState.STOPPED}
    assert bad_status.reconnect_attempts >= 1
    assert clients["camera_ok"].release_calls >= 1
    assert clients["camera_bad"].release_calls >= 1
