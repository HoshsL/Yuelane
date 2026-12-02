"""External routes expose their contracts without using a provider."""

import pytest

from app.api.v1 import labs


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
