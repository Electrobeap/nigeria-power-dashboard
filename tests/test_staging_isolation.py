"""Staging excludes crawlers and production telemetry; production defaults do not change."""
from bs4 import BeautifulSoup
import pytest

from grid_monitor import create_app
from grid_monitor.extensions import db
from grid_monitor.services.indexnow import submit_indexnow_urls
from grid_monitor.services.state_intelligence import list_regions, list_states
from tests.conftest import TestConfig


@pytest.fixture(params=["deployment", "billing"])
def staging_app(request, monkeypatch):
    config = type("StagingConfig", (TestConfig,), {
        "APP_BASE_URL": "https://ndp-staging.onrender.com",
        "DEPLOYMENT_ENVIRONMENT": "staging" if request.param == "deployment" else "production",
        "BILLING_ENVIRONMENT": "staging" if request.param == "billing" else "disabled",
        "INDEXNOW_ENABLED": True, "INDEXNOW_AUTO_NOTIFY_ENABLED": True,
    })
    monkeypatch.setattr("grid_monitor.start_indexnow_startup_notification", lambda app: pytest.fail("Staging IndexNow started"))
    app = create_app(config)
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_staging_pages_and_responses_exclude_indexing_and_telemetry(staging_app):
    client = staging_app.test_client()
    paths = ["/", "/articles", "/articles/hidden-cost-of-unreliable-electricity-nigeria",
             "/research", "/pricing", "/about", "/methodology", "/states"]
    paths += [state["url"] for state in list_states()] + [region["url"] for region in list_regions()]
    for path in paths:
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
        assert response.headers["Cache-Control"] == "private, no-store"
        page = BeautifulSoup(response.data, "html.parser")
        assert len(page.select('meta[name="robots"]')) == 1
        assert page.select_one('meta[name="robots"]')["content"] == "noindex, nofollow"
        for tracking in ("G-DT9LWGETK7", "xg7x92w5gh", "googletagmanager.com/gtag", "clarity.ms/tag"):
            assert tracking not in response.get_data(as_text=True)
    for path, code in (("/static/js/accounts.js", 200), ("/not-a-real-page", 404), ("/sitemap.xml", 404)):
        response = client.get(path)
        assert response.status_code == code
        assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
    assert client.get("/robots.txt").get_data(as_text=True) == "User-agent: *\nDisallow: /\n"
    with staging_app.app_context():
        assert submit_indexnow_urls()["reason"] == "indexnow_disabled"
    assert not staging_app.config["LIVE_BILLING_ENABLED"]
    assert not staging_app.config["USD_CHECKOUT_ENABLED"]
    assert staging_app.config["PRO_PREVIEW_ENABLED"]


def test_production_seo_analytics_and_defaults_are_unchanged(client, app):
    assert app.config["IS_STAGING"] is False
    response = client.get("/articles")
    assert response.status_code == 200 and "X-Robots-Tag" not in response.headers
    assert b"G-DT9LWGETK7" in response.data and b"xg7x92w5gh" in response.data
    page = BeautifulSoup(response.data, "html.parser")
    assert page.select_one('meta[name="robots"]')["content"] == "index, follow"
    assert client.get("/sitemap.xml").status_code == 200
    assert "Sitemap:" in client.get("/robots.txt").get_data(as_text=True)
    assert app.config["AUTH_EMAIL_BACKEND"] == "smtp"
    assert not app.config["PAYSTACK_WEBHOOK_ALLOW_LEGACY"]
    assert not app.config["PAYSTACK_TEST_CHECKOUT_ENABLED"]
