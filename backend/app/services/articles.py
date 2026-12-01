"""Prepare imports without fetching external content."""

import re
from math import ceil

from app.models.article import Article, LocalReadingState, Paragraph
from app.schemas.article import ArticleImport

WORD = re.compile(r"[A-Za-z0-9]+(?:[’'-][A-Za-z0-9]+)*")
PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n+")


def prepare_article(data: ArticleImport) -> Article:
    text = data.text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = [part.strip() for part in PARAGRAPH_BREAK.split(text) if part.strip()]
    paragraphs = [
        Paragraph(position=index, text=re.sub(r"[ \t]*\n[ \t]*", " ", part))
        for index, part in enumerate(blocks)
    ]
    return Article(
        title=data.title,
        source=data.source or None,
        author=data.author or None,
        topic=data.topic.value,
        reading_minutes=max(1, ceil(len(WORD.findall(text)) / 220)),
        paragraphs=paragraphs,
        reading=LocalReadingState(),
    )
