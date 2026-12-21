#!/usr/bin/env python3
"""Open one RTSP camera, read frames, and optionally save a sample image.

This script is meant to be run manually. It never prints credential-bearing URLs.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from edgesight.camera.frames import is_valid_frame, save_frame  # noqa: E402
from edgesight.camera.rtsp_client import RtspClient, RtspClientError  # noqa: E402
from edgesight.core.config import load_local_environment  # noqa: E402
from edgesight.core.logging import configure_logging, get_logger  # noqa: E402
from edgesight.core.redact import redact_rtsp_url  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test a single EdgeSight RTSP camera stream.")
    parser.add_argument(
        "--url-env",
        default="EDGESIGHT_RTSP_URL",
        help="Environment variable that holds the RTSP URL (default: EDGESIGHT_RTSP_URL).",
    )
    parser.add_argument("--frames", type=int, default=15, help="Number of valid frames to read.")
    parser.add_argument(
        "--save",
        default="data/samples/diagnostic.jpg",
        help="Path for a sample JPEG. Use empty string to skip saving.",
    )
    parser.add_argument("--timeout-ms", type=int, default=5000)
    return parser.parse_args()


def main() -> int:
    configure_logging("INFO")
    logger = get_logger("edgesight.diagnostic")
    load_local_environment()
    args = parse_args()

    stream_url = os.environ.get(args.url_env, "").strip()
    if not stream_url:
        logger.error(
            "Set %s to an RTSP URL before running this script. "
            "Example: rtsp://USER:PASSWORD@CAMERA_IP:554/stream1",
            args.url_env,
        )
        return 2

    logger.info("Testing stream %s", redact_rtsp_url(stream_url))
    client = RtspClient(
        stream_url,
        open_timeout_ms=args.timeout_ms,
        read_timeout_ms=args.timeout_ms,
        camera_id="diagnostic",
    )
    try:
        client.open()
    except RtspClientError as exc:
        logger.error("%s", exc)
        return 1

    valid = 0
    last_frame = None
    deadline = time.monotonic() + max(10.0, args.frames * 1.0)
    try:
        while valid < args.frames and time.monotonic() < deadline:
            frame = client.read()
            if is_valid_frame(frame):
                valid += 1
                last_frame = frame
            else:
                time.sleep(0.05)
    finally:
        client.release()

    if valid == 0 or last_frame is None:
        logger.error("Opened the stream but did not receive a valid frame.")
        return 1

    height, width = last_frame.shape[:2]
    logger.info("Read %s valid frames (%sx%s)", valid, width, height)
    if args.save:
        save_frame(last_frame, Path(args.save))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
