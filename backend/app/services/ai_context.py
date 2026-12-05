"""AI context explanation for a word in a sentence, with a reusable cache."""

import json
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analysis import AnalysisCache
from app.providers.ai import AIProviderError, get_ai_provider

FEATURE = "context_explanation"

INSTRUCTIONS = (
    "给出一个英语单词在给定句子中的中文释义和一句简短解释。"
    "只使用句子本身提供的信息，补充事实时必须能被句子支持。"
    '返回 JSON：{"gloss": 中文释义, "explanation": 一句中文解释, "example": 可选英文例句或 null}。'
)


class AINotConfiguredError(RuntimeError):
    """No AI endpoint is configured for this deployment or profile."""


def _cache_key(surface: str, sentence: str, sense_key: str | None, provider_identity: str) -> str:
    payload = json.dumps(
        {"surface": surface, "sentence": sentence, "sense_key": sense_key},
        ensure_ascii=False,
        sort_keys=True,
    )
    return sha256(f"{FEATURE}|{provider_identity}|{payload}".encode("utf-8")).hexdigest()


def explain_context(
    session: Session,
    *,
    ai_settings: dict | None,
    sentence: str,
    surface: str,
    sense_key: str | None = None,
) -> dict:
    """Return a cached or freshly generated explanation.

    Expressions the model returns are validated before they are cached, so a
    malformed answer is reported as a failure instead of being stored.
    """
    provider = get_ai_provider(ai_settings)
    if not provider.configured:
        raise AINotConfiguredError("AI provider is not configured")

    key = _cache_key(surface, sentence, sense_key, provider.identity)
    cached = session.scalars(
        select(AnalysisCache).where(
            AnalysisCache.feature == FEATURE,
            AnalysisCache.content_hash == key,
            AnalysisCache.provider == provider.identity,
        )
    ).first()
    if cached is not None:
        return cached.result_json

    raw = provider.generate_json(
        INSTRUCTIONS,
        {"sentence": sentence, "surface": surface, "sense_key": sense_key},
    )
    gloss = str(raw.get("gloss") or "").strip()
    explanation = str(raw.get("explanation") or "").strip()
    if not gloss or not explanation:
        raise AIProviderError("AI response lacked the required fields")
    example = raw.get("example")
    cleaned_example = str(example).strip() if isinstance(example, str) and example.strip() else None

    result = {"gloss": gloss, "explanation": explanation, "example": cleaned_example}
    session.add(
        AnalysisCache(
            feature=FEATURE,
            content_hash=key,
            provider=provider.identity,
            result_json=result,
        )
    )
    session.commit()
    return result
