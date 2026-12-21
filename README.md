# EdgeSight

EdgeSight is a Raspberry Pi service that reads RTSP video from network IP cameras. This milestone covers project setup, configuration, multi-camera RTSP capture, a health endpoint, and local diagnostics.

AI inference, object detection, cloud services, and a mobile app are out of scope for this version.

## Hardware

- Raspberry Pi 5 (ARM64)
- TP-Link Tapo C200
- TP-Link Tapo C100

Treat the cameras as network video sources. Confirm RTSP support and stream paths on the exact model and firmware before relying on a URL.

## Target software

| Component | Target |
| --- | --- |
| OS | Raspberry Pi OS 64-bit. Current images are Trixie (Debian 13, Python 3.13). Bookworm remains available as Legacy (Debian 12, Python 3.11). |
| Python | `>=3.11,<3.14` |
| Video | OpenCV headless + FFmpeg |
| API | FastAPI |
| Config | Pydantic Settings + YAML |
| Tests | Pytest |

The development machine used to create this project was macOS ARM with Python 3.13 available. Do not use a newer interpreter than the Pi image provides.

## Quick start

```bash
cd clients/EdgeAI/edge-sight   # or the cloned EdgeSight repository root
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

cp config/cameras.example.yaml config/cameras.yaml
cp .env.example .env
# Edit .env with camera-account credentials. Never commit .env.

bash scripts/check_environment.sh
python scripts/test_camera_stream.py --url-env TAPO_C200_RTSP_URL
edgesight
```

Then open `http://127.0.0.1:8080/health`.

EdgeSight starts even when no camera URL is configured. The process logs a warning and `/health` reports the cameras as unconfigured.

## Configuration

Camera inventory lives in YAML. Secrets live in environment variables or a local ignored file.

```yaml
cameras:
  - id: camera_01
    name: Tapo C200
    enabled: true
    stream_url_env: TAPO_C200_RTSP_URL
    target_fps: 5
```

`TAPO_C200_RTSP_URL` should look like:

```text
rtsp://CAMERA_USER:CAMERA_PASSWORD@CAMERA_IP:554/stream1
```

URL-encode special characters in the username or password. EdgeSight never logs the raw RTSP URL and never returns it from `/health`.

See:

- [docs/SETUP.md](docs/SETUP.md)
- [docs/CAMERA_CONFIGURATION.md](docs/CAMERA_CONFIGURATION.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Tests

```bash
source .venv/bin/activate
ruff check src tests scripts
pytest
```

The live camera test is excluded by default:

```bash
EDGESIGHT_RTSP_URL="$TAPO_C200_RTSP_URL" pytest -m integration
```

## systemd

A unit template is in `deployment/systemd/edgesight.service`. Copy and enable it only after the service account, install path, and environment files exist. This repository does not enable services or run privileged commands.

## Out of scope

- ONNX / AI inference
- Person or object detection
- Detection-event storage
- MQTT, cloud backend, mobile app
- OTA updates
- Camera firmware changes or vendor-private APIs
