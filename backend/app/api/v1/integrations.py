"""Reserved routes for reading features that require external providers."""

from fastapi import APIRouter

from app.api.errors import raise_api_error
from app.schemas.article import ArticleDetail
from app.schemas.integrations import (
    ContextExplanation, ContextExplanationRequest, LinkRequest, SourcePreview,
)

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
    "/ai/context-explanation", response_model=ContextExplanation,
    responses={501: {"description": "Context explanation provider is unavailable"}},
)
def explain_context(_payload: ContextExplanationRequest) -> None:
    raise_api_error(501, "context_provider_unavailable", "AI 语境解释暂未接入。词典释义和本地句子结构仍可用。")
