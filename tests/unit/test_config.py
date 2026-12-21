from __future__ import annotations

from pathlib import Path

import pytest

from edgesight.core.config import AppSettings, ConfigError, load_runtime_config


def _write_cameras(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


def test_loads_valid_camera_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config_path = _write_cameras(
        tmp_path / "cameras.yaml",
        """
cameras:
  - id: camera_01
    name: Tapo C200
    enabled: true
    stream_url_env: TAPO_C200_RTSP_URL
    target_fps: 5
""",
    )
    monkeypatch.setenv("TAPO_C200_RTSP_URL", "rtsp://user:secret@192.168.1.10:554/stream1")
    runtime = load_runtime_config(
        AppSettings(cameras_config=config_path, data_dir=tmp_path / "data")
    )
    assert len(runtime.cameras) == 1
    camera = runtime.cameras[0]
    assert camera.id == "camera_01"
    assert camera.configured is True
    assert camera.stream_url.endswith("/stream1")


def test_missing_url_warns_and_allows_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = _write_cameras(
        tmp_path / "cameras.yaml",
        """
cameras:
  - id: camera_01
    name: Tapo C200
    enabled: true
    stream_url_env: TAPO_C200_RTSP_URL
    target_fps: 5
""",
    )
    monkeypatch.delenv("TAPO_C200_RTSP_URL", raising=False)
    runtime = load_runtime_config(
        AppSettings(cameras_config=config_path, data_dir=tmp_path / "data")
    )
    assert runtime.cameras[0].configured is False
    assert any("TAPO_C200_RTSP_URL" in warning for warning in runtime.warnings)
    assert any("No camera is fully configured" in warning for warning in runtime.warnings)


def test_rejects_duplicate_camera_ids(tmp_path: Path) -> None:
    config_path = _write_cameras(
        tmp_path / "cameras.yaml",
        """
cameras:
  - id: camera_01
    name: One
    stream_url_env: CAM_A
  - id: camera_01
    name: Two
    stream_url_env: CAM_B
""",
    )
    with pytest.raises(ConfigError, match="duplicate ids"):
        load_runtime_config(AppSettings(cameras_config=config_path, data_dir=tmp_path / "data"))


def test_rejects_non_rtsp_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config_path = _write_cameras(
        tmp_path / "cameras.yaml",
        """
cameras:
  - id: camera_01
    name: Tapo C200
    stream_url_env: TAPO_C200_RTSP_URL
""",
    )
    monkeypatch.setenv("TAPO_C200_RTSP_URL", "http://192.168.1.10/stream")
    with pytest.raises(ConfigError, match="rtsp://"):
        load_runtime_config(AppSettings(cameras_config=config_path, data_dir=tmp_path / "data"))


def test_rejects_invalid_camera_id(tmp_path: Path) -> None:
    config_path = _write_cameras(
        tmp_path / "cameras.yaml",
        """
cameras:
  - id: camera 01
    name: Tapo C200
    stream_url_env: TAPO_C200_RTSP_URL
""",
    )
    with pytest.raises(ConfigError, match="failed validation"):
        load_runtime_config(AppSettings(cameras_config=config_path, data_dir=tmp_path / "data"))
