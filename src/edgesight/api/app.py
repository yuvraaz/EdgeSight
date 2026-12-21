"""FastAPI application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from edgesight.api.routes.health import router as health_router
from edgesight.camera.pipeline import FramePipeline
from edgesight.camera.stream_manager import StreamManager
from edgesight.core.config import RuntimeConfig
from edgesight.core.lifecycle import shutdown_runtime, start_runtime
from edgesight.core.logging import get_logger

logger = get_logger(__name__)


def create_app(
    runtime: RuntimeConfig,
    *,
    stream_manager: StreamManager | None = None,
    pipeline: FramePipeline | None = None,
) -> FastAPI:
    manager = stream_manager or StreamManager(runtime.cameras, runtime.settings)
    frame_pipeline = pipeline or FramePipeline(
        manager,
        runtime.cameras,
        runtime.settings.data_dir,
        save_sample_frames=runtime.settings.save_sample_frames,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        start_runtime(manager, frame_pipeline, runtime)
        try:
            yield
        finally:
            shutdown_runtime(manager, frame_pipeline)

    app = FastAPI(title="EdgeSight", version="0.1.0", lifespan=lifespan)
    app.state.runtime = runtime
    app.state.stream_manager = manager
    app.state.pipeline = frame_pipeline
    app.include_router(health_router)
    return app
