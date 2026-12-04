"""Fetch and extract one article from a public web page."""

from __future__ import annotations

import json
import socket
import ssl
from dataclasses import dataclass
from html.parser import HTMLParser
from http.client import HTTPConnection, HTTPSConnection
from ipaddress import ip_address
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import (
    HTTPHandler,
    HTTPRedirectHandler,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)

import trafilatura

MAX_DOWNLOAD_BYTES = 2_000_000
MAX_ARTICLE_CHARS = 120_000
MIN_ARTICLE_CHARS = 160
FETCH_TIMEOUT_SECONDS = 10
READ_CHUNK_BYTES = 64_000
USER_AGENT = "Yuelane/0.1 article importer"


class LinkImportError(RuntimeError):
    """A user-visible failure while validating, fetching or extracting a URL."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ImportedArticle:
    title: str
    text: str
    source: str
    author: str
    original_url: str


def _remaining_seconds(deadline: float) -> float:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise LinkImportError(504, "article_link_timeout", "网页抓取超过 10 秒限制。")
    return remaining


def _bounded_timeout(deadline: float, configured: object) -> float:
    remaining = _remaining_seconds(deadline)
    if isinstance(configured, (int, float)):
        return min(remaining, float(configured))
    return remaining


class _SafeRedirectHandler(HTTPRedirectHandler):
    max_redirections = 5

    def __init__(self, deadline: float) -> None:
        super().__init__()
        self.deadline = deadline

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_public_url(newurl, deadline=self.deadline)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _resolve_public_addresses(hostname: str, port: int) -> list[tuple]:
    try:
        addresses = socket.getaddrinfo(
            hostname,
            port,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as error:
        raise LinkImportError(502, "article_link_unreachable", "无法解析文章链接的域名。") from error
    if not addresses:
        raise LinkImportError(502, "article_link_unreachable", "文章链接没有可用的网络地址。")
    for item in addresses:
        if not ip_address(item[4][0]).is_global:
            raise LinkImportError(422, "article_link_blocked", "出于安全原因，不能导入本机或内网地址。")
    return addresses


def _connect_public_socket(
    host: str,
    port: int,
    timeout: float | None,
    source_address: tuple[str, int] | None,
) -> socket.socket:
    last_error: OSError | None = None
    for family, kind, protocol, _, address in _resolve_public_addresses(host, port):
        candidate = socket.socket(family, kind, protocol)
        try:
            candidate.settimeout(timeout)
            if source_address:
                candidate.bind(source_address)
            candidate.connect(address)
            return candidate
        except OSError as error:
            last_error = error
            candidate.close()
    raise last_error or OSError("No public address could be reached")


class _PublicHTTPConnection(HTTPConnection):
    """Resolve and validate the address used by the connection itself."""

    def __init__(self, host, port=None, *, deadline: float, **kwargs) -> None:
        super().__init__(host, port, **kwargs)
        self.deadline = deadline

    def connect(self) -> None:
        self.sock = _connect_public_socket(
            self.host,
            self.port,
            _bounded_timeout(self.deadline, self.timeout),
            self.source_address,
        )
        if self._tunnel_host:
            self._tunnel()
        self.sock.settimeout(_remaining_seconds(self.deadline))


class _PublicHTTPSConnection(HTTPSConnection):
    def __init__(self, host, port=None, *, deadline: float, **kwargs) -> None:
        super().__init__(host, port, **kwargs)
        self.deadline = deadline

    def connect(self) -> None:
        self.sock = _connect_public_socket(
            self.host,
            self.port,
            _bounded_timeout(self.deadline, self.timeout),
            self.source_address,
        )
        if self._tunnel_host:
            self._tunnel()
        server_hostname = self._tunnel_host or self.host
        self.sock = self._context.wrap_socket(self.sock, server_hostname=server_hostname)
        self.sock.settimeout(_remaining_seconds(self.deadline))


class _PublicHTTPHandler(HTTPHandler):
    def __init__(self, deadline: float) -> None:
        super().__init__()
        self.deadline = deadline

    def http_open(self, req):
        return self.do_open(_PublicHTTPConnection, req, deadline=self.deadline)


class _PublicHTTPSHandler(HTTPSHandler):
    def __init__(self, context: ssl.SSLContext, deadline: float) -> None:
        super().__init__(context=context)
        self._context = context
        self.deadline = deadline

    def https_open(self, req):
        return self.do_open(
            _PublicHTTPSConnection,
            req,
            context=self._context,
            deadline=self.deadline,
        )


def _build_opener(deadline: float):
    return build_opener(
        ProxyHandler({}),
        _SafeRedirectHandler(deadline),
        _PublicHTTPHandler(deadline),
        _PublicHTTPSHandler(ssl.create_default_context(), deadline),
    )


def _validate_public_url(value: str, *, deadline: float | None = None) -> str:
    if deadline is not None:
        _remaining_seconds(deadline)
    try:
        parsed = urlsplit(value)
    except ValueError as error:
        raise LinkImportError(422, "article_link_invalid", "文章链接格式不正确。") from error
    scheme = parsed.scheme.casefold()
    if scheme not in {"http", "https"} or not parsed.hostname:
        raise LinkImportError(422, "article_link_invalid", "只支持 http 或 https 网页链接。")
    if parsed.username or parsed.password:
        raise LinkImportError(422, "article_link_invalid", "文章链接不能包含用户名或密码。")
    try:
        port = parsed.port
    except ValueError as error:
        raise LinkImportError(422, "article_link_invalid", "文章链接端口无效。") from error

    raw_hostname = parsed.hostname.rstrip(".").casefold()
    try:
        hostname = str(ip_address(raw_hostname))
    except ValueError:
        try:
            hostname = raw_hostname.encode("idna").decode("ascii")
        except UnicodeError as error:
            raise LinkImportError(422, "article_link_invalid", "文章链接的域名无效。") from error
    if not hostname:
        raise LinkImportError(422, "article_link_invalid", "文章链接的域名无效。")
    default_port = 443 if scheme == "https" else 80
    _resolve_public_addresses(hostname, port or default_port)
    if deadline is not None:
        _remaining_seconds(deadline)

    authority = f"[{hostname}]" if ":" in hostname else hostname
    if port is not None and port != default_port:
        authority = f"{authority}:{port}"
    path = parsed.path or "/"
    if len(path) > 1:
        path = path.rstrip("/") or "/"
    clean = urlunsplit((scheme, authority, path, parsed.query, ""))
    if len(clean) > 2048:
        raise LinkImportError(422, "article_link_invalid", "文章链接过长。")
    return clean


def _set_response_timeout(response, timeout: float) -> None:
    stream = getattr(response, "fp", None)
    raw = getattr(stream, "raw", None)
    connection = getattr(response, "_sock", None) or getattr(raw, "_sock", None)
    if connection is not None and hasattr(connection, "settimeout"):
        connection.settimeout(timeout)


def _download_html(url: str) -> tuple[str, str]:
    deadline = monotonic() + FETCH_TIMEOUT_SECONDS
    safe_url = _validate_public_url(url, deadline=deadline)
    opener = _build_opener(deadline)
    request = Request(
        safe_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en,zh-CN;q=0.8",
        },
    )
    try:
        timeout = _bounded_timeout(deadline, FETCH_TIMEOUT_SECONDS)
        with opener.open(request, timeout=timeout) as response:
            final_url = _validate_public_url(response.geturl(), deadline=deadline)
            content_type = response.headers.get_content_type().lower()
            if content_type not in {"text/html", "application/xhtml+xml"}:
                raise LinkImportError(422, "article_link_content_type", "链接不是网页文章。")
            declared_length = response.headers.get("Content-Length")
            if declared_length and int(declared_length) > MAX_DOWNLOAD_BYTES:
                raise LinkImportError(413, "article_link_too_large", "网页内容超过 2 MB 限制。")
            body = bytearray()
            read = getattr(response, "read1", None) or response.read
            while len(body) <= MAX_DOWNLOAD_BYTES:
                remaining = _remaining_seconds(deadline)
                _set_response_timeout(response, remaining)
                chunk = read(min(READ_CHUNK_BYTES, MAX_DOWNLOAD_BYTES + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            if len(body) > MAX_DOWNLOAD_BYTES:
                raise LinkImportError(413, "article_link_too_large", "网页内容超过 2 MB 限制。")
            charset = response.headers.get_content_charset() or "utf-8"
    except LinkImportError:
        raise
    except (TimeoutError, socket.timeout) as error:
        raise LinkImportError(504, "article_link_timeout", "网页抓取超过 10 秒限制。") from error
    except (HTTPError, URLError, ValueError) as error:
        raise LinkImportError(502, "article_link_unreachable", "网页暂时无法访问。") from error

    try:
        html = bytes(body).decode(charset, errors="replace")
    except LookupError:
        html = body.decode("utf-8", errors="replace")
    return html, final_url


def _clean_text(title: str, text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and lines[0].casefold() == title.casefold():
        lines.pop(0)
    return "\n\n".join(lines).strip()


def _metadata_value(metadata: dict, *keys: str) -> str:
    for key in keys:
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


class _MetaAuthorParser(HTMLParser):
    """Read author metadata that article extractors do not consistently expose."""

    def __init__(self) -> None:
        super().__init__()
        self.author = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.casefold() != "meta" or self.author:
            return
        values = {key.casefold(): value for key, value in attrs}
        name = (
            values.get("name")
            or values.get("property")
            or values.get("itemprop")
            or ""
        ).casefold()
        content = values.get("content") or ""
        if name in {"author", "article:author", "og:author"} and content.strip():
            self.author = " ".join(content.split())[:120]


def _extract_meta_author(html: str) -> str:
    parser = _MetaAuthorParser()
    parser.feed(html)
    return parser.author


def fetch_and_extract(url: str) -> ImportedArticle:
    """Download a public HTML page and return normalized article content."""
    html, final_url = _download_html(url)
    extracted = trafilatura.extract(
        html,
        output_format="json",
        with_metadata=True,
        include_comments=False,
        include_tables=False,
        favor_precision=True,
        url=final_url,
    )
    if not extracted:
        raise LinkImportError(
            422,
            "article_extraction_failed",
            "没有从网页中识别出正文；可以切换到「粘贴原文」。",
        )
    try:
        metadata = json.loads(extracted)
    except json.JSONDecodeError as error:
        raise LinkImportError(502, "article_extraction_failed", "网页正文解析失败。") from error

    hostname = urlsplit(final_url).hostname or "web"
    source = (
        _metadata_value(metadata, "source-hostname", "hostname") or hostname
    ).removeprefix("www.")
    title = _metadata_value(metadata, "title")[:180] or source
    author = (_metadata_value(metadata, "author") or _extract_meta_author(html))[:120]
    text = _clean_text(title, _metadata_value(metadata, "text"))
    if len(text) < MIN_ARTICLE_CHARS:
        raise LinkImportError(
            422,
            "article_extraction_failed",
            "识别出的正文过短，可能是摘要页或非文章页面。",
        )
    if len(text) > MAX_ARTICLE_CHARS:
        raise LinkImportError(413, "article_text_too_large", "文章正文超过 12 万字符限制。")
    return ImportedArticle(
        title=title,
        text=text,
        source=source[:120],
        author=author,
        original_url=final_url,
    )
