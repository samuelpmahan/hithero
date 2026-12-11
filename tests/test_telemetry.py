"""Application Insights: off unless APPLICATIONINSIGHTS_CONNECTION_STRING is set.

Tests and laptops never set it, so nothing here may need Azure; with it set,
the browser snippet appears on every page and the server is instrumented."""
import sys
import types

from fastapi import FastAPI

from app import telemetry
from app.config import settings
from app.routers import pages

CONNECTION_STRING = "InstrumentationKey=00000000-0000-0000-0000-000000000000;IngestionEndpoint=https://test.invalid/"


def _about_page(connection_string) -> str:
    template = pages.templates.get_template("pages/about.html")
    return template.render(user=None, nav_links=pages.NAV_LINKS, appinsights_connection_string=connection_string)


def test_snippet_is_left_out_when_unset():
    assert settings.applicationinsights_connection_string is None
    assert pages.templates.env.globals["appinsights_connection_string"] is None
    assert "ApplicationInsights" not in _about_page(None)


def test_snippet_carries_the_connection_string_when_set():
    html = _about_page(CONNECTION_STRING)
    assert "js.monitor.azure.com/scripts/b/ai.3.gbl.min.js" in html
    assert f'connectionString: "{CONNECTION_STRING}"' in html
    assert "trackPageView()" in html


def test_server_telemetry_is_off_when_unset():
    assert telemetry.setup(FastAPI()) is False
    assert "azure.monitor.opentelemetry" not in sys.modules


def test_server_telemetry_instruments_the_app_when_set(monkeypatch):
    calls = {}
    fake_distro = types.ModuleType("azure.monitor.opentelemetry")
    fake_distro.configure_azure_monitor = lambda **kwargs: calls.setdefault("configure", kwargs)
    monkeypatch.setitem(sys.modules, "azure.monitor.opentelemetry", fake_distro)
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    monkeypatch.setattr(FastAPIInstrumentor, "instrument_app",
                        staticmethod(lambda app, **kwargs: calls.setdefault("instrument", (app, kwargs))))
    monkeypatch.setattr(settings, "applicationinsights_connection_string", CONNECTION_STRING)

    app = FastAPI()
    assert telemetry.setup(app) is True
    assert calls["configure"]["connection_string"] == CONNECTION_STRING
    assert calls["configure"]["instrumentation_options"] == {"fastapi": {"enabled": False}}
    assert calls["instrument"] == (app, {"excluded_urls": "/static/,/reset-password,/pages/reset_password.html"})
