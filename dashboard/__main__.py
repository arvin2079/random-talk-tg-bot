import uvicorn

from bot.config import DashboardConfig
from bot.logging_setup import setup_logging
from dashboard.app import create_app


def main() -> None:
    config = DashboardConfig()
    setup_logging(config.log_level, config.secrets())
    uvicorn.run(
        create_app(config),
        host="0.0.0.0",  # inside the container; docker publishes it on 127.0.0.1 only
        port=8080,
        proxy_headers=False,  # client IP handling is explicit (DASHBOARD_TRUST_PROXY)
        server_header=False,
        date_header=False,
        log_config=None,
    )


if __name__ == "__main__":
    main()
