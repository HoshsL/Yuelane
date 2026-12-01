"""LexiDNA endpoints: sense resolution, occurrence storage and reading marks."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.algorithms import tidefade
from app.core.identity import LOCAL_USER_ID
from app.db.session import get_db
from app.providers.dictionary import SEED_DICTIONARY, SEED_SENSES, SenseRecord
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
    SenseMarksOut,
    SenseOut,
)
from app.services import lexicon as lexicon_service

router = APIRouter(tags=["lexicon"])


@router.post("/lexicon/resolve", response_model=ResolveResponse)
def resolve_surface(payload: ResolveRequest) -> ResolveResponse:
    """Resolve which sense of a surface form the sentence uses.

    An ambiguous result is reported as such: no sense key is returned and
    ``confidence`` is zero. Callers must not treat that as a wrong answer.
    """
    resolution = lexicon_service.resolve_surface(payload.sentence, payload.surface)
    return ResolveResponse(
        surface=resolution.surface,
        lemma=resolution.lemma,
        chosen_sense_key=resolution.chosen.sense_key if resolution.chosen else None,
        confidence=resolution.confidence,
        ambiguous=resolution.ambiguous,
        reason=resolution.reason,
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
)
def create_occurrence(payload: OccurrenceCreate, session: Session = Depends(get_db)) -> OccurrenceOut:
    """Store that a sentence used a particular sense."""
    if payload.end_offset < payload.start_offset:
        raise_api_error(422, "occurrence_range_invalid", "end_offset 不能小于 start_offset")

    record = _seed_record(payload.sense_key)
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


@router.post("/lexicon/annotate", response_model=AnnotateResponse)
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
def sense_marks(article_id: int, session: Session = Depends(get_db)) -> SenseMarksOut:
    """Return how each known occurrence of an article should be rendered."""
    rows = lexicon_service.sense_marks(session, article_id=article_id, user_id=LOCAL_USER_ID)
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
def get_sense(sense_id: int, session: Session = Depends(get_db)) -> SenseOut:
    """Return one stored word sense."""
    try:
        sense = lexicon_service.sense_detail(session, sense_id)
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


@router.get("/lexicon/entries", response_model=list[SenseCandidateOut])
def list_entries() -> list[SenseCandidateOut]:
    """List the local dictionary entries currently offered by the provider."""
    return [
        SenseCandidateOut(
            sense_key=record.sense_key,
            pos=record.pos,
            definition_zh=record.definition_zh,
            definition_en=record.definition_en,
            hits=0,
            confidence=0.0,
        )
        for record in SEED_SENSES
    ]


def _seed_record(sense_key: str) -> SenseRecord | None:
    for record in SEED_DICTIONARY.lookup(sense_key.split("#")[0]):
        if record.sense_key == sense_key:
            return record
    return None
