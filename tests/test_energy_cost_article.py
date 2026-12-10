"""Public editorial content and browser-only cost assumptions, never billing prices."""
from io import BytesIO
import json
from threading import Thread
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
from PIL import Image
from playwright.sync_api import expect, sync_playwright
import pytest
from werkzeug.serving import make_server

from grid_monitor.services.articles import ARTICLES, featured_article, get_article, search_articles

SLUG = "hidden-cost-of-unreliable-electricity-nigeria"
PATH = "/articles/" + SLUG
IMAGE = "/static/images/articles/" + SLUG
EXPECTED = {"energy": "2,600", "diesel": "\u20a61,677,000", "grid": "\u20a6481,000",
            "monthly": "\u20a61,196,000", "annual": "\u20a614,352,000"}


def test_public_article_metadata_and_editorial_provenance(client, app):
    app.config.update(ACCOUNTS_ENABLED=True, SUBSCRIPTIONS_ENABLED=True, PREMIUM_GATING_ENABLED=True)
    response = client.get(PATH)
    assert response.status_code == 200
    page = BeautifulSoup(response.data, "html.parser")
    article = get_article(SLUG)
    assert article["category"] == "Data Analysis"
    assert article["author"] == "Nigeria Power Data Team"
    assert article["published_at"] == article["updated_at"] == "2026-12-10"
    assert featured_article()["slug"] == SLUG
    assert len([a for a in ARTICLES if a.get("featured")]) == 1
    assert len([a for a in ARTICLES if a["slug"] != SLUG]) == 10
    canonical = app.config["APP_BASE_URL"].rstrip("/") + PATH
    assert page.select_one('link[rel="canonical"]')["href"] == canonical
    assert page.select_one('meta[name="robots"]')["content"] == "index, follow"
    assert len(page.select('script[type="application/ld+json"]')) == 1
    graph = json.loads(page.select_one('script[type="application/ld+json"]').string)["@graph"]
    node = next(n for n in graph if n["@type"] == "Article")
    assert node["isAccessibleForFree"] is True
    assert node["author"]["name"] == article["author"]
    assert not any(n["@type"] == "ScholarlyArticle" for n in graph)
    assert any(n["@type"] == "BreadcrumbList" for n in graph)
    social = app.config["APP_BASE_URL"].rstrip("/") + IMAGE + "-social.png"
    for selector in ('meta[property="og:image"]', 'meta[name="twitter:image"]'):
        assert len(page.select(selector)) == 1
        assert page.select_one(selector)["content"] == social
    assert social in json.dumps(node["image"])
    assert any("7%20Dec%202026.pdf#page=43" in ref["url"] for ref in node["citation"])
    for phrase in ("rather than an official Energy Commission", "midpoint", "not a forecast",
                   "model-based benchmarks", "nearest kobo", "Jirow Technologies Limited"):
        assert phrase in page.get_text()
    assert page.select_one('#cost-load')["value"] == "25"
    assert page.select_one('#cost-hours')["value"] == "4"
    assert len(page.select('#electricity-cost-comparison tbody tr')) == 7
    assert "25 \u00d7 4 \u00d7 26 = 2,600 kWh" in page.get_text()
    assert "approximately 3.5 times" in page.get_text()
    assert "20 kW" not in page.get_text()
    assert page.select_one('#reliable-electricity-economy a[href="/contact"]')
    assert page.select_one('a[href="/methodology"]')
    assert page.select_one('a[href="/data-sources"]')
    assert page.select_one('[data-electricity-cost]')["data-clarity-mask"] == "true"
    assert not page.select('[data-electricity-cost] form, [data-electricity-cost] input[name]')
    for key, value in EXPECTED.items():
        assert page.select_one(f'[data-cost-result="{key}"]').get_text() == value
    # No ad-serving credentials or scripts are introduced; existing analytics remain.
    assert "G-DT9LWGETK7" in str(page) and "xg7x92w5gh" in str(page)
    assert "adsbygoogle" not in str(page) and "ca-pub-" not in str(page)
    assert len(page.select(".ad-placement")) == 3
    assert not page.select("#electricity-cost-calculator .ad-placement")


def test_discovery_assets_and_cache(client, app):
    assert SLUG in {a["slug"] for a in search_articles(query="electricity cost")["articles"]}
    assert SLUG in {a["slug"] for a in search_articles(category="Data Analysis")["articles"]}
    for query in ("lubricants", "Feeder-reported", "internal electrical faults"):
        assert SLUG in {a["slug"] for a in search_articles(query=query)["articles"]}
    assert PATH in client.get("/articles").get_data(as_text=True)
    urls = [node.text for node in ET.fromstring(client.get("/sitemap.xml").data).findall("{*}url/{*}loc")]
    canonical = app.config["APP_BASE_URL"].rstrip("/") + PATH
    assert urls.count(canonical) == 1
    robots = RobotFileParser()
    robots.parse(client.get("/robots.txt").get_data(as_text=True).splitlines())
    for agent in ("Googlebot", "Bingbot", "Mediapartners-Google"):
        assert robots.can_fetch(agent, canonical)
    for suffix, dimensions in ((".webp", (1280, 720)), ("-640.webp", (640, 360)), ("-social.png", (1200, 630))):
        response = client.get(IMAGE + suffix)
        assert response.status_code == 200
        assert "max-age=31536000" in response.headers["Cache-Control"]
        assert len(response.data) < 200000
        with Image.open(BytesIO(response.data)) as image:
            assert image.size == dimensions and image.mode in {"RGB", "P"}
    source = client.get(IMAGE + ".svg")
    assert source.status_code == 200
    assert ET.fromstring(source.data).attrib["viewBox"] == "0 0 1280 720"
    other = client.get("/articles/reading-nigeria-power-data-dashboard").get_data(as_text=True)
    assert "electricity-cost.js" not in other and "electricity-cost.css" not in other


@pytest.fixture()
def cost_browser(app, tmp_path):
    server = make_server("127.0.0.1", 0, app, threaded=True)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    base = f"http://127.0.0.1:{server.server_port}"
    errors, network = [], []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(service_workers="block")
            def route(request_route):
                if urlsplit(request_route.request.url).netloc == urlsplit(base).netloc:
                    request_route.continue_()
                elif request_route.request.resource_type == "image":
                    request_route.fulfill(content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720"/>')
                else:
                    request_route.fulfill(content_type="application/javascript", body="")
            context.route("**/*", route)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
            page.on("request", lambda request: network.append(request.url)
                    if request.resource_type in {"fetch", "xhr", "ping", "websocket"} else None)
            page.add_init_script("""window.costShifts = [];
                new PerformanceObserver(list => list.getEntries().forEach(e => {
                    if (!e.hadRecentInput) window.costShifts.push(e.value);
                })).observe({type: 'layout-shift', buffered: true});""")
            page.goto(base + PATH, wait_until="networkidle")
            yield page, base, network, tmp_path
            assert errors == [], errors
            browser.close()
    finally:
        server.shutdown()
        worker.join(timeout=5)


def results(page, expected=EXPECTED):
    for key, value in expected.items():
        expect(page.locator(f'[data-cost-result="{key}"]')).to_have_text(value)


def test_acceptance_values_privacy_and_reactivity(cost_browser):
    page, base, network, _ = cost_browser
    results(page)
    expect(page.locator("#cost-load")).to_have_value("25")
    expect(page.locator("#cost-hours")).to_have_value("4")
    before = page.evaluate("({url: location.href, storage: JSON.stringify(localStorage), layer: (window.dataLayer || []).length})")
    network.clear()
    page.locator("#cost-hours").fill("0")
    results(page, {"energy": "0", "diesel": "\u20a60", "grid": "\u20a60", "monthly": "\u20a60", "annual": "\u20a60"})
    page.get_by_role("button", name="Reset example").click()
    results(page)
    expect(page.locator("#cost-load")).to_have_value("25")
    expect(page.locator("#cost-hours")).to_have_value("4")
    page.locator("#cost-diesel").fill("100")
    results(page, {"energy": "2,600", "diesel": "\u20a6260,000", "grid": "\u20a6481,000",
                   "monthly": "-\u20a6221,000", "annual": "-\u20a62,652,000"})
    assert page.evaluate("({url: location.href, storage: JSON.stringify(localStorage), layer: (window.dataLayer || []).length})") == before
    assert network == []
    page.reload(wait_until="networkidle")
    results(page)  # No saved business assumptions.


def test_comparison_and_copy_are_local_and_explicit(cost_browser):
    page, _, network, _ = cost_browser
    page.evaluate("""() => {
        window.copiedEstimates = [];
        Object.defineProperty(navigator, 'clipboard', {configurable: true,
            value: {writeText: async text => window.copiedEstimates.push(text)}});
    }""")
    assert page.evaluate("window.copiedEstimates") == []
    network.clear()
    copy = page.get_by_role("button", name="Copy estimate")
    copy.click()
    expect(page.locator('[data-copy-status]')).to_have_text("Estimate copied.")
    estimate = page.evaluate("window.copiedEstimates[0]")
    for value in EXPECTED.values():
        assert value in estimate
    assert "25 kW" in estimate and "4 hours/day" in estimate and "26 days/month" in estimate
    assert "unchanged operating conditions" in estimate and "model-based Ministry benchmarks" in estimate
    assert network == []
    def widths():
        return page.locator('[data-cost-bar]').evaluate_all("nodes => nodes.map(n => parseFloat(n.style.width))")
    assert widths() == pytest.approx([100, 185 / 645 * 100], abs=0.0001)
    page.locator("#cost-diesel").fill("0")
    assert widths() == [0, 100]
    page.locator("#cost-grid").fill("0")
    assert widths() == [0, 0]
    page.locator("#cost-load").fill("")
    expect(copy).to_be_disabled()
    assert widths() == [0, 0]
    page.get_by_role("button", name="Reset example").click()
    expect(copy).to_be_enabled()
    assert widths() == pytest.approx([100, 185 / 645 * 100], abs=0.0001)


def test_clipboard_denied_fallback_and_stale_estimate_handling(cost_browser):
    page, _, network, _ = cost_browser
    page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {configurable: true,
        value: {writeText: async () => {throw new Error('Permission denied')}}})""")
    network.clear()
    page.get_by_role("button", name="Copy estimate").click()
    expect(page.locator("[data-copy-fallback]")).to_be_visible()
    assert EXPECTED["annual"] in page.locator("#cost-copy-text").input_value()
    expect(page.locator("#cost-copy-text")).to_have_attribute("readonly", "")
    page.locator("#cost-hours").fill("0")
    expect(page.locator("[data-copy-fallback]")).to_be_hidden()
    expect(page.locator("#cost-copy-text")).to_have_value("")
    page.evaluate("() => { navigator.clipboard.writeText = () => new Promise(resolve => window.finishCopy = resolve); }")
    page.get_by_role("button", name="Copy estimate").click()
    page.locator("#cost-hours").fill("4")
    page.evaluate("window.finishCopy()")
    expect(page.locator("[data-copy-status]")).to_be_empty()
    results(page)
    assert network == []


@pytest.mark.parametrize("field,value", [("hours", "25"), ("hours", "-1"), ("hours", "1.1"),
                                      ("days", "32"), ("days", "1.5"), ("load", ""),
                                      ("load", "1000000"), ("diesel", "10001"), ("grid", "-10")])
def test_invalid_values_are_not_silently_clamped(cost_browser, field, value):
    page, _, _, _ = cost_browser
    page.locator("#cost-" + field).fill(value)
    expect(page.locator("#cost-" + field)).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#cost-error")).not_to_be_empty()
    for output in page.locator("[data-cost-result]").all():
        expect(output).to_have_text("\u2014")
    page.get_by_role("button", name="Reset example").click()
    results(page)


def test_decimal_rounding_and_numeric_extremes(cost_browser):
    page, _, _, _ = cost_browser
    for field, value in {"load": "1.2", "hours": "0.25", "days": "3", "diesel": "645.25", "grid": "185.75"}.items():
        page.locator("#cost-" + field).fill(value)
    results(page, {"energy": "0.9", "diesel": "\u20a6580.73", "grid": "\u20a6167.18",
                   "monthly": "\u20a6413.55", "annual": "\u20a64,962.6"})
    for field, value in {"load": "100000", "hours": "24", "days": "31", "diesel": "10000", "grid": "0"}.items():
        page.locator("#cost-" + field).fill(value)
    expect(page.locator('[data-cost-result="annual"]')).to_have_text("\u20a68,928,000,000,000")
    for width in (768, 390, 320):
        page.set_viewport_size({"width": width, "height": 1000})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), width
        for value in page.locator(".cost-results dd").all():
            assert value.evaluate("(node) => node.scrollWidth <= node.clientWidth + 1"), width
    page.locator("#cost-load").evaluate("(input) => {input.value = '1e309'; input.dispatchEvent(new Event('input'));}")
    expect(page.locator("#cost-load")).to_have_attribute("aria-invalid", "true")


def test_responsive_layout_and_stable_results(cost_browser):
    page, _, _, tmp_path = cost_browser
    for width in (1440, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 1000})
        root = page.locator("[data-electricity-cost]")
        root.scroll_into_view_if_needed()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), width
        assert page.locator(".article-feature-image img").evaluate("(img) => img.complete && img.naturalWidth > 0")
        for field in page.locator("[data-cost-input]").all():
            assert field.is_enabled()
            assert page.locator(f'label[for="{field.get_attribute("id")}"]').count() == 1
        before = page.locator(".cost-results").bounding_box()
        page.locator("#cost-hours").fill("0")
        after = page.locator(".cost-results").bounding_box()
        assert before["width"] == after["width"] and before["height"] == after["height"]
        page.get_by_role("button", name="Reset example").click()
        page.evaluate("document.documentElement.dataset.theme = 'dark'")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.evaluate("document.documentElement.dataset.theme = 'light'")
        root.screenshot(path=str(tmp_path / f"cost-{width}.png"))
    assert page.evaluate("window.costShifts.reduce((sum, value) => sum + value, 0)") < 0.1


def test_featured_article_and_listing_remain_responsive(cost_browser):
    page, base, _, tmp_path = cost_browser
    for width in (1440, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 1000})
        page.goto(base + "/articles", wait_until="networkidle")
        featured = page.locator(".article-featured-card")
        expect(featured.locator("h2 a")).to_have_attribute("href", PATH)
        media = featured.locator(".article-featured-media").bounding_box()
        copy = featured.locator(".article-featured-copy").bounding_box()
        assert copy["x"] >= media["x"] + media["width"] - 1 or copy["y"] >= media["y"] + media["height"] - 1
        assert featured.locator("img").evaluate("(img) => img.complete && img.naturalWidth > 0")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), width
        for card in page.locator(".article-card").all():
            image = card.locator(".article-card-media").bounding_box()
            title = card.locator("h3").bounding_box()
            assert title["y"] >= image["y"] + image["height"] - 1
            expect(card.locator("img")).to_have_attribute("loading", "lazy")
        featured.screenshot(path=str(tmp_path / f"featured-{width}.png"))
    page.get_by_role("navigation", name="Articles pagination").get_by_role("link", name="Next").click()
    page.wait_for_url("**/articles?page=2")
    assert page.locator(".article-card").count() > 0
    page.locator("#article-search").fill("electricity cost")
    page.locator(".article-search-form").get_by_role("button", name="Search", exact=True).click()
    page.wait_for_url("**/articles?q=**")
    assert page.locator(f'.article-card a[href="{PATH}"]').count() == 1


def test_no_javascript_example_remains_readable(app):
    from flask import render_template
    # Server-rendered output has a disabled fieldset and a complete worked example.
    with app.test_request_context(PATH):
        markup = render_template("partials/electricity_cost_calculator.html")
    page = BeautifulSoup(markup, "html.parser")
    assert page.fieldset.has_attr("disabled")
    assert page.noscript is not None
    for key, value in EXPECTED.items():
        assert page.select_one(f'[data-cost-result="{key}"]').get_text() == value
