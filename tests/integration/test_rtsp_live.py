"""Manual real-camera check. CI must not require camera credentials.

Run with:
    EDGESIGHT_RTSP_URL='rtsp://USER:PASSWORD@CAMERA_IP:554/stream1' pytest -m integration
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from edgesight.camera.frames import is_valid_frame, save_frame
from edgesight.camera.rtsp_client import RtspClient

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    not os.environ.get("EDGESIGHT_RTSP_URL"),
    reason="Set EDGESIGHT_RTSP_URL to run the live RTSP integration test",
)
def test_live_rtsp_camera_captures_frame(tmp_path: Path) -> None:
    client = RtspClient(os.environ["EDGESIGHT_RTSP_URL"], camera_id="integration")
    try:
        client.open()
        frame = None
        for _ in range(30):
            frame = client.read()
            if is_valid_frame(frame):
                break
        assert is_valid_frame(frame)
        destination = tmp_path / "live.jpg"
        save_frame(frame, destination)
        assert destination.is_file()
    finally:
        client.release()
