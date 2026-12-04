from urllib.error import HTTPError, URLError

import pytest

from app.services import article_feeds

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Example Feed</title>
  <item><title>First</title><link>https://example.org/1</link></item>
  <item><title>Second</title><link>https://example.org/2</link></item>
</channel></rss>"""

ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Atom Source</title>
  <entry><title>Only one</title><link href="https://example.org/a" rel="alternate"/></entry>
</feed>"""


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Keep the DNS check offline; the fetch is stubbed per test."""
    monkeypatch.setattr(article_feeds, "_ensure_public_url", lambda url: None)


def _preview(client):
    return client.post(
        "/api/v1/integrations/sources/preview", json={"url": "https://example.org/feed.xml"}
    )


def test_rss_source_is_described_by_its_title(client, monkeypatch) -> None:
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: RSS)

    response = _preview(client)

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "Example Feed"
    assert body["url"] == "https://example.org/feed.xml"


def test_atom_source_is_supported(client, monkeypatch) -> None:
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: ATOM)

    body = _preview(client).json()

    assert body["source"] == "Atom Source"


def test_html_page_is_rejected_as_a_source(client, monkeypatch) -> None:
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: "<html><body>hi</body></html>")

    response = _preview(client)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "source_not_a_feed"


def test_feed_without_entries_is_rejected(client, monkeypatch) -> None:
    empty = '<?xml version="1.0"?><rss version="2.0"><channel><title>Empty</title></channel></rss>'
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: empty)

    response = _preview(client)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "source_not_a_feed"


def test_private_address_is_refused_before_fetching(client, monkeypatch) -> None:
    def block(url: str) -> None:
        raise article_feeds.BlockedSourceError("该地址指向内网或保留地址，无法抓取")

    monkeypatch.setattr(article_feeds, "_ensure_public_url", block)
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: pytest.fail("must not fetch"))

    response = _preview(client)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "source_url_not_allowed"


def test_unreachable_source_reports_a_gateway_error(client, monkeypatch) -> None:
    def fail(url: str) -> str:
        raise URLError("connection refused")

    monkeypatch.setattr(article_feeds, "_fetch_feed", fail)

    response = _preview(client)

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "source_unreachable"


def test_redirect_is_reported_with_a_specific_code(client, monkeypatch) -> None:
    def redirect(url: str) -> str:
        raise HTTPError(url, 302, "Found", {"Location": "https://example.org/final"}, None)

    monkeypatch.setattr(article_feeds, "_fetch_feed", redirect)

    response = _preview(client)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "source_redirected"


def test_dns_failure_is_treated_as_a_blocked_address(client, monkeypatch) -> None:
    def unresolved(url: str) -> None:
        raise article_feeds.BlockedSourceError("无法解析该地址的域名")

    monkeypatch.setattr(article_feeds, "_ensure_public_url", unresolved)

    response = _preview(client)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "source_url_not_allowed"
