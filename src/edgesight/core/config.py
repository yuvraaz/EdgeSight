"""Application settings and multi-camera configuration loading."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from edgesight.core.logging import get_logger
from edgesight.core.redact import redact_rtsp_url

logger = get_logger(__name__)

DEFAULT_CAMERAS_CONFIG = Path("config/cameras.yaml")
EXAMPLE_CAMERAS_CONFIG = Path("config/cameras.example.yaml")


class ConfigError(ValueError):
    """Raised when EdgeSight configuration is invalid."""


class CameraConfig(BaseModel):
    """One configured network camera. Stream URLs come from the environment."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    enabled: bool = True
    stream_url_env: str = Field(min_length=1)
    target_fps: float = Field(default=5.0, gt=0, le=30)
    stream_url: str | None = Field(default=None, exclude=True)

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.replace("_", "").replace("-", "").isalnum():
            raise ValueError(
                "camera id must contain only letters, numbers, hyphens, and underscores"
            )
        return cleaned

    @property
    def configured(self) -> bool:
        return bool(self.stream_url)


class AppSettings(BaseSettings):
    """Process-level settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_prefix="EDGESIGHT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "0.0.0.0"
    port: int = Field(default=8080, ge=1, le=65535)
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    cameras_config: Path | None = None
    secrets_file: Path = Path("config/secrets.env")
    save_sample_frames: bool = True
    frame_max_width: int | None = Field(default=1280, ge=160)
    open_timeout_ms: int = Field(default=5000, ge=500)
    read_timeout_ms: int = Field(default=5000, ge=500)
    reconnect_initial_seconds: float = Field(default=1.0, gt=0)
    reconnect_max_seconds: float = Field(default=30.0, gt=0)
    reconnect_multiplier: float = Field(default=2.0, ge=1.0)

    @model_validator(mode="after")
    def validate_backoff(self) -> AppSettings:
        if self.reconnect_max_seconds < self.reconnect_initial_seconds:
            raise ValueError(
                "EDGESIGHT_RECONNECT_MAX_SECONDS must be >= EDGESIGHT_RECONNECT_INITIAL_SECONDS"
            )
        return self


class RuntimeConfig(BaseModel):
    """Validated settings plus resolved camera list."""

    settings: AppSettings
    cameras: list[CameraConfig]
    cameras_config_path: Path | None
    warnings: list[str] = Field(default_factory=list)


def _project_root() -> Path:
    return Path.cwd()


def load_local_environment(secrets_file: Path | None = None) -> None:
    """Load .env and an optional ignored secrets file without overriding real env vars."""
    load_dotenv(_project_root() / ".env", override=False)
    path = secrets_file or Path(os.environ.get("EDGESIGHT_SECRETS_FILE", "config/secrets.env"))
    if not path.is_absolute():
        path = _project_root() / path
    if path.is_file():
        load_dotenv(path, override=False)


def _resolve_cameras_path(settings: AppSettings) -> tuple[Path | None, list[str]]:
    warnings: list[str] = []
    if settings.cameras_config is not None:
        path = (
            settings.cameras_config
            if settings.cameras_config.is_absolute()
            else _project_root() / settings.cameras_config
        )
        if path.is_file():
            return path, warnings
        raise ConfigError(
            f"Camera configuration file {path} was not found. "
            "Set EDGESIGHT_CAMERAS_CONFIG to an existing YAML file."
        )

    candidates = [DEFAULT_CAMERAS_CONFIG, EXAMPLE_CAMERAS_CONFIG]
    example_path = (_project_root() / EXAMPLE_CAMERAS_CONFIG).resolve()
    for candidate in candidates:
        path = candidate if candidate.is_absolute() else _project_root() / candidate
        if path.is_file():
            if path.resolve() == example_path:
                warnings.append(
                    "Using config/cameras.example.yaml because config/cameras.yaml "
                    "was not found. Copy the example and set camera RTSP environment variables."
                )
            return path, warnings

    warnings.append(
        "No camera configuration file was found. EdgeSight will start with no cameras. "
        "Copy config/cameras.example.yaml to config/cameras.yaml to add streams."
    )
    return None, warnings


def _read_camera_yaml(path: Path) -> list[dict[str, Any]]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Camera configuration {path} is not valid YAML: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"Unable to read camera configuration {path}: {exc}") from exc

    if raw is None:
        return []
    if not isinstance(raw, dict) or "cameras" not in raw:
        raise ConfigError(
            f"Camera configuration {path} must be a mapping with a top-level 'cameras' list."
        )
    cameras = raw["cameras"]
    if cameras is None:
        return []
    if not isinstance(cameras, list):
        raise ConfigError(f"'cameras' in {path} must be a list.")
    for index, item in enumerate(cameras):
        if not isinstance(item, dict):
            raise ConfigError(f"Camera entry #{index + 1} in {path} must be a mapping.")
    return cameras


def _validate_rtsp_url(camera_id: str, env_name: str, url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme.lower() not in {"rtsp", "rtsps"}:
        raise ConfigError(
            f"Camera {camera_id}: {env_name} must be an rtsp:// or rtsps:// URL, "
            f"got scheme '{parts.scheme or 'missing'}'."
        )
    if not parts.hostname:
        raise ConfigError(
            f"Camera {camera_id}: {env_name} is missing a host. "
            "Expected rtsp://USER:PASSWORD@CAMERA_IP:554/stream1."
        )
    return url


def resolve_camera_urls(cameras: list[CameraConfig]) -> tuple[list[CameraConfig], list[str]]:
    """Attach RTSP URLs from the environment without logging credential values."""
    warnings: list[str] = []
    resolved: list[CameraConfig] = []
    for camera in cameras:
        url = os.environ.get(camera.stream_url_env, "").strip() or None
        if camera.enabled and not url:
            warnings.append(
                f"Camera {camera.id} ({camera.name}) is enabled but {camera.stream_url_env} "
                "is not set. The camera will stay unconfigured until the URL is provided."
            )
        if url:
            url = _validate_rtsp_url(camera.id, camera.stream_url_env, url)
        resolved.append(camera.model_copy(update={"stream_url": url}))
    return resolved, warnings


def load_runtime_config(settings: AppSettings | None = None) -> RuntimeConfig:
    """Load, validate, and resolve EdgeSight configuration."""
    load_local_environment(settings.secrets_file if settings else None)
    settings = settings or AppSettings()
    load_local_environment(settings.secrets_file)

    cameras_path, warnings = _resolve_cameras_path(settings)
    cameras: list[CameraConfig] = []
    if cameras_path is not None:
        raw_cameras = _read_camera_yaml(cameras_path)
        try:
            cameras = [CameraConfig.model_validate(item) for item in raw_cameras]
        except Exception as exc:
            raise ConfigError(
                f"Camera configuration {cameras_path} failed validation: {exc}"
            ) from exc

        ids = [camera.id for camera in cameras]
        duplicates = sorted({camera_id for camera_id in ids if ids.count(camera_id) > 1})
        if duplicates:
            raise ConfigError(
                "Camera configuration contains duplicate ids: " + ", ".join(duplicates)
            )

        cameras, url_warnings = resolve_camera_urls(cameras)
        warnings.extend(url_warnings)

    enabled = [camera for camera in cameras if camera.enabled]
    configured = [camera for camera in enabled if camera.configured]
    if not configured:
        warnings.append(
            "No camera is fully configured. EdgeSight will start the API and wait; "
            "set RTSP environment variables to begin streaming."
        )

    for warning in warnings:
        logger.warning(warning)

    logger.info(
        "Loaded EdgeSight configuration",
        extra={
            "edgesight": {
                "cameras_config": str(cameras_path) if cameras_path else None,
                "camera_count": len(cameras),
                "configured_cameras": [camera.id for camera in configured],
                "sample_urls": {
                    camera.id: redact_rtsp_url(camera.stream_url) for camera in configured
                },
            }
        },
    )
    return RuntimeConfig(
        settings=settings,
        cameras=cameras,
        cameras_config_path=cameras_path,
        warnings=warnings,
    )
