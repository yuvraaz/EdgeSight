"""FPS-limited sampling of latest camera frames and optional sample capture."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from edgesight.camera.frames import is_valid_frame, save_frame
from edgesight.camera.stream_manager import StreamManager
from edgesight.core.config import CameraConfig
from edgesight.core.logging import get_logger

logger = get_logger(__name__)


class FramePipeline:
    """Read the latest buffered frame at each camera's target FPS."""

    def __init__(
        self,
        manager: StreamManager,
        cameras: list[CameraConfig],
        data_dir: Path,
        *,
        save_sample_frames: bool = True,
    ) -> None:
        self._manager = manager
        self._cameras = {camera.id: camera for camera in cameras}
        self._data_dir = data_dir
        self._save_sample_frames = save_sample_frames
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._saved: set[str] = set()
        self._last_sample_at: dict[str, float] = {}

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="edgesight-pipeline", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
        self._thread = None

    def sample_once(self) -> None:
        now = time.monotonic()
        for camera_id, camera in self._cameras.items():
            if not camera.enabled or not camera.configured:
                continue
            interval = 1.0 / camera.target_fps
            last = self._last_sample_at.get(camera_id, 0.0)
            if now - last < interval:
                continue
            frame = self._manager.latest_frame(camera_id)
            if frame is None or not is_valid_frame(frame.image):
                continue
            self._last_sample_at[camera_id] = now
            if self._save_sample_frames and camera_id not in self._saved:
                destination = self._data_dir / "samples" / f"{camera_id}.jpg"
                try:
                    save_frame(frame.image, destination)
                    self._saved.add(camera_id)
                except OSError as exc:
                    logger.warning(
                        "Unable to save sample frame",
                        extra={"edgesight": {"camera_id": camera_id, "error": str(exc)}},
                    )

    def _run(self) -> None:
        while not self._stop.is_set():
            self.sample_once()
            self._stop.wait(0.05)
