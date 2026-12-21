import time

import numpy as np
from fastapi.testclient import TestClient

from edgesight.api.app import create_app
from edgesight.camera.pipeline import FramePipeline
from edgesight.camera.stream_manager import StreamManager
from edgesight.core.config import AppSettings, CameraConfig, RuntimeConfig


class _FailingClient:
    @property
    def is_open(self) -> bool:
        return False

    def open(self) -> None:
        raise RuntimeError("no hardware")

    def read(self) -> np.ndarray | None:
        return None

    def release(self) -> None:
        return None


def test_health_reports_unconfigured_camera_without_secrets(tmp_path) -> None:
    settings = AppSettings(data_dir=tmp_path / "data")
    camera = CameraConfig(
        id="camera_01",
        name="Tapo C200",
        enabled=True,
        stream_url_env="TAPO_C200_RTSP_URL",
        stream_url="rtsp://user:secret@192.168.1.10:554/stream1",
    )
    runtime = RuntimeConfig(settings=settings, cameras=[camera], cameras_config_path=None)
    manager = StreamManager(
        runtime.cameras,
        settings,
        client_factory=lambda _camera, _settings: _FailingClient(),
        sleeper=lambda _seconds: time.sleep(0.01),
    )
    pipeline = FramePipeline(manager, runtime.cameras, settings.data_dir, save_sample_frames=False)
    app = create_app(runtime, stream_manager=manager, pipeline=pipeline)

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    body = response.text
    assert payload["service"] == "edgesight"
    assert payload["cameras"][0]["id"] == "camera_01"
    assert "secret" not in body
    assert "rtsp://" not in body
    assert payload["status"] in {"ok", "degraded"}


def test_health_starts_with_no_cameras(tmp_path) -> None:
    settings = AppSettings(data_dir=tmp_path / "data")
    runtime = RuntimeConfig(
        settings=settings,
        cameras=[],
        cameras_config_path=None,
        warnings=["No camera is fully configured."],
    )
    app = create_app(runtime)
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["cameras"] == []
