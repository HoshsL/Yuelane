"""TideMap endpoints: paragraph signals and their aggregation."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.article_access import require_hosted_article
from app.api.errors import raise_api_error
from app.core.config import get_settings
from app.api.dependencies import current_user_id
from app.db.session import get_db
from app.models.tidemap import PARAGRAPH_EVENT_TYPES
from app.schemas.tidemap import (
    ParagraphEventCreate,
    ParagraphEventOut,
    ParagraphSignalOut,
    TideMapOut,
    TopSenseOut,
)
from app.services import tidemap as tidemap_service
from app.services.lexicon import SenseNotFoundError, sense_detail

router = APIRouter(tags=["tidemap"])

_NOISE_NOTE = "停留低于 2 秒或高于 300 秒的段落已从时长中排除；困难度仅为行为代理值，不表示理解成绩。"


@router.post(
    "/articles/{article_id}/paragraph-events",
    response_model=ParagraphEventOut,
    status_code=status.HTTP_201_CREATED,
)
def create_paragraph_event(
    article_id: UUID,
    payload: ParagraphEventCreate,
    session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ParagraphEventOut:
    """Record one paragraph-level reading signal."""
    require_hosted_article(session, user_id=user_id, reference=article_id)
    if payload.event_type not in PARAGRAPH_EVENT_TYPES:
        raise_api_error(422, "paragraph_event_unknown", "未知的段落事件类型")
    if payload.event_type == "paragraph_exit" and payload.dwell_seconds is None:
        raise_api_error(422, "dwell_missing", "paragraph_exit 事件需要提供 dwell_seconds")
    if get_settings().auth_required and payload.word_sense_id is not None:
        try:
            sense_detail(session, payload.word_sense_id, user_id=user_id)
        except SenseNotFoundError:
            raise_api_error(404, "word_sense_not_found", "词义不存在")

    event = tidemap_service.record_event(
        session,
        user_id=user_id,
        article_id=article_id,
        paragraph_index=payload.paragraph_index,
        event_type=payload.event_type,
        word_sense_id=payload.word_sense_id,
        dwell_seconds=payload.dwell_seconds,
    )
    return ParagraphEventOut(
        id=event.id,
        article_id=event.article_id,
        paragraph_index=event.paragraph_index,
        event_type=event.event_type,
        word_sense_id=event.word_sense_id,
        dwell_seconds=event.dwell_seconds,
    )


@router.get("/articles/{article_id}/tide-map", response_model=TideMapOut)
def tide_map(
    article_id: UUID, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> TideMapOut:
    """Return the paragraph difficulty distribution of an article."""
    require_hosted_article(session, user_id=user_id, reference=article_id)
    signals = tidemap_service.aggregate(session, article_id=article_id, user_id=user_id)
    return TideMapOut(
        article_id=article_id,
        paragraphs=[
            ParagraphSignalOut(
                paragraph_index=signal.paragraph_index,
                lookups=signal.lookups,
                explain_requests=signal.explain_requests,
                repeat_reads=signal.repeat_reads,
                dwell_seconds=signal.dwell_seconds,
                excluded_dwells=signal.excluded_dwells,
                difficulty_signal=signal.difficulty_signal,
                evidence=signal.evidence,
                top_senses=[TopSenseOut(**sense) for sense in signal.top_senses],
            )
            for signal in signals
        ],
        excluded_dwells=sum(signal.excluded_dwells for signal in signals),
        note=_NOISE_NOTE,
    )
