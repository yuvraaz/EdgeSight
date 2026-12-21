"""Startup and graceful shutdown for camera workers and the frame pipeline."""

from __future__ import annotations

from edgesight.camera.pipeline import FramePipeline
from edgesight.camera.stream_manager import StreamManager
from edgesight.core.config import RuntimeConfig
from edgesight.core.logging import get_logger

logger = get_logger(__name__)


def start_runtime(
    manager: StreamManager,
    pipeline: FramePipeline,
    runtime: RuntimeConfig,
) -> None:
    runtime.settings.data_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Starting EdgeSight camera workers")
    manager.start()
    pipeline.start()


def shutdown_runtime(manager: StreamManager, pipeline: FramePipeline) -> None:
    logger.info("Stopping EdgeSight runtime")
    pipeline.stop()
    manager.stop()
    logger.info("EdgeSight runtime stopped")
