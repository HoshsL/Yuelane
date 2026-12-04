"""External routes expose their contracts without using a provider."""

import pytest

from app.api.v1 import labs
from app.api.v1 import integrations
from app.algorithms import syntax
from app.services.link_import import (
    ImportedArticle,
    LinkImportError,
    _connect_public_socket,
    _validate_public_url,
    fetch_and_extract,
)


@pytest.mark.parametrize(("path", "body", "code"), [
    ("ai/context-explanation", {"surface": "bank", "sentence": "The river flooded the bank."},
     "context_provider_unavailable"),
])
def test_reserved_provider_routes_are_explicitly_unavailable(client, path, body, code):
    response = client.post(f"/api/v1/integrations/{path}", json=body)
    assert response.status_code == 501
    assert response.json()["detail"]["code"] == code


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


def test_link_import_blocks_local_and_non_web_urls() -> None:
    with pytest.raises(LinkImportError) as blocked:
        _validate_public_url("http://127.0.0.1/private")
    assert blocked.value.code == "article_link_blocked"

    with pytest.raises(LinkImportError) as invalid:
        _validate_public_url("file:///etc/passwd")
    assert invalid.value.code == "article_link_invalid"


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
