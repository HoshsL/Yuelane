"""LexiDNA: decide which sense of a word a sentence actually uses.

Resolution is lexical and deliberately conservative. Each sense declares cue
words that tend to accompany it; the sentence is scanned for those cues and the
best-supported sense wins. When no cue applies, or two senses are supported
equally, the result is reported as ambiguous instead of guessed. Downstream
behaviour — mastery updates in particular — must treat an ambiguous result as
"no evidence" rather than as a wrong answer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.providers.dictionary import SenseRecord

MIN_CONFIDENCE = 0.5
SINGLE_SENSE_CONFIDENCE = 1.0
SINGLE_UNSUPPORTED_CONFIDENCE = 0.4
AMBIGUOUS_CONFIDENCE = 0.0

_BASE_CONFIDENCE = 0.55
_PER_HIT_BONUS = 0.10
_PER_MARGIN_BONUS = 0.05
_MAX_CONFIDENCE = 0.99

_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")

_IRREGULAR_LEMMAS = {
    "ran": "run",
    "running": "run",
    "was": "be",
    "were": "be",
    "is": "be",
    "are": "be",
    "charged": "charge",
    "issued": "issue",
    "addressed": "address",
    "banked": "bank",
}


@dataclass(frozen=True)
class ScoredSense:
    """A candidate sense with the evidence that supported it."""

    sense: SenseRecord
    hits: int
    confidence: float


@dataclass(frozen=True)
class Resolution:
    """The outcome of resolving one surface form in one sentence."""

    surface: str
    lemma: str
    candidates: tuple[ScoredSense, ...]
    chosen: SenseRecord | None
    confidence: float
    reason: str

    @property
    def ambiguous(self) -> bool:
        return self.chosen is None

    @property
    def recordable(self) -> bool:
        """Whether this resolution may be stored as a learning record.

        A chosen sense is not enough on its own: a glossary line can name a
        meaning without the sentence supporting it. Callers that persist
        occurrences or change mastery must check this property rather than
        ``chosen is not None``.
        """
        return self.chosen is not None and self.confidence >= MIN_CONFIDENCE


def words(text: str) -> list[str]:
    """Return the alphabetic words of ``text`` in reading order."""
    return _WORD.findall(text)


def lemmatise(surface: str) -> str:
    """Reduce a surface form to a dictionary lemma with suffix rules."""
    word = surface.strip().lower()
    if word in _IRREGULAR_LEMMAS:
        return _IRREGULAR_LEMMAS[word]
    if len(word) <= 3:
        return word
    if word.endswith("ies") and len(word) > 4:
        return f"{word[:-3]}y"
    if word.endswith("ied") and len(word) > 4:
        return f"{word[:-3]}y"
    if word.endswith(("ses", "xes", "ches", "shes", "sses")):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    if word.endswith("ing") and len(word) > 5:
        stem = word[:-3]
        if len(stem) > 2 and stem[-1] == stem[-2]:
            stem = stem[:-1]
        return stem
    if word.endswith("ed") and len(word) > 4:
        return word[:-2]
    return word


def resolve(
    sentence: str,
    surface: str,
    senses: tuple[SenseRecord, ...],
) -> Resolution:
    """Choose the sense of ``surface`` that the sentence supports."""
    lemma = lemmatise(surface)
    if not senses:
        return Resolution(
            surface=surface,
            lemma=lemma,
            candidates=(),
            chosen=None,
            confidence=AMBIGUOUS_CONFIDENCE,
            reason="词典未收录该词，未判定词义",
        )

    if len(senses) == 1:
        only = senses[0]
        sentence_words = {word.lower() for word in _WORD.findall(sentence)}
        hits = _cue_hits(only, sentence_words)
        if hits > 0:
            return Resolution(
                surface=surface,
                lemma=lemma,
                candidates=(ScoredSense(only, hits, SINGLE_SENSE_CONFIDENCE),),
                chosen=only,
                confidence=SINGLE_SENSE_CONFIDENCE,
                reason="该词形只有一个已知词义，且句中命中线索词",
            )
        # Having only one candidate is not evidence. Without a cue hit in the
        # sentence this is a glossary lookup, so it stays below MIN_CONFIDENCE
        # and `recordable` reports False for every downstream consumer.
        return Resolution(
            surface=surface,
            lemma=lemma,
            candidates=(ScoredSense(only, 0, SINGLE_UNSUPPORTED_CONFIDENCE),),
            chosen=only,
            confidence=SINGLE_UNSUPPORTED_CONFIDENCE,
            reason="该词形只有一条释义且无线索词，置信度低于自动记录门槛，需用户确认",
        )

    sentence_words = {word.lower() for word in _WORD.findall(sentence)}
    scored = [_score(sense, sentence_words) for sense in senses]
    ranked = sorted(scored, key=lambda item: item.hits, reverse=True)

    best, runner_up = ranked[0], ranked[1]
    if best.hits == 0:
        return Resolution(
            surface=surface,
            lemma=lemma,
            candidates=tuple(ranked),
            chosen=None,
            confidence=AMBIGUOUS_CONFIDENCE,
            reason="句中没有任何区分线索，未判定词义",
        )
    if best.hits == runner_up.hits:
        return Resolution(
            surface=surface,
            lemma=lemma,
            candidates=tuple(ranked),
            chosen=None,
            confidence=AMBIGUOUS_CONFIDENCE,
            reason="多个词义获得同等线索支持，未判定词义",
        )

    confidence = min(
        _MAX_CONFIDENCE,
        _BASE_CONFIDENCE
        + _PER_HIT_BONUS * best.hits
        + _PER_MARGIN_BONUS * (best.hits - runner_up.hits),
    )
    chosen_candidates = tuple(
        ScoredSense(item.sense, item.hits, confidence if item is best else 0.0) for item in ranked
    )
    return Resolution(
        surface=surface,
        lemma=lemma,
        candidates=chosen_candidates,
        chosen=best.sense,
        confidence=round(confidence, 2),
        reason=f"命中 {best.hits} 条线索，优于次选 {runner_up.hits} 条",
    )


def _cue_hits(sense: SenseRecord, sentence_words: set[str]) -> int:
    """Count how many cue words of ``sense`` occur in the sentence."""
    hits = 0
    for cue in sense.cues:
        cue_words = cue.lower().split()
        if all(word in sentence_words for word in cue_words):
            hits += 1
    return hits


def _score(sense: SenseRecord, sentence_words: set[str]) -> ScoredSense:
    return ScoredSense(sense, _cue_hits(sense, sentence_words), 0.0)
