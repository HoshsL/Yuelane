"""Routes for reading features that require external providers."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import current_user_id
from app.api.errors import raise_api_error
from app.db.session import get_db
from app.models.user import User
from app.providers.ai import AIProviderError
from app.schemas.article import ArticleDetail
from app.schemas.integrations import (
    ContextExplanation, ContextExplanationRequest, LinkRequest, SourcePreview,
)
from app.services import ai_context

router = APIRouter(prefix="/integrations", tags=["integration contracts"])


@router.post(
    "/articles/import-link", response_model=ArticleDetail,
    responses={501: {"description": "Article link importer is unavailable"}},
)
def import_link(_payload: LinkRequest) -> None:
    raise_api_error(501, "article_link_unavailable", "链接导入暂未接入。可以切换到「粘贴原文」。")


@router.post(
    "/sources/preview", response_model=SourcePreview,
    responses={501: {"description": "Source preview provider is unavailable"}},
)
def preview_source(_payload: LinkRequest) -> None:
    raise_api_error(501, "source_preview_unavailable", "自定义来源暂未接入。可以继续使用已有订阅源。")


@router.post(
    "/ai/context-explanation",
    response_model=ContextExplanation,
    responses={
        503: {"description": "No AI endpoint is configured"},
        502: {"description": "The AI provider failed"},
    },
)
def explain_context(
    payload: ContextExplanationRequest,
    session: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> ContextExplanation:
    """Explain a word inside its sentence, using the configured provider.

    Without an AI endpoint the route says so explicitly; the reader keeps the
    dictionary gloss and local sentence structure either way.
    """
    user = session.get(User, user_id)
    ai_settings = (user.settings or {}).get("ai") if user is not None else None
    try:
        result = ai_context.explain_context(
            session,
            ai_settings=ai_settings,
            sentence=payload.sentence,
            surface=payload.surface,
            sense_key=payload.sense_key,
        )
    except ai_context.AINotConfiguredError:
        raise_api_error(
            503,
            "ai_not_configured",
            "未配置 AI 服务：请在 .env 设置 YUELANE_AI_BASE_URL、YUELANE_AI_API_KEY、YUELANE_AI_MODEL。",
        )
    except AIProviderError:
        raise_api_error(502, "ai_unavailable", "AI 服务暂时不可用，请稍后重试。")
    return ContextExplanation(**result)
