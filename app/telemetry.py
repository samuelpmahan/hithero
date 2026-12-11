"""Azure Application Insights: server telemetry for the FastAPI app.

Off unless APPLICATIONINSIGHTS_CONNECTION_STRING is set (config.py). With it set,
every request (except /static files) is recorded with its status code and time,
unhandled exceptions are recorded with their traceback, outbound HTTP calls
(reCAPTCHA, Azure email) show up as dependencies, and WARNING-and-up log
records are sent as traces. The browser half (page views, users, sessions) is
the snippet in templates/base.html, driven by the same setting.

The Azure packages are imported only when the setting is present, so tests and
local runs never load them.
"""
import logging

from fastapi import FastAPI

from app.config import settings

logger = logging.getLogger(__name__)

# Static files would be most of the requests and tell us nothing.
# Comma-separated patterns. The reset-password page's URL carries the reset token,
# which must not end up in Application Insights (base.html skips that page too).
EXCLUDED_URLS = "/static/,/reset-password,/pages/reset_password.html"


def setup(app: FastAPI) -> bool:
    """Turn telemetry on for this app if a connection string is set. Returns whether it did."""
    connection_string = settings.applicationinsights_connection_string
    if not connection_string:
        return False

    from azure.monitor.opentelemetry import configure_azure_monitor
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    # The distro's own FastAPI instrumentation only reaches apps created after
    # it runs, and main.py imports FastAPI first. So it is switched off here and
    # this app is instrumented directly instead.
    configure_azure_monitor(
        connection_string=connection_string,
        instrumentation_options={"fastapi": {"enabled": False}},
    )
    FastAPIInstrumentor.instrument_app(app, excluded_urls=EXCLUDED_URLS)
    logger.info("Application Insights telemetry is on")
    return True
