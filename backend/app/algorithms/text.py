"""Small deterministic text primitives shared by the learning features."""

import re
from collections.abc import Iterable

SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“‘])")
NUMBER_PATTERN = re.compile(r"(?<![\w.])(?:\d+(?:[.,]\d+)?%?)(?![\w.])")
WORD_PATTERN = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "but",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "for",
    "from",
    "had",
    "has",
    "have",
    "he",
    "her",
    "his",
    "how",
    "if",
    "in",
    "is",
    "it",
    "its",
    "may",
    "might",
    "more",
    "most",
    "not",
    "of",
    "on",
    "or",
    "our",
    "should",
    "that",
    "the",
    "their",
    "them",
    "there",
    "these",
    "they",
    "this",
    "those",
    "to",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "will",
    "with",
    "would",
    "you",
}


def split_sentences(text: str) -> list[str]:
    """Split English prose while retaining punctuation."""
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    return [part.strip() for part in SENTENCE_BOUNDARY.split(normalized) if part.strip()]


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Return sentence ranges in the original text for position-aware readers."""
    spans = []
    start = 0
    for boundary in SENTENCE_BOUNDARY.finditer(text):
        spans.append((start, boundary.start()))
        start = boundary.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def extract_numbers(text: str) -> list[str]:
    return NUMBER_PATTERN.findall(text)


def words(text: str) -> list[str]:
    return WORD_PATTERN.findall(text)


def content_words(text: str) -> set[str]:
    return {
        word.lower()
        for word in words(text)
        if len(word) > 2 and word.lower() not in STOPWORDS
    }


def unique_preserving_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result
