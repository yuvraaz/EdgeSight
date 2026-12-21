import logging

from edgesight.core.logging import RedactingJsonFormatter


def test_log_formatter_redacts_rtsp_credentials() -> None:
    formatter = RedactingJsonFormatter()
    record = logging.LogRecord(
        name="edgesight",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="opening rtsp://admin:hunter2@192.168.0.9:554/stream1",
        args=(),
        exc_info=None,
    )
    rendered = formatter.format(record)
    assert "hunter2" not in rendered
    assert "admin" not in rendered
    assert "***:***" in rendered
