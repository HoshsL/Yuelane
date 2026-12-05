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

