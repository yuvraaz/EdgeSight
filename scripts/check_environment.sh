#!/usr/bin/env bash
# Report whether this machine can run EdgeSight. Does not install packages or change the system.
set -euo pipefail

ok=0
warn=0

pass() { printf 'OK   %s\n' "$1"; }
fail() { printf 'FAIL %s\n' "$1"; ok=1; }
note() { printf 'WARN %s\n' "$1"; warn=1; }

echo "EdgeSight environment check"
echo "---------------------------"

if [[ -f /etc/os-release ]]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  echo "OS: ${PRETTY_NAME:-unknown}"
  echo "Codename: ${VERSION_CODENAME:-unknown}"
else
  echo "OS: $(uname -s) $(uname -r)"
fi

arch="$(uname -m)"
echo "Architecture: ${arch}"
if [[ "${arch}" != "aarch64" && "${arch}" != "arm64" && "${arch}" != "x86_64" ]]; then
  note "Unexpected architecture ${arch}. Raspberry Pi 5 should report aarch64."
fi

python_bin=""
if [[ -x .venv/bin/python ]]; then
  python_bin=".venv/bin/python"
elif command -v python3.13 >/dev/null 2>&1; then
  python_bin="$(command -v python3.13)"
elif command -v python3.11 >/dev/null 2>&1; then
  python_bin="$(command -v python3.11)"
elif command -v python3 >/dev/null 2>&1; then
  python_bin="$(command -v python3)"
fi

if [[ -n "${python_bin}" ]]; then
  py_version="$("${python_bin}" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')"
  echo "python: ${py_version} (${python_bin})"
  "${python_bin}" - <<'PY' || fail "Python 3.11 or 3.13 is required (Raspberry Pi OS Bookworm/Trixie)."
import sys
major, minor = sys.version_info[:2]
sys.exit(0 if (major, minor) >= (3, 11) and (major, minor) < (3, 14) else 1)
PY
else
  fail "python3 is not installed."
fi

if command -v ffmpeg >/dev/null 2>&1; then
  pass "ffmpeg: $(ffmpeg -version | head -n 1)"
else
  fail "ffmpeg is not installed. Install it with: sudo apt install ffmpeg"
fi

if command -v ffprobe >/dev/null 2>&1; then
  pass "ffprobe is available"
else
  note "ffprobe is not installed. It is useful for RTSP diagnostics."
fi

if [[ -n "${python_bin}" ]] && "${python_bin}" -c "import cv2, numpy, fastapi, pydantic, yaml" >/dev/null 2>&1; then
  pass "Python packages import"
else
  note "Project Python packages are not importable. Activate .venv and install with pip install -e \".[dev]\"."
fi

if [[ -f config/cameras.yaml ]]; then
  pass "config/cameras.yaml is present"
else
  note "config/cameras.yaml is missing. Copy config/cameras.example.yaml before streaming."
fi

if [[ -f .env || -f config/secrets.env ]]; then
  pass "A local secrets file is present"
else
  note "No .env or config/secrets.env found. Camera URLs must come from the environment."
fi

echo "---------------------------"
if [[ "${ok}" -ne 0 ]]; then
  echo "Environment check failed."
  exit 1
fi
if [[ "${warn}" -ne 0 ]]; then
  echo "Environment check completed with warnings."
  exit 0
fi
echo "Environment check passed."
