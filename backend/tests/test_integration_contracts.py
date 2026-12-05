"""External routes expose their contracts without using a provider."""

import socket
from types import SimpleNamespace
from urllib.request import HTTPSHandler

import pytest
from sqlalchemy.exc import IntegrityError

from app.api.v1 import labs
from app.api.v1 import integrations
from app.algorithms import syntax
from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.services import link_import
from app.services.accounts import create_account
from app.services.link_import import (
    ImportedArticle,
    LinkImportError,
    _connect_public_socket,
    _validate_public_url,
    fetch_and_extract,
)

PASSWORD = "link-import-test-passphrase"


def test_context_explanation_requires_provider(client, monkeypatch):
    class Unconfigured:
        configured = False

    monkeypatch.setattr(integrations, "get_ai_provider", lambda *_: Unconfigured())
    response = client.post("/api/v1/integrations/ai/context-explanation", json={
        "surface": "bank", "sentence": "The river flooded the bank."
    })
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "context_provider_unavailable"


def test_context_explanation_uses_provider_and_validates_output(client, monkeypatch):
    class Provider:
        configured = True
        identity = "ai:test"

        def generate_json(self, instructions, payload):
            assert payload["surface"] == "bank"
            return {"gloss": "河岸", "explanation": "指河边的土地。", "example": None}

    monkeypatch.setattr(integrations, "get_ai_provider", lambda *_: Provider())
    response = client.post("/api/v1/integrations/ai/context-explanation", json={
        "surface": "bank", "sentence": "The river flooded the bank."
    })
    assert response.status_code == 200
    assert response.json()["gloss"] == "河岸"


def test_hosted_context_does_not_use_profile_provider(monkeypatch):
    class Provider:
        configured = True
        identity = "ai:test"

        def generate_json(self, _instructions, _payload):
            return {"gloss": "河岸", "explanation": "指河边的土地。"}

    monkeypatch.setattr(integrations, "get_settings", lambda: SimpleNamespace(auth_required=True))

    def provider(override):
        assert override is None
        return Provider()

    monkeypatch.setattr(integrations, "get_ai_provider", provider)
    db = SimpleNamespace(
        get=lambda *_: SimpleNamespace(settings={"ai": {"base_url": "http://internal"}}),
        scalars=lambda *_: SimpleNamespace(first=lambda: None),
        add=lambda *_: None,
        commit=lambda: None,
    )
    payload = integrations.ContextExplanationRequest(sentence="The river flooded the bank.", surface="bank")
    assert integrations.explain_context(payload, db, 1).gloss == "河岸"


def test_reader_can_request_local_sentence_help_only(client, monkeypatch):
    def unexpected_provider(*_args, **_kwargs):
        pytest.fail("Local sentence analysis must not resolve an external provider")

    monkeypatch.setattr(labs, "get_ai_provider", unexpected_provider)
    result = client.post("/api/v1/labs/syntax/analyze", json={
        "sentence": "Although the sky darkened, the sailors continued fishing.",
        "local_only": True,
    }).raise_for_status().json()
    assert "the sailors continued fishing" in result["main_clause"]
    assert result["generated"] is False


def test_link_import_extracts_article_and_rejects_duplicate(client, monkeypatch):
    extracted = ImportedArticle(
        title="A linked field report",
        source="writer.example",
        author="A Writer",
        original_url="https://writer.example/report",
        text=(
            "This is the first substantial paragraph about a public event and its consequences.\n\n"
            "This is a second paragraph with enough supporting detail to represent a real article."
        ),
    )
    monkeypatch.setattr(integrations, "fetch_and_extract", lambda _url: extracted)

    response = client.post(
        "/api/v1/integrations/articles/import-link",
        json={"url": "https://writer.example/report", "topic": "society"},
    )

    assert response.status_code == 201
    article = response.json()
    assert article["title"] == extracted.title
    assert article["source"] == extracted.source
    assert article["author"] == extracted.author
    assert article["original_url"] == extracted.original_url
    assert article["topic"] == "society"
    assert [paragraph["text"] for paragraph in article["paragraphs"]] == extracted.text.split("\n\n")

    duplicate = client.post(
        "/api/v1/integrations/articles/import-link",
        json={"url": "https://writer.example/report"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "article_already_imported"


def test_link_import_deduplicates_per_owner_in_hosted_mode(client, monkeypatch):
    monkeypatch.setenv("YUELANE_AUTH_REQUIRED", "true")
    monkeypatch.setenv("YUELANE_SESSION_COOKIE_SECURE", "false")
    get_settings.cache_clear()
    connection = app.dependency_overrides[get_db]()
    try:
        db = next(connection)
        create_account(db, handle="first-reader", password=PASSWORD)
        create_account(db, handle="second-reader", password=PASSWORD)
    finally:
        connection.close()

    extracted = ImportedArticle(
        title="A shared source",
        source="writer.example",
        author="A Writer",
        original_url="https://writer.example/shared",
        text=(
            "This is the first substantial paragraph about a public event and its consequences.\n\n"
            "This is a second paragraph with enough supporting detail to represent a real article."
        ),
    )
    monkeypatch.setattr(integrations, "fetch_and_extract", lambda _url: extracted)

    def login(handle: str) -> None:
        client.post(
            "/api/v1/auth/session",
            json={"handle": handle, "password": PASSWORD},
        ).raise_for_status()

    def import_shared():
        return client.post(
            "/api/v1/integrations/articles/import-link",
            json={"url": extracted.original_url},
        )

    login("first-reader")
    first = import_shared()
    client.cookies.clear()
    login("second-reader")
    second = import_shared()
    duplicate = import_shared()

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "article_already_imported"


def test_link_import_blocks_local_and_non_web_urls() -> None:
    with pytest.raises(LinkImportError) as blocked:
        _validate_public_url("http://127.0.0.1/private")
    assert blocked.value.code == "article_link_blocked"

    with pytest.raises(LinkImportError) as invalid:
        _validate_public_url("file:///etc/passwd")
    assert invalid.value.code == "article_link_invalid"


def test_link_url_normalization_matches_database_key(monkeypatch) -> None:
    monkeypatch.setattr(
        link_import,
        "_resolve_public_addresses",
        lambda _host, port: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
        ],
    )

    normalized = _validate_public_url(
        "HTTPS://Example.COM:443/news/story///?a=1#fragment"
    )

    assert normalized == "https://example.com/news/story?a=1"


def test_link_connection_revalidates_resolved_address(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.link_import.socket.getaddrinfo",
        lambda *_args, **_kwargs: [
            (2, 1, 6, "", ("127.0.0.1", 80)),
        ],
    )
    monkeypatch.setattr(
        "app.services.link_import.socket.socket",
        lambda *_args, **_kwargs: pytest.fail("A private address must be rejected before connecting"),
    )

    with pytest.raises(LinkImportError) as blocked:
        _connect_public_socket("public.example", 80, 1, None)
    assert blocked.value.code == "article_link_blocked"


def test_https_dispatch_uses_the_validated_connection_handler() -> None:
    opener = link_import._build_opener(link_import.monotonic() + 10)
    handlers = [handler for handler in opener.handlers if isinstance(handler, HTTPSHandler)]

    assert len(handlers) == 1
    assert isinstance(handlers[0], link_import._PublicHTTPSHandler)


def test_download_enforces_one_deadline_for_slow_bodies(monkeypatch) -> None:
    clock = {"now": 100.0}
    monkeypatch.setattr(link_import, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(
        link_import,
        "_validate_public_url",
        lambda url, **_kwargs: url,
    )

    class Headers:
        def get_content_type(self) -> str:
            return "text/html"

        def get(self, _name: str) -> None:
            return None

        def get_content_charset(self) -> str:
            return "utf-8"

    class SlowResponse:
        headers = Headers()
        fp = None

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> None:
            return None

        def geturl(self) -> str:
            return "https://news.example/story"

        def read1(self, _size: int) -> bytes:
            clock["now"] += 6
            return b"x" * 32

    class Opener:
        def open(self, *_args, **_kwargs):
            return SlowResponse()

    monkeypatch.setattr(link_import, "_build_opener", lambda _deadline: Opener())

    with pytest.raises(LinkImportError) as timed_out:
        link_import._download_html("https://news.example/story")

    assert timed_out.value.status_code == 504
    assert timed_out.value.code == "article_link_timeout"


def _mock_download(
    monkeypatch,
    *,
    content_type: str,
    content_length: str | None = None,
    body: bytes = b"",
) -> None:
    monkeypatch.setattr(
        link_import,
        "_validate_public_url",
        lambda url, **_kwargs: url,
    )

    class Headers:
        def get_content_type(self) -> str:
            return content_type

        def get(self, name: str) -> str | None:
            return content_length if name.casefold() == "content-length" else None

        def get_content_charset(self) -> str:
            return "utf-8"

    class Response:
        headers = Headers()
        fp = None

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> None:
            return None

        def geturl(self) -> str:
            return "https://news.example/story"

        def read1(self, size: int) -> bytes:
            chunk = self.body[:size]
            self.body = self.body[size:]
            return chunk

        def __init__(self) -> None:
            self.body = body

    class Opener:
        def open(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(link_import, "_build_opener", lambda _deadline: Opener())


def test_download_rejects_non_html_content(monkeypatch) -> None:
    _mock_download(monkeypatch, content_type="application/pdf")

    with pytest.raises(LinkImportError) as rejected:
        link_import._download_html("https://news.example/story")

    assert rejected.value.status_code == 422
    assert rejected.value.code == "article_link_content_type"


def test_download_rejects_declared_oversized_content(monkeypatch) -> None:
    _mock_download(
        monkeypatch,
        content_type="text/html",
        content_length=str(link_import.MAX_DOWNLOAD_BYTES + 1),
    )

    with pytest.raises(LinkImportError) as rejected:
        link_import._download_html("https://news.example/story")

    assert rejected.value.status_code == 413
    assert rejected.value.code == "article_link_too_large"


def test_redirect_to_private_address_is_blocked() -> None:
    handler = link_import._SafeRedirectHandler(link_import.monotonic() + 10)

    with pytest.raises(LinkImportError) as blocked:
        handler.redirect_request(None, None, 302, "Found", {}, "http://127.0.0.1/private")

    assert blocked.value.code == "article_link_blocked"


def test_only_original_url_integrity_errors_are_reported_as_duplicates() -> None:
    url_conflict = IntegrityError(
        "INSERT INTO articles",
        {},
        Exception("UNIQUE constraint failed: articles.original_url"),
    )
    other_conflict = IntegrityError(
        "INSERT INTO article_index",
        {},
        Exception("UNIQUE constraint failed: article_index.sentence_id"),
    )

    assert integrations._is_article_url_conflict(url_conflict)
    assert not integrations._is_article_url_conflict(other_conflict)


def test_link_extraction_uses_page_metadata(monkeypatch) -> None:
    html = """
    <html><head><title>Linked Story</title><meta name="author" content="Taylor"></head>
    <body><article><h1>Linked Story</h1>
    <p>This is the first substantial paragraph about a public event and its consequences for residents.</p>
    <p>This is the second substantial paragraph with enough detail and context to be recognized as article text.</p>
    </article></body></html>
    """
    monkeypatch.setattr(
        "app.services.link_import._download_html",
        lambda _url: (html, "https://news.example/story"),
    )

    result = fetch_and_extract("https://news.example/story")

    assert result.title == "Linked Story"
    assert result.author == "Taylor"
    assert result.source == "news.example"
    assert result.original_url == "https://news.example/story"
    assert result.text.startswith("This is the first substantial paragraph")


def test_syntax_cache_is_isolated_by_concrete_analyzer(client, monkeypatch):
    sentence = "The added cost increases."
    fallback = syntax._analyze_with_fallback(sentence)
    spaCy_result = {
        **fallback,
        "provider": "spacy-en-core-web-sm",
        "analysis_mode": "spaCy 依存分析",
    }
    state = {"signature": "heuristic:syntax-v3"}

    class DisabledProvider:
        configured = False
        identity = "ai-disabled"

    monkeypatch.setattr(labs, "get_ai_provider", lambda *_args: DisabledProvider())
    monkeypatch.setattr(labs, "analyzer_signature", lambda: state["signature"])
    monkeypatch.setattr(
        labs,
        "analyze_syntax",
        lambda _sentence: fallback if state["signature"].startswith("heuristic") else spaCy_result,
    )

    first = client.post("/api/v1/labs/syntax/analyze", json={"sentence": sentence})
    state["signature"] = "spacy:en:en_core_web_sm:3.8.0:syntax-v3"
    second = client.post("/api/v1/labs/syntax/analyze", json={"sentence": sentence})

    assert first.status_code == 200
    assert first.json()["provider"] == "local-heuristic"
    assert second.status_code == 200
    assert second.json()["provider"] == "spacy-en-core-web-sm"
    assert second.json()["cached"] is False
