"""Vendor/platform hints are diagnostics, not URL authorization decisions."""

from types import SimpleNamespace

import pytest

from app.extraction.page import Page
from app.extraction.variants import page_platforms
from app.fetching.oneoff import BrowserSession


@pytest.mark.parametrize(
    ("frame_url", "vendor"),
    [
        ("https://challenges.cloudflare.com/frame", "Cloudflare"),
        ("http://CHALLENGES.CLOUDFLARE.COM/frame", "Cloudflare"),
        ("https://challenges.cloudflare.com:8443/frame", "Cloudflare"),
        ("https://shop.example/cdn-cgi/challenge-platform", "Cloudflare"),
        ("https://shop.example/cdn-cgi/challenge-platform/h/g/frame", "Cloudflare"),
        ("https://challenges.cloudflare.com.evil.example/frame", None),
        ("https://evil-challenges.cloudflare.com/frame", None),
        ("https://nested.challenges.cloudflare.com/frame", None),
        ("https://challenges.cloudflare.com@evil.example/frame", None),
        ("https://evil.example/?next=https://challenges.cloudflare.com/frame", None),
        ("https://evil.example/?next=/cdn-cgi/challenge-platform/frame", None),
        ("https://evil.example/#/cdn-cgi/challenge-platform/frame", None),
        ("https://evil.example/cdn-cgi/challenge-platform-copy", None),
        ("https://evil.example/other/cdn-cgi/challenge-platform/frame", None),
        ("/cdn-cgi/challenge-platform/frame", None),
        ("//challenges.cloudflare.com/frame", None),
        ("challenges.cloudflare.com/frame", None),
        ("javascript:https://challenges.cloudflare.com/frame", None),
        ("https://challenges.cloudflare.com:invalid/frame", None),
        ("https://[challenges.cloudflare.com/frame", None),
        ("https:///cdn-cgi/challenge-platform/frame", None),
        ("", None),
    ],
)
def test_failure_vendor_uses_frame_hostname_and_path_not_url_substrings(
    frame_url, vendor
):
    session = BrowserSession("chromium")
    session.page = SimpleNamespace(frames=[SimpleNamespace(url=frame_url)])
    trace = {"cookies": [], "steps": [{"step": "http", "result": "blocked"}]}

    session._record_failure("https://shop.example/product", trace, "")

    assert session.failure_for("https://shop.example/another") == {
        "host": "shop.example",
        "url": "https://shop.example/product",
        "trace": trace,
        "vendor": vendor,
    }


@pytest.mark.parametrize(
    ("trace", "html"),
    [
        ({"cookies": ["cf_clearance"]}, ""),
        ({"cookies": ["__cf_bm"]}, ""),
        ({"cookies": []}, "<script>_cf_chl_opt = {};</script>"),
        ({"cookies": []}, '<script src="/cdn-cgi/challenge-platform/frame"></script>'),
    ],
)
def test_failure_vendor_retains_independent_cookie_and_html_hints(trace, html):
    session = BrowserSession("chromium")
    session._record_failure("https://shop.example/product", trace, html)
    assert session.failure_for("https://shop.example/another")["vendor"] == "Cloudflare"


def test_failure_record_survives_unavailable_frames_and_retains_first_failure():
    class ClosedPage:
        @property
        def frames(self):
            raise RuntimeError("page closed")

    session = BrowserSession("chromium")
    session.page = ClosedPage()
    trace = {"cookies": [], "steps": [{"step": "http", "result": "blocked"}]}
    session._record_failure("https://shop.example/product", trace, "")
    first = session.failure_for("https://shop.example/another")
    session._record_failure(
        "https://shop.example/other", {"cookies": ["cf_clearance"]}, ""
    )
    assert session.failure_for("https://shop.example/another") is first
    assert first["vendor"] is None
    assert first["url"] == "https://shop.example/product"
    assert first["trace"] == trace


@pytest.mark.parametrize(
    ("url", "html", "platforms"),
    [
        (
            "https://shop.example/products/item",
            '<script src="https://cdn.shopify.com/theme.js"></script>',
            ["shopify"],
        ),
        (
            "https://shop.example/products/item",
            "<script>window.Shopify = {};</script>",
            ["shopify"],
        ),
        # Coarse content evidence remains a hint, not a trusted CDN hostname check.
        (
            "https://shop.example/products/item",
            '<script src="https://cdn.shopify.com.evil.example/theme.js"></script>',
            ["shopify"],
        ),
        ("https://shop.example/products/item", "<p>ordinary product</p>", []),
        ("https://shop.example/catalogue", "<script>window.Shopify = {};</script>", []),
    ],
)
def test_shopify_platform_hint_still_needs_product_path_and_coarse_content(
    url, html, platforms
):
    assert page_platforms(Page(html, url)) == platforms
