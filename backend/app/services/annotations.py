"""Reader annotations, saved sentences and local glossary helpers."""

import re
from uuid import UUID, uuid5

from app.algorithms import lexidna
from app.providers.dictionary import get_dictionary_provider
from app.services.articles import SENTENCE_NAMESPACE

WORD = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*")


def sentence_id(article_uid: UUID, paragraph_index: int, sentence_index: int) -> UUID:
    """Derive the same sentence id the reading and differentiation modules use."""
    return uuid5(
        SENTENCE_NAMESPACE,
        f"{article_uid}:{paragraph_index}:{sentence_index}",
    )


def has_gloss(surface: str) -> bool:
    """Whether the local dictionary knows this surface form."""
    provider = get_dictionary_provider()
    return bool(provider.lookup(lexidna.lemmatise(surface)))


def glossary_words(texts: list[str]) -> list[str]:
    """Surfaces in the article that the local dictionary can explain."""
    surfaces: set[str] = set()
    for text in texts:
        for match in WORD.finditer(text):
            surface = match.group()
            if has_gloss(surface):
                surfaces.add(surface.lower())
    return sorted(surfaces)


def translate_sentence(sentence: str) -> tuple[str, str]:
    """Build a local, word-by-word gloss without any online provider.

    This is deliberately presented as a glossary aid, not a fluent translation:
    the dictionary gives sense-level definitions and knows nothing of syntax.
    """
    provider = get_dictionary_provider()
    pairs: list[str] = []
    known = 0
    for match in WORD.finditer(sentence):
        surface = match.group()
        senses = provider.lookup(lexidna.lemmatise(surface))
        if senses:
            known += 1
            meaning = senses[0].definition_zh.split("；")[0].strip()
            pairs.append(f"{surface}={meaning or senses[0].definition_zh}")
    if not pairs:
        return "", "本地词典未收录这句话中的词，请收词后自己补充释义。"
    note = (
        f"本地词义串译：{known} 个词来自离线词典，按词排列，不替代完整翻译。"
    )
    return " · ".join(pairs[:60]), note
