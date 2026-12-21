# Setup

## Confirm the Raspberry Pi OS image

On the Pi:

```bash
grep -E '^(PRETTY_NAME|VERSION_CODENAME)=' /etc/os-release
dpkg --print-architecture
python3 --version
uname -m
```

Expected results for a current install:

- Architecture `arm64` / `aarch64`
- Raspberry Pi OS Trixie: Python 3.13
- Raspberry Pi OS Bookworm (Legacy): Python 3.11

EdgeSight requires Python `>=3.11,<3.14`. Recreate the virtual environment if the OS Python changes.

## System packages

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip ffmpeg
```

`ffmpeg` / `ffprobe` are used for stream diagnostics. OpenCV uses FFmpeg to open RTSP.

## Project install

```bash
git clone https://github.com/yuvraaz/EdgeSight.git
cd EdgeSight
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
bash scripts/check_environment.sh
```

On Raspberry Pi OS, `pip` already knows about piwheels. Prefer the distro Python inside the venv.

If you develop on a Mac, use Python 3.11 or 3.13 rather than a newer interpreter that the Pi does not ship.

## Local configuration

```bash
cp config/cameras.example.yaml config/cameras.yaml
cp .env.example .env
```

Edit `.env` and set `TAPO_C200_RTSP_URL` and `TAPO_C100_RTSP_URL`. You can also put those two variables in `config/secrets.env`. Both files are gitignored.

Start with no cameras if you only want the API:

```bash
source .venv/bin/activate
edgesight
curl http://127.0.0.1:8080/health
```

The process logs a warning when no RTSP URL is configured.

## Run on the development computer

```bash
source .venv/bin/activate
python scripts/test_camera_stream.py --url-env TAPO_C200_RTSP_URL
edgesight
```

The computer must be on the same LAN as the cameras.

## Run on Raspberry Pi

Use the same virtualenv commands. Bind the API with `EDGESIGHT_HOST=0.0.0.0` if another machine on the LAN should call `/health`. Keep RTSP on the trusted local network.

Sample frames are written to `data/samples/` when a camera produces its first valid frame.

## systemd template

The unit file is `deployment/systemd/edgesight.service`. It assumes:

- install path `/opt/edgesight`
- unprivileged user `edgesight`
- virtualenv at `/opt/edgesight/.venv`
- optional environment files `/opt/edgesight/.env` and `/opt/edgesight/config/secrets.env`

Documented install steps, to run yourself when ready:

```bash
sudo useradd --system --home /opt/edgesight --shell /usr/sbin/nologin edgesight
sudo mkdir -p /opt/edgesight
sudo cp deployment/systemd/edgesight.service /etc/systemd/system/edgesight.service
sudo systemctl daemon-reload
sudo systemctl enable --now edgesight
```

Do not enable the service until the application, venv, and camera secrets are in place. This project does not run those commands automatically.

## Tests

```bash
source .venv/bin/activate
ruff check src tests scripts
pytest
```

Live RTSP:

```bash
EDGESIGHT_RTSP_URL="$TAPO_C200_RTSP_URL" pytest -m integration
```

CI should run `pytest` without camera credentials. The integration marker is excluded by default.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `python3 -m venv` fails | Install `python3-venv`. |
| `pip` refuses to install system-wide | Use the project `.venv`. Raspberry Pi OS marks the system interpreter as externally managed. |
| OpenCV cannot open the stream | Confirm FFmpeg is installed, the camera account exists, and TCP port 554 is reachable. |
| `/health` shows `unconfigured` | The YAML `stream_url_env` name is missing from the environment. |
| `/health` shows `disconnected` | The worker is retrying. Read the JSON logs; URLs are redacted. |
| Service starts then exits | Run `edgesight` in the foreground and fix the configuration error printed at startup. |
