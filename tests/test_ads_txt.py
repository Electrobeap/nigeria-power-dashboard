"""Public authorised-seller discovery, without ad serving or account access."""
from pathlib import Path
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
import pytest


PUBLISHER_ENTRY = "google.com, pub-1320524776998230, DIRECT, f08c47fec0942fa0"


def test_homepage_serves_one_adsense_verification_tag_without_ad_scripts(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 200
    page = BeautifulSoup(response.data, "html.parser")
    tags = page.select('meta[name="google-adsense-account"]')
    assert len(tags) == 1
    assert tags[0].parent is page.head
    assert tags[0]["content"] == "ca-pub-1320524776998230"
    assert "adsbygoogle" not in response.get_data(as_text=True)


@pytest.mark.parametrize("gating_enabled", [False, True])
def test_ads_txt_is_public_plain_text(client, app, gating_enabled):
    app.config.update(
        ACCOUNTS_ENABLED=gating_enabled,
        SUBSCRIPTIONS_ENABLED=gating_enabled,
        PREMIUM_GATING_ENABLED=gating_enabled,
    )
    response = client.get("/ads.txt", follow_redirects=False)
    assert response.status_code == 200
    assert response.content_type == "text/plain; charset=utf-8"
    assert "Location" not in response.headers
    assert "Set-Cookie" not in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "public" in response.headers["Cache-Control"]
    source = (Path(app.static_folder) / "ads.txt").read_bytes()
    assert response.data == source
    assert not source.startswith(b"\xef\xbb\xbf")
    lines = source.decode("utf-8").splitlines()
    assert lines.count(PUBLISHER_ENTRY) == 1
    assert source.endswith(b"\n")
    head = client.head("/ads.txt")
    assert head.status_code == 200
    assert head.content_type == response.content_type
    assert head.data == b""
    assert int(head.headers["Content-Length"]) == len(source)


def test_ads_txt_serves_all_entries_without_rewriting(client, app, monkeypatch, tmp_path):
    # Example-only fixture: future reviewed sellers/comments must not be stripped.
    body = PUBLISHER_ENTRY + "\n# Additional authorised seller\nexample.com, test-seller, DIRECT\n"
    (tmp_path / "ads.txt").write_text(body, encoding="utf-8", newline="\n")
    monkeypatch.setattr(app, "static_folder", str(tmp_path))
    assert client.get("/ads.txt").get_data(as_text=True) == body


def test_ads_txt_does_not_shadow_indexnow_or_change_crawl_rules(client, app):
    key = app.config["INDEXNOW_KEY"]
    response = client.get(f"/{key}.txt")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == key
    assert client.get("/not-an-indexnow-key.txt").status_code == 404
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    robots = RobotFileParser()
    robots.parse(response.get_data(as_text=True).splitlines())
    for agent in ("Googlebot", "Mediapartners-Google", "AdsBot-Google", "Bingbot", "*"):
        for path in ("/", "/ads.txt"):
            assert robots.can_fetch(agent, app.config["APP_BASE_URL"].rstrip("/") + path)


@pytest.mark.parametrize("path", ["/about", "/pricing", "/articles/hidden-cost-of-unreliable-electricity-nigeria"])
def test_verification_does_not_inject_advertising_into_pages(client, path):
    response = client.get(path)
    assert response.status_code == 200
    page = BeautifulSoup(response.data, "html.parser")
    assert not page.select('script[src*="adsbygoogle"], meta[name="google-adsense-account"]')
    assert "pub-1320524776998230" not in response.get_data(as_text=True)
    assert "adsbygoogle" not in response.get_data(as_text=True)
