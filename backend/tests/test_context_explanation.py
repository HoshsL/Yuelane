from app.providers.ai import AIProviderError
from app.services import ai_context

REQUEST = {
    "surface": "address",
    "sentence": "The report must address the problem of noise.",
    "sense_key": "address#v#deal_with",
}


def _ask(client):
    headers = {"X-Yuelane-User": "1"}
    return client.post("/api/v1/integrations/ai/context-explanation", json=REQUEST, headers=headers)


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
    monkeypatch.setattr(ai_context, "get_ai_provider", lambda override=None: _UnconfiguredProvider())

    response = _ask(client)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "ai_not_configured"


def test_explanation_is_returned_and_cached(client, monkeypatch) -> None:
    stub = _StubProvider({"gloss": "处理；应对", "explanation": "指处理某个问题。", "example": None})
    monkeypatch.setattr(ai_context, "get_ai_provider", lambda override=None: stub)

    first = _ask(client)
    second = _ask(client)

    assert first.status_code == 200
    assert first.json() == {"gloss": "处理；应对", "explanation": "指处理某个问题。", "example": None}
    assert second.status_code == 200
    assert stub.calls == 1, "第二次请求应命中缓存"


def test_provider_failure_is_reported_as_unavailable(client, monkeypatch) -> None:
    stub = _StubProvider(error=AIProviderError("boom"))
    monkeypatch.setattr(ai_context, "get_ai_provider", lambda override=None: stub)

    response = _ask(client)

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "ai_unavailable"


def test_incomplete_payload_is_not_cached(client, monkeypatch) -> None:
    stub = _StubProvider({"gloss": "处理", "explanation": ""})
    monkeypatch.setattr(ai_context, "get_ai_provider", lambda override=None: stub)

    response = _ask(client)

    assert response.status_code == 502
    assert stub.calls == 1
