"""Helpers that keep credential-bearing URLs out of logs and API payloads."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

_RTSP_USERINFO = re.compile(r"(rtsps?://)([^/@\s]+)@", re.IGNORECASE)


def redact_rtsp_url(url: str | None) -> str | None:
    """Return an RTSP URL with userinfo replaced, or None if no URL was given."""
    if not url:
        return url
    parts = urlsplit(url)
    if parts.scheme.lower() not in {"rtsp", "rtsps"}:
        return redact_secrets(url)
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    netloc = host
    if parts.username is not None or parts.password is not None:
        netloc = f"***:***@{host}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def redact_secrets(text: str) -> str:
    """Strip credentials from any RTSP URLs embedded in free-form text."""
    if not text:
        return text
    return _RTSP_USERINFO.sub(r"\1***:***@", text)
