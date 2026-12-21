"""EdgeSight process entry point."""

from __future__ import annotations

import uvicorn

from edgesight.api.app import create_app
from edgesight.core.config import AppSettings, ConfigError, load_runtime_config
from edgesight.core.logging import configure_logging, get_logger


def main() -> None:
    configure_logging("INFO")
    logger = get_logger(__name__)
    try:
        runtime = load_runtime_config(AppSettings())
    except ConfigError as exc:
        logger.error("Invalid EdgeSight configuration: %s", exc)
        raise SystemExit(2) from exc

    configure_logging(runtime.settings.log_level)
    app = create_app(runtime)
    uvicorn.run(
        app,
        host=runtime.settings.host,
        port=runtime.settings.port,
        log_level=runtime.settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
