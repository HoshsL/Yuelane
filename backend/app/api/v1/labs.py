"""API routes for the four requested learning labs."""

from __future__ import annotations

import re
from uuid import uuid4

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.algorithms.independence import assess_independence
from app.algorithms.mirror import generate_mirror
from app.algorithms.text import split_sentences, extract_numbers
from app.algorithms.syntax import analyze_syntax, analyzer_signature
from app.api.errors import raise_api_error
from app.core.config import get_settings
from app.db.session import get_db
from app.api.dependencies import current_user_id
from app.models.user import User
from app.models.analysis import IndependenceAssessment
from app.providers.ai import AIProviderError, get_ai_provider
from app.schemas.labs import (
    Capabilities,
    IndependenceHistory,
    IndependenceRequest,
    IndependenceResult,
    MirrorAnalysis,
    MirrorRequest,
    SyntaxAnalysis,
    SyntaxRequest,
)
from app.services.analysis_store import (
    content_hash,
    find_analysis,
    independence_result,
    save_analysis,
    store_independence,
)

router = APIRouter(prefix="/labs", tags=["learning labs"])

MIRROR_INSTRUCTIONS = (
    'Simplify each numbered English sentence for the requested CEFR level. '
    'Return JSON {"sentences":["simplified English sentence", ...]}; exactly one '
    'result per input, same order. Do not copy the input as a separate field. '
    'Keep all facts, names, numbers, dates and meaning. Do not add facts. '
    'Use English only. If already simple, keep it unchanged.'
)


def _cached_syntax(sentence: str, analyzer: str, ai_identity: str, db: Session) -> dict | None:
    payload = _syntax_cache_payload(sentence, analyzer, ai_identity)
    return find_analysis(db, "syntax", content_hash(payload))


def _syntax_cache_payload(sentence: str, analyzer: str, ai_identity: str) -> dict:
    return {
        "sentence": sentence,
        "analyzer": analyzer,
        "ai": ai_identity,
    }


@router.post("/syntax/analyze", response_model=SyntaxAnalysis)
def syntax_analyze(
    request: SyntaxRequest, db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> dict:
    if request.require_ai:
        if request.local_only:
            raise_api_error(422, "syntax_options_invalid", "不能同时要求本地分析和 AI 解读。")
        profile = db.get(User, user_id)
        override = (profile.settings or {}).get("ai") if profile and not get_settings().auth_required else None
        provider = get_ai_provider(override)
        if not provider.configured:
            raise_api_error(503, "ai_unavailable", "请先配置 AI 服务，再请求句子解读。")
        result = analyze_syntax(request.sentence)
        try:
            enrichment = provider.generate_json(
                '用简体中文解释英文句子的主干和从句关系，返回 JSON：'
                '{"translation":"中文翻译","explanation":"中文结构解读"}。不得增加原文没有的事实。',
                {"sentence": request.sentence, "main_clause": result["main_clause"]},
            )
            translation, explanation = enrichment.get("translation"), enrichment.get("explanation")
            if not all(isinstance(value, str) and re.search(r"[\u3400-\u9fff]", value) for value in (translation, explanation)):
                raise AIProviderError("invalid syntax explanation")
        except (AIProviderError, AttributeError):
            raise_api_error(503, "ai_unavailable", "AI 句子解读暂时不可用，请稍后重试。")
        return {**result, "translation": translation.strip(), "ai_explanation": explanation.strip(),
                "provider": result["provider"] + " + ai", "generated": True}
    if request.local_only or get_settings().auth_required:
        return analyze_syntax(request.sentence)
    profile = db.get(User, user_id)
    provider = get_ai_provider((profile.settings or {}).get("ai"))
    analyzer = analyzer_signature()
    digest = content_hash(
        _syntax_cache_payload(request.sentence, analyzer, provider.identity)
    )
    cached = _cached_syntax(request.sentence, analyzer, provider.identity, db)
    if cached:
        return {**cached, "cached": True}
    result = analyze_syntax(request.sentence)
    ai_succeeded = False
    if provider.configured:
        try:
            enrichment = provider.generate_json(
                "Explain the sentence structure in Simplified Chinese. Return "
                '{"translation": "faithful Chinese translation"} and do not alter the input.',
                {"sentence": request.sentence},
            )
            translation = enrichment.get("translation")
            if isinstance(translation, str) and translation.strip():
                result["translation"] = translation.strip()
                result["provider"] = f"{result['provider']} + ai-translation"
                result["generated"] = True
                ai_succeeded = True
        except AIProviderError:
            pass
    if provider.configured and not ai_succeeded:
        return result
    save_analysis(
        db,
        "syntax",
        digest,
        result["provider"],
        result,
    )
    return result


@router.post("/mirror/read", response_model=MirrorAnalysis)
def mirror_read(
    request: MirrorRequest, db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> dict:
    profile = db.get(User, user_id)
    override = (profile.settings or {}).get("ai") if profile and not get_settings().auth_required else None
    provider = get_ai_provider(override)
    if not provider.configured:
        raise_api_error(503, "ai_unavailable", "请先配置 AI 服务，再使用简化阅读。")
    paragraphs = re.split(r"\n\s*\n", request.text.strip())
    source = [(index, sentence) for index, paragraph in enumerate(paragraphs)
              for sentence in split_sentences(paragraph)]
    segments = []
    def simplify_batch(batch: list[tuple[int, str]]) -> list[dict]:
        for attempt in range(2 if len(batch) == 1 else 1):
            answer = provider.generate_json(MIRROR_INSTRUCTIONS, {
                "level": request.target_level, "sentences": [sentence for _, sentence in batch],
            })
            simplified = answer.get("sentences")
            if (isinstance(simplified, list) and len(simplified) == len(batch)
                    and all(isinstance(rewrite, str) and rewrite.strip()
                            and sorted(extract_numbers(original)) == sorted(extract_numbers(rewrite))
                            and re.search(r"[A-Za-z]", rewrite) and not re.search(r"[\u3400-\u9fff]", rewrite)
                            for (_, original), rewrite in zip(batch, simplified))):
                return [{"source": original, "simplified": rewrite.strip()}
                        for (_, original), rewrite in zip(batch, simplified)]
        if len(batch) == 1:
            raise ValueError("invalid sentence")
        middle = len(batch) // 2
        return simplify_batch(batch[:middle]) + simplify_batch(batch[middle:])

    try:
        for start in range(0, len(source), 4):
            segments.extend(simplify_batch(source[start:start + 4]))
    except AIProviderError:
        raise_api_error(503, "ai_unavailable", "AI 服务暂时不可用，请稍后重试。")
    except (ValueError, AttributeError):
        raise_api_error(503, "ai_invalid_analysis", "AI 输出未通过原文和数字校验，请重试。")

    result = generate_mirror(
        request.title,
        request.text,
        request.target_level,
        ai_payload={"segments": segments},
    )
    if result["provider"] != "ai-gateway":
        raise_api_error(503, "ai_invalid_analysis", "AI 输出未通过原文和数字校验，请重试。")
    for mapping, (paragraph_index, _) in zip(result["mappings"], source):
        mapping["paragraph_index"] = paragraph_index
    return result


@router.post("/independence/assess", response_model=IndependenceResult)
def independence_assess(
    request: IndependenceRequest, db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> dict:
    metrics = request.metrics.model_dump()
    result = assess_independence(metrics)
    record = store_independence(db, str(user_id), metrics, result, request.note)
    return independence_result(record)


@router.get("/independence/history", response_model=IndependenceHistory)
def independence_history(
    limit: int = Query(default=12, ge=1, le=52),
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> dict:
    statement = (
        select(IndependenceAssessment)
        .where(IndependenceAssessment.learner_key == str(user_id))
        .order_by(desc(IndependenceAssessment.captured_at))
        .limit(limit)
    )
    records = list(db.scalars(statement))
    return {
        "items": [
            independence_result(record)
            for record in reversed(records)
        ]
    }


@router.get("/capabilities", response_model=Capabilities)
def capabilities(
    db: Session = Depends(get_db), user_id: int = Depends(current_user_id),
) -> Capabilities:
    profile = db.get(User, user_id)
    ai_configured = not get_settings().auth_required and get_ai_provider((profile.settings or {}).get("ai")).configured
    return Capabilities(
        syntax="available",
        mirror="available",
        perspective="unavailable",
        independence="available",
        ai_configured=ai_configured,
    )
