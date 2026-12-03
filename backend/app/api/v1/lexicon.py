"""LexiDNA endpoints: sense resolution, occurrence storage and reading marks."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.api.article_access import require_hosted_article
from app.algorithms import tidefade
from app.api.dependencies import current_user_id, require_local_mode
from app.db.session import get_db
from app.models.lexicon import WordSense
from app.models.review import ReviewCard
from app.providers.dictionary import get_dictionary_provider
from app.schemas.lexicon import (
    AnnotateRequest,
    AnnotateResponse,
    AnnotationOut,
    MarkOut,
    OccurrenceCreate,
    OccurrenceOut,
    ResolveRequest,
    ResolveResponse,
    SenseCandidateOut,
    SenseEntryOut,
    SenseMarksOut,
    SenseOut,
)
from app.services import lexicon as lexicon_service

router = APIRouter(tags=["lexicon"])


@router.post("/lexicon/resolve", response_model=ResolveResponse)
def resolve_surface(
    payload: ResolveRequest, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ResolveResponse:
    """Resolve which sense of a surface form the sentence uses.

    An ambiguous result is reported as such: no sense key is returned and
    ``confidence`` is zero. Callers must not treat that as a wrong answer.

    When the chosen sense is already stored, the response carries its id and
    whether the learner keeps it, so the reader can show the word as collected
    instead of offering to collect it again.
    """
    resolution = lexicon_service.resolve_surface(payload.sentence, payload.surface)
    sense_id: int | None = None
    kept = False
    if resolution.chosen is not None:
        stored = session.scalars(
            select(WordSense).where(WordSense.sense_key == resolution.chosen.sense_key)
        ).first()
        if stored is not None:
            sense_id = stored.id
            kept = (
                session.scalars(
                    select(ReviewCard.id).where(
                        ReviewCard.user_id == user_id,
                        ReviewCard.word_sense_id == stored.id,
                    )
                ).first()
                is not None
            )
    return ResolveResponse(
        surface=resolution.surface,
        lemma=resolution.lemma,
        chosen_sense_key=resolution.chosen.sense_key if resolution.chosen else None,
        confidence=resolution.confidence,
        ambiguous=resolution.ambiguous,
        reason=resolution.reason,
        word_sense_id=sense_id,
        kept=kept,
        candidates=[
            SenseCandidateOut(
                sense_key=candidate.sense.sense_key,
                pos=candidate.sense.pos,
                definition_zh=candidate.sense.definition_zh,
                definition_en=candidate.sense.definition_en,
                hits=candidate.hits,
                confidence=candidate.confidence,
            )
            for candidate in resolution.candidates
        ],
    )


@router.post(
    "/lexicon/occurrences",
    response_model=OccurrenceOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_local_mode)],
)
def create_occurrence(payload: OccurrenceCreate, session: Session = Depends(get_db)) -> OccurrenceOut:
    """Store that a sentence used a particular sense."""
    if payload.end_offset < payload.start_offset:
        raise_api_error(422, "occurrence_range_invalid", "end_offset 不能小于 start_offset")

    record = get_dictionary_provider().find(payload.sense_key)
    if record is None:
        raise_api_error(422, "sense_key_unknown", "词典中没有该词义标识")

    sense = lexicon_service.ensure_sense(session, record)
    occurrence = lexicon_service.record_occurrence(
        session,
        sense=sense,
        article_id=payload.article_id,
        sentence_id=payload.sentence_id,
        surface=payload.surface,
        start_offset=payload.start_offset,
        end_offset=payload.end_offset,
        confidence=payload.confidence,
    )
    return OccurrenceOut(
        id=occurrence.id,
        word_sense_id=sense.id,
        sense_key=sense.sense_key,
        article_id=occurrence.article_id,
        sentence_id=occurrence.sentence_id,
        surface=occurrence.surface,
        start_offset=occurrence.start_offset,
        end_offset=occurrence.end_offset,
        confidence=occurrence.confidence,
    )


@router.post("/lexicon/annotate", response_model=AnnotateResponse, dependencies=[Depends(require_local_mode)])
def annotate_sentences(
    payload: AnnotateRequest, session: Session = Depends(get_db)
) -> AnnotateResponse:
    """Annotate a batch of sentences with the senses the dictionary can name.

    Ambiguous words are returned with ``ambiguous`` set and no sense key. When
    ``persist`` is true only confident, unambiguous annotations are stored, so
    an uncertain judgement never becomes a learning record.
    """
    annotations = []
    for item in payload.sentences:
        annotations.extend(
            lexicon_service.annotate_sentence(item.text, sentence_id=item.sentence_id)
        )

    persisted = 0
    if payload.persist:
        persisted = lexicon_service.persist_annotations(
            session,
            article_id=payload.article_id,
            annotations=annotations,
            min_confidence=payload.min_confidence,
        )

    return AnnotateResponse(
        article_id=payload.article_id,
        annotations=[
            AnnotationOut(
                sentence_id=annotation.sentence_id or 0,
                surface=annotation.surface,
                lemma=annotation.lemma,
                start_offset=annotation.start_offset,
                end_offset=annotation.end_offset,
                sense_key=annotation.sense_key,
                confidence=annotation.confidence,
                ambiguous=annotation.ambiguous,
                reason=annotation.reason,
            )
            for annotation in annotations
        ],
        persisted=persisted,
    )


@router.get("/articles/{article_id}/sense-marks", response_model=SenseMarksOut)
def sense_marks(
    article_id: UUID, session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> SenseMarksOut:
    """Return how each known occurrence of an article should be rendered."""
    require_hosted_article(session, user_id=user_id, reference=article_id)
    rows = lexicon_service.sense_marks(session, article_id=article_id, user_id=user_id)
    marks: list[MarkOut] = []
    for occurrence, mastery, sense in rows:
        level = mastery.level if mastery is not None else tidefade.LEVEL_FULL_GLOSS
        state = (
            tidefade.state_label(
                tidefade.TideFadeState(
                    mastery=mastery.mastery,
                    level=mastery.level,
                    consecutive_up=mastery.consecutive_up,
                    last_change_at=mastery.last_change_at,
                )
            )
            if mastery is not None
            else "new"
        )
        marks.append(
            MarkOut(
                occurrence_id=occurrence.id,
                word_sense_id=sense.id,
                sense_key=sense.sense_key,
                lemma=sense.lexeme.lemma,
                surface=occurrence.surface,
                sentence_id=occurrence.sentence_id,
                start_offset=occurrence.start_offset,
                end_offset=occurrence.end_offset,
                level=level,
                level_label=tidefade.LEVEL_LABELS[level],
                hint=sense.definition_zh if level <= tidefade.LEVEL_HINT else None,
                state=state,
            )
        )
    counts = lexicon_service.level_counts(rows)
    return SenseMarksOut(
        article_id=article_id,
        marks=marks,
        level_counts={str(level): count for level, count in counts.items()},
    )


@router.get("/lexicon/senses/{sense_id}", response_model=SenseOut)
def get_sense(
    sense_id: int, session: Session = Depends(get_db), user_id: int = Depends(current_user_id),
) -> SenseOut:
    """Return one stored word sense."""
    try:
        sense = lexicon_service.sense_detail(session, sense_id, user_id=user_id)
    except lexicon_service.SenseNotFoundError:
        raise_api_error(404, "word_sense_not_found", "词义不存在")
    return SenseOut(
        id=sense.id,
        sense_key=sense.sense_key,
        lemma=sense.lexeme.lemma,
        pos=sense.lexeme.pos,
        definition_zh=sense.definition_zh,
        definition_en=sense.definition_en,
        source=sense.source,
    )


@router.get("/lexicon/entries", response_model=list[SenseEntryOut])
def list_entries() -> list[SenseEntryOut]:
    """List a bounded view of the dictionary entries offered by the provider."""
    provider = get_dictionary_provider()
    return [
        SenseEntryOut(
            sense_key=record.sense_key,
            lemma=record.lemma,
            pos=record.pos,
            definition_zh=record.definition_zh,
            definition_en=record.definition_en,
            cues=list(record.cues),
        )
        for record in provider.entries(limit=200)
    ]
