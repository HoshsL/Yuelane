"""Apply the same article ownership rules to integer and UUID references."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.core.config import get_settings
from app.models.article import Article
from app.repositories.articles import article_scope


def visible_article(
    session: Session, *, user_id: int, reference: int | UUID,
) -> Article:
    identifier = Article.id == reference if isinstance(reference, int) else Article.uid == reference
    article = session.scalar(select(Article).where(identifier, article_scope(user_id)))
    if article is None:
        raise_api_error(404, "article_not_found", "未找到这篇文章")
    return article


def require_hosted_article(session: Session, *, user_id: int, reference: int | UUID) -> None:
    if get_settings().auth_required:
        visible_article(session, user_id=user_id, reference=reference)
