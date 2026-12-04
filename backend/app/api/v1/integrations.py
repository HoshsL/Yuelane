"""Routes for reading features that need an external provider."""

from urllib.error import HTTPError, URLError

from fastapi import APIRouter

from app.api.errors import raise_api_error
from app.schemas.article import ArticleDetail
from app.schemas.integrations import (
    ContextExplanation, ContextExplanationRequest, LinkRequest, SourcePreview,
)
from app.services import article_feeds

router = APIRouter(prefix="/integrations", tags=["integration contracts"])


@router.post(
    "/articles/import-link", response_model=ArticleDetail,
    responses={501: {"description": "Article link importer is unavailable"}},
)
def import_link(_payload: LinkRequest) -> None:
    raise_api_error(501, "article_link_unavailable", "链接导入暂未接入。可以切换到「粘贴原文」。")


@router.post(
    "/sources/preview",
    response_model=SourcePreview,
    responses={
        422: {"description": "The address is not a usable feed"},
        502: {"description": "The source could not be reached"},
    },
)
def preview_source(payload: LinkRequest) -> SourcePreview:
    """Describe a reader-supplied feed before it is subscribed.

    Nothing is stored here: the caller shows the name so the reader can decide,
    and subscription happens elsewhere.
    """
    url = str(payload.url)
    try:
        title, _entries = article_feeds.preview_feed(url)
    except article_feeds.SourceUnresolvedError:
        raise_api_error(502, "source_unreachable", "无法解析该地址的域名，请检查拼写")
    except article_feeds.BlockedSourceError as error:
        raise_api_error(422, "source_url_not_allowed", str(error))
    except HTTPError as error:
        if 300 <= error.code < 400:
            raise_api_error(422, "source_redirected", "该地址发生重定向，请填写重定向后的最终地址")
        raise_api_error(502, "source_unreachable", f"该地址返回 {error.code}，无法读取")
    except (URLError, TimeoutError, OSError):
        raise_api_error(502, "source_unreachable", "无法访问该地址，请检查网络后重试")
    except article_feeds.NotAFeedError as error:
        raise_api_error(422, "source_not_a_feed", str(error))
    except ValueError:
        # Unexpected parsing failures keep their details out of the response.
        raise_api_error(422, "source_not_a_feed", "无法读取该地址的内容")
    return SourcePreview(url=payload.url, source=title)


@router.post(
    "/ai/context-explanation", response_model=ContextExplanation,
    responses={501: {"description": "Context explanation provider is unavailable"}},
)
def explain_context(_payload: ContextExplanationRequest) -> None:
    raise_api_error(501, "context_provider_unavailable", "AI 语境解释暂未接入。词典释义和本地句子结构仍可用。")
