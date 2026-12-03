"""Estimate English text difficulty from sentence structure and word length."""

from collections.abc import Iterable

from app.algorithms.text import split_sentences, words


def difficulty_score(paragraphs: Iterable[str]) -> int | None:
    lengths = [
        [len(word) for word in words(sentence)]
        for paragraph in paragraphs
        for sentence in split_sentences(paragraph)
    ]
    sentence_count = sum(bool(sentence) for sentence in lengths)
    word_count = sum(map(len, lengths))
    if not word_count:
        return None
    long_words = sum(length >= 7 for sentence in lengths for length in sentence)
    average_length = word_count / sentence_count
    return min(100, round(average_length * 1.5 + 100 * long_words / word_count))


def difficulty_band(score: int) -> str:
    if score < 35:
        return "easy"
    if score < 60:
        return "intermediate"
    return "advanced"
