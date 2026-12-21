from edgesight.core.redact import redact_rtsp_url, redact_secrets


def test_redact_rtsp_url_hides_userinfo() -> None:
    redacted = redact_rtsp_url("rtsp://alice:s3cret@192.168.1.20:554/stream1")
    assert redacted == "rtsp://***:***@192.168.1.20:554/stream1"
    assert "alice" not in redacted
    assert "s3cret" not in redacted


def test_redact_secrets_in_log_line() -> None:
    message = "failed to open rtsp://cam:pw@10.0.0.8/stream2 after timeout"
    redacted = redact_secrets(message)
    assert "cam:pw" not in redacted
    assert "rtsp://***:***@10.0.0.8/stream2" in redacted
