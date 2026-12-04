"""External routes expose their contracts without using a provider."""

import pytest

from app.api.v1 import labs
from app.algorithms import syntax


@pytest.mark.parametrize(("path", "body", "code"), [
    ("articles/import-link", {"url": "https://example.com/article"}, "article_link_unavailable"),
    ("sources/preview", {"url": "https://example.com/feed.xml"}, "source_preview_unavailable"),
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
