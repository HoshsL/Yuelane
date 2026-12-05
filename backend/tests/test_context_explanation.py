from types import SimpleNamespace

from app.api.v1 import integrations
from app.providers.ai import AIProviderError
from app.services import ai_context

REQUEST = {
    "surface": "address",
    "sentence": "The report must address the problem of noise.",
    "sense_key": "address#v#deal_with",
}


def _ask(client):
    return client.post(
        "/api/v1/integrations/ai/context-explanation",
        json=REQUEST,
        headers={"X-Yuelane-User": "1"},
    )


class _StubProvider:
    def __init__(self, result=None, error: Exception | None = None) -> None:
        self.result = result
        self.error = error
        self.calls = 0

    @property
    def configured(self) -> bool:
        return True

    @property
    def identity(self) -> str:
        return "ai:stub:test"

    def generate_json(self, instructions: str, payload: dict) -> dict:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


class _UnconfiguredProvider:
    """Stands in for a deployment without AI settings, regardless of .env."""

    configured = False
    identity = "ai-disabled"

    def generate_json(self, instructions: str, payload: dict) -> dict:
        raise AssertionError("an unconfigured provider must not be called")


def test_unconfigured_provider_reports_the_missing_setting(client, monkeypatch) -> None:
    monkeypatch.setattr(integrations, "get_ai_provider", lambda override=None: _UnconfiguredProvider())

    response = _ask(client)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "context_provider_unavailable"


def test_explanation_is_returned_and_cached(client, monkeypatch) -> None:
    stub = _StubProvider({"gloss": "处理；应对", "explanation": "指处理某个问题。", "example": None})
    monkeypatch.setattr(integrations, "get_ai_provider", lambda override=None: stub)

    first = _ask(client)
    second = _ask(client)

    assert first.status_code == 200
    assert first.json() == {"gloss": "处理；应对", "explanation": "指处理某个问题。", "example": None}
    assert second.status_code == 200
    assert stub.calls == 1, "identical requests must reuse the cached answer"


def test_different_sentence_is_not_served_from_cache(client, monkeypatch) -> None:
    stub = _StubProvider({"gloss": "噪音", "explanation": "句子里的 noise 指噪音。", "example": None})
    monkeypatch.setattr(integrations, "get_ai_provider", lambda override=None: stub)

    _ask(client)
    client.post(
        "/api/v1/integrations/ai/context-explanation",
        json={"surface": "noise", "sentence": "The report must address the problem of noise."},
        headers={"X-Yuelane-User": "1"},
    )

    assert stub.calls == 2, "a different word must reach the provider again"


def test_provider_failure_is_reported_as_unavailable(client, monkeypatch) -> None:
    stub = _StubProvider(error=AIProviderError("boom"))
    monkeypatch.setattr(integrations, "get_ai_provider", lambda override=None: stub)

    response = _ask(client)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "context_provider_unavailable"


def test_incomplete_payload_is_not_cached(client, monkeypatch) -> None:
    stub = _StubProvider({"gloss": "处理", "explanation": ""})
    monkeypatch.setattr(integrations, "get_ai_provider", lambda override=None: stub)

    response = _ask(client)

    assert response.status_code == 503
    assert stub.calls == 1


def test_non_string_fields_are_rejected_and_never_cached(client, monkeypatch) -> None:
    """A dict or list must not be stringified into the cache."""
    stub = _StubProvider({"gloss": {"zh": "处理"}, "explanation": "一句解释"})
    monkeypatch.setattr(integrations, "get_ai_provider", lambda override=None: stub)

    first = _ask(client)
    second = _ask(client)

    assert first.status_code == 503
    assert second.status_code == 503
    assert stub.calls == 2, "a rejected answer must not become a cache hit"


def test_storage_failure_still_returns_the_generated_answer() -> None:
    """A cache write failure must not turn a successful call into an error."""
    from sqlalchemy.exc import IntegrityError

    class _Session:
        def __init__(self) -> None:
            self.rolled_back = False
            self.deleted = False

        def scalars(self, *_args, **_kwargs):
            return SimpleNamespace(first=lambda: None)

        def add(self, *_args, **_kwargs) -> None:
            return None

        def commit(self) -> None:
            raise IntegrityError("insert", {}, Exception("duplicate"))

        def rollback(self) -> None:
            self.rolled_back = True

        def delete(self, *_args, **_kwargs) -> None:
            self.deleted = True

    stub = _StubProvider({"gloss": "处理", "explanation": "一句解释"})
    session = _Session()

    result = ai_context.explain_context(
        session,
        provider=stub,
        sentence="The report must address it.",
        surface="address",
    )

    assert result["gloss"] == "处理"
    assert session.rolled_back is True
