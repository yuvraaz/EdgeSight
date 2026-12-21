from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from edgesight.core.config import AppSettings, CameraConfig, RuntimeConfig


@pytest.fixture
def sample_frame() -> np.ndarray:
    return np.zeros((48, 64, 3), dtype=np.uint8)


@pytest.fixture
def settings(tmp_path: Path) -> AppSettings:
    return AppSettings(
        data_dir=tmp_path / "data",
        save_sample_frames=True,
        frame_max_width=1280,
        reconnect_initial_seconds=0.01,
        reconnect_max_seconds=0.04,
        reconnect_multiplier=2.0,
    )


@pytest.fixture
def camera() -> CameraConfig:
    return CameraConfig(
        id="camera_01",
        name="Tapo C200",
        enabled=True,
        stream_url_env="TAPO_C200_RTSP_URL",
        target_fps=5,
        stream_url="rtsp://user:secret@192.168.1.100:554/stream1",
    )


@pytest.fixture
def runtime(settings: AppSettings, camera: CameraConfig) -> RuntimeConfig:
    return RuntimeConfig(
        settings=settings,
        cameras=[camera],
        cameras_config_path=None,
        warnings=[],
    )
