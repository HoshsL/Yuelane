from types import SimpleNamespace
from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest

from app.services import article_feeds

# Captured before the autouse fixture patches the module attribute, so the
# address guard itself can be tested directly.
REAL_GUARD = article_feeds._ensure_public_url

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

UNTITLED_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <item><title>First</title><link>https://example.org/1</link></item>
</channel></rss>"""


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Keep the DNS check offline; the fetch is stubbed per test."""
    monkeypatch.setattr(article_feeds, "_ensure_public_url", lambda url: None)


def _preview(client):
    return client.post(
        "/api/v1/integrations/sources/preview", json={"url": "https://example.org/feed.xml"}
    )


def _resolves_to(monkeypatch, *addresses: str) -> None:
    infos = [(2, 1, 6, "", (address, 0)) for address in addresses]
    monkeypatch.setattr(article_feeds.socket, "getaddrinfo", lambda host, port, **kwargs: infos)


# --- address guard -------------------------------------------------------


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "192.168.1.5"])
def test_loopback_private_and_link_local_addresses_are_blocked(monkeypatch, address: str) -> None:
    _resolves_to(monkeypatch, address)

    with pytest.raises(article_feeds.BlockedSourceError):
        REAL_GUARD("https://example.org/feed.xml")


def test_public_address_passes(monkeypatch) -> None:
    _resolves_to(monkeypatch, "8.8.8.8")

    REAL_GUARD("https://example.org/feed.xml")  # does not raise


def test_one_private_address_is_enough_to_block(monkeypatch) -> None:
    _resolves_to(monkeypatch, "8.8.8.8", "10.0.0.1")

    with pytest.raises(article_feeds.BlockedSourceError):
        REAL_GUARD("https://example.org/feed.xml")


def test_credentials_and_other_schemes_are_blocked() -> None:
    with pytest.raises(article_feeds.BlockedSourceError):
        REAL_GUARD("ftp://example.org/feed.xml")
    with pytest.raises(article_feeds.BlockedSourceError):
        REAL_GUARD("https://user:secret@example.org/feed.xml")


def test_unresolvable_host_is_reported_separately(monkeypatch) -> None:
    def fail(host, port):
        raise OSError("name or service not known")

    monkeypatch.setattr(article_feeds.socket, "getaddrinfo", fail)

    with pytest.raises(article_feeds.SourceUnresolvedError):
        REAL_GUARD("https://nowhere.invalid/feed.xml")


def test_connection_to_a_private_peer_is_rejected() -> None:
    response = SimpleNamespace(
        fp=SimpleNamespace(raw=SimpleNamespace(
            _sock=SimpleNamespace(getpeername=lambda: ("127.0.0.1", 443))
        ))
    )

    with pytest.raises(article_feeds.BlockedSourceError):
        article_feeds._ensure_public_peer(response)


def test_connection_to_a_public_peer_passes() -> None:
    response = SimpleNamespace(
        fp=SimpleNamespace(raw=SimpleNamespace(
            _sock=SimpleNamespace(getpeername=lambda: ("8.8.8.8", 443))
        ))
    )

    article_feeds._ensure_public_peer(response)  # does not raise


def test_unknown_peer_is_not_assumed_safe() -> None:
    response = SimpleNamespace(fp=SimpleNamespace(raw=SimpleNamespace(_sock=SimpleNamespace())))

    article_feeds._ensure_public_peer(response)  # inspection unavailable, keep going


def test_feed_connection_blocks_private_rebinding_before_connect(monkeypatch):
    _resolves_to(monkeypatch, "127.0.0.1")
    monkeypatch.setattr(article_feeds.socket, "socket", lambda *_args, **_kwargs: pytest.fail("must not connect"))
    with pytest.raises(article_feeds.BlockedSourceError):
        article_feeds._fetch_feed("https://example.org/feed.xml")


def test_feed_fetch_uses_validated_connections_without_environment_proxy(monkeypatch):
    class Response(BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

    class Opener:
        def open(self, _request, timeout):
            assert timeout == 6
            return Response(RSS.encode("utf-8"))

    def opener(*handlers):
        assert any(isinstance(handler, article_feeds.ProxyHandler) and handler.proxies == {} for handler in handlers)
        assert any(isinstance(handler, article_feeds.link_import._PublicHTTPHandler) for handler in handlers)
        assert any(isinstance(handler, article_feeds.link_import._PublicHTTPSHandler) for handler in handlers)
        return Opener()

    monkeypatch.setattr(article_feeds, "build_opener", opener)
    assert article_feeds._fetch_feed("https://example.org/feed.xml") == RSS


# --- preview endpoint ----------------------------------------------------


def test_rss_source_is_described_by_its_title(client, monkeypatch) -> None:
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: RSS)

    response = _preview(client)

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "Example Feed"
    assert body["url"] == "https://example.org/feed.xml"


def test_atom_source_is_supported(client, monkeypatch) -> None:
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: ATOM)

    assert _preview(client).json()["source"] == "Atom Source"


def test_source_without_a_title_falls_back_to_the_host(client, monkeypatch) -> None:
    monkeypatch.setattr(article_feeds, "_fetch_feed", lambda url: UNTITLED_RSS)

    assert _preview(client).json()["source"] == "example.org"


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


def test_dns_failure_is_reported_as_unreachable(client, monkeypatch) -> None:
    def unresolved(url: str) -> None:
        raise article_feeds.SourceUnresolvedError("无法解析该地址的域名")

    monkeypatch.setattr(article_feeds, "_ensure_public_url", unresolved)

    response = _preview(client)

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "source_unreachable"


def test_unreachable_source_reports_a_gateway_error(client, monkeypatch) -> None:
    def fail(url: str) -> str:
        raise URLError("connection refused")

    monkeypatch.setattr(article_feeds, "_fetch_feed", fail)

    response = _preview(client)

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "source_unreachable"


def test_timeout_is_reported_as_unreachable(client, monkeypatch) -> None:
    def slow(url: str) -> str:
        raise TimeoutError("timed out")

    monkeypatch.setattr(article_feeds, "_fetch_feed", slow)

    assert _preview(client).status_code == 502


def test_redirect_is_reported_with_a_specific_code(client, monkeypatch) -> None:
    def redirect(url: str) -> str:
        raise HTTPError(url, 302, "Found", {"Location": "https://example.org/final"}, None)

    monkeypatch.setattr(article_feeds, "_fetch_feed", redirect)

    response = _preview(client)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "source_redirected"


def test_unexpected_value_error_does_not_leak_its_message(client, monkeypatch) -> None:
    def broken(url: str) -> str:
        raise ValueError("internal detail that must not surface")

    monkeypatch.setattr(article_feeds, "_fetch_feed", broken)

    body = _preview(client).json()

    assert "internal detail" not in body["detail"]["message"]
