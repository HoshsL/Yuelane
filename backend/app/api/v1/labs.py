"""API routes for the four requested learning labs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.algorithms.independence import assess_independence
from app.algorithms.mirror import generate_mirror
from app.algorithms.perspective import compare_perspective
from app.algorithms.syntax import analyze_syntax, analyzer_signature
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
    PerspectiveAnalysis,
    PerspectiveRequest,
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

MIRROR_INSTRUCTIONS = """
Rewrite an English article for a learner at the requested CEFR level.
Return JSON with keys explanation and segments.
segments must be a list containing every source sentence exactly once, in order.
Each segment must have source, simplified and explanation.
Preserve every number, percentage, date, proper name and logical relation.
The explanation must be in Simplified Chinese and must clearly describe generated content.
"""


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
    if get_settings().auth_required:
        return generate_mirror(request.title, request.text, request.target_level)
    payload = request.model_dump()
    digest = content_hash(payload)
    cached = find_analysis(db, "mirror", digest)
    if cached:
        return {**cached, "cached": True}

    ai_payload = None
    profile = db.get(User, user_id)
    provider = get_ai_provider((profile.settings or {}).get("ai"))
    if provider.configured:
        try:
            ai_payload = provider.generate_json(
                MIRROR_INSTRUCTIONS,
                {
                    "title": request.title,
                    "text": request.text,
                    "target_level": request.target_level,
                },
            )
        except AIProviderError:
            ai_payload = None

    result = generate_mirror(
        request.title,
        request.text,
        request.target_level,
        ai_payload=ai_payload,
    )
    save_analysis(db, "mirror", digest, result["provider"], result)
    return result


@router.post("/perspective/compare", response_model=PerspectiveAnalysis)
def perspective_compare(
    request: PerspectiveRequest, db: Session = Depends(get_db)
) -> dict:
    payload = request.model_dump()
    digest = content_hash(payload)
    cached = find_analysis(db, "perspective", digest)
    if cached:
        return {**cached, "cached": True}
    result = compare_perspective(
        request.event,
        [report.model_dump() for report in request.reports],
    )
    save_analysis(db, "perspective", digest, "local-evidence", result)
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
        perspective="available",
        independence="available",
        ai_configured=ai_configured,
    )
