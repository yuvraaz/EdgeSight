from datetime import UTC, datetime

import numpy as np

from edgesight.camera.interfaces import ConnectionState, Frame
from edgesight.camera.stream_manager import CameraWorker, LatestFrameBuffer
from edgesight.core.config import AppSettings, CameraConfig


def test_latest_frame_buffer_keeps_only_newest_frame() -> None:
    buffer = LatestFrameBuffer()
    first = Frame("camera_01", np.zeros((2, 2, 3), dtype=np.uint8), datetime.now(UTC), 2, 2)
    second = Frame("camera_01", np.ones((2, 2, 3), dtype=np.uint8), datetime.now(UTC), 2, 2)
    buffer.put(first)
    buffer.put(second)
    latest = buffer.get()
    assert latest is second
    buffer.clear()
    assert buffer.get() is None


def test_disabled_and_unconfigured_workers_do_not_start(settings: AppSettings) -> None:
    disabled = CameraConfig(
        id="camera_off",
        name="Off",
        enabled=False,
        stream_url_env="CAM_OFF",
        stream_url="rtsp://user:secret@192.168.1.10:554/stream1",
    )
    unconfigured = CameraConfig(
        id="camera_empty",
        name="Empty",
        enabled=True,
        stream_url_env="CAM_EMPTY",
    )
    disabled_worker = CameraWorker(disabled, settings)
    empty_worker = CameraWorker(unconfigured, settings)
    disabled_worker.start()
    empty_worker.start()
    assert disabled_worker.status().state == ConnectionState.DISABLED
    assert empty_worker.status().state == ConnectionState.UNCONFIGURED
    disabled_worker.stop()
    empty_worker.stop()
