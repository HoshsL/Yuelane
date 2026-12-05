"""Import full-text RSS and Atom entries from configured publication feeds."""

import ipaddress
import socket
import ssl
from html.parser import HTMLParser
from time import monotonic
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from xml.etree import ElementTree as ET

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import OnlineFeed
from app.models.article import Article
from app.schemas.article import ArticleImport, Origin
from app.services import reading_integration, link_import
from app.services.articles import prepare_article, reading_sentences

ATOM = "{http://www.w3.org/2005/Atom}"
RSS_CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
MEDIA = "{http://search.yahoo.com/mrss/}"
MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 20
MAX_COVER_BYTES = 2048


class BlockedSourceError(ValueError):
    """A user-supplied source points somewhere the server must not fetch."""


class SourceUnresolvedError(ValueError):
    """A user-supplied source host could not be resolved at all."""


class NotAFeedError(ValueError):
    """The fetched document is not a usable RSS or Atom feed."""


def _is_public(address: str) -> bool:
    parsed = ipaddress.ip_address(address)
    return parsed.is_global


def _ensure_public_url(url: str) -> None:
    """Reject addresses that would make the server reach its own network.

    A subscriber can type any URL, so resolving the host and checking every
    address is the only way to keep loopback, private and link-local targets out
    of reach.
    """
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise BlockedSourceError("仅支持 http 或 https 地址")
    if parts.username or parts.password:
        raise BlockedSourceError("地址中不能包含用户名或密码")
    try:
        infos = socket.getaddrinfo(parts.hostname, None)
    except OSError as error:
        raise SourceUnresolvedError("无法解析该地址的域名") from error
    for info in infos:
        if not _is_public(info[4][0]):
            raise BlockedSourceError("该地址指向内网或保留地址，无法抓取")


def _ensure_public_peer(response) -> None:
    """Re-check the address the connection actually reached.

    Validating only the DNS answer leaves a rebinding window: the name can
    resolve differently between the check and the request. Reading the peer
    address of the established socket closes that window.
    """
    try:
        peer = response.fp.raw._sock.getpeername()[0]
    except (AttributeError, OSError):
        return
    try:
        if not _is_public(peer):
            raise BlockedSourceError("该地址实际连接到内网或保留地址，已拒绝")
    except ValueError as error:
        raise BlockedSourceError("无法确认目标地址，已拒绝") from error

# urllib identifies itself as "Python-urllib/x.y", which several publishers block
# outright. The compatible-bot form is the polite convention: it identifies the
# reader without pretending to be a browser.
FEED_USER_AGENT = "Mozilla/5.0 (compatible; Yuelane/0.2; RSS reader)"


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _ArticleText(HTMLParser):
    blocks = {"article", "blockquote", "br", "div", "h1", "h2", "h3", "h4", "li", "p", "section"}
    hidden = {"script", "style", "noscript"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.suppressed = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.hidden:
            self.suppressed += 1
        if tag in self.blocks and not self.suppressed:
            self.parts.append("\n\n")

    def handle_endtag(self, tag):
        if tag in self.hidden:
            self.suppressed = max(0, self.suppressed - 1)
        if tag in self.blocks and not self.suppressed:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if not self.suppressed:
            self.parts.append(data)

    def text(self) -> str:
        return "\n\n".join(part for block in "".join(self.parts).split("\n\n") if (part := " ".join(block.split())))


class _EntryImage(HTMLParser):
    """Keep the first content image large enough to act as a cover."""

    def __init__(self):
        super().__init__()
        self.source = ""

    def handle_starttag(self, tag, attrs):
        if self.source or tag != "img":
            return
        values = dict(attrs)
        source = (values.get("src") or values.get("data-src") or values.get("data-lazy-src") or "").strip()
        if not source or source.startswith("data:"):
            return
        width, height = values.get("width", ""), values.get("height", "")
        if width.isdigit() and int(width) < 200:
            return
        if height.isdigit() and int(height) < 120:
            return
        lowered = source.lower()
        if any(marker in lowered for marker in ("pixel.", "spacer.", "tracker.", "1x1.", "blank.gif")):
            return
        self.source = source


def _cover_url(value: str, base: str) -> str | None:
    if not value:
        return None
    candidate = urljoin(base, value.strip())
    try:
        parsed = urlsplit(candidate)
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or len(candidate) > MAX_COVER_BYTES:
        return None
    return candidate


def _entry_cover(entry, atom: bool, html: str, base: str) -> str | None:
    candidates: list[str] = []
    if atom:
        for link in entry.findall(f"{ATOM}link"):
            if link.get("rel") == "enclosure" and (link.get("type") or "").startswith("image/"):
                candidates.append(link.get("href", ""))
    else:
        for enclosure in entry.findall("enclosure"):
            if (enclosure.get("type") or "").startswith("image/"):
                candidates.append(enclosure.get("url", ""))
    for node in entry.findall(f"{MEDIA}content"):
        if node.get("medium") == "image" or (node.get("type") or "").startswith("image/"):
            candidates.append(node.get("url", ""))
    for node in entry.findall(f"{MEDIA}thumbnail"):
        candidates.append(node.get("url", ""))
    for candidate in candidates:
        resolved = _cover_url(candidate, base)
        if resolved:
            return resolved
    if html:
        parser = _EntryImage()
        parser.feed(html)
        parser.close()
        return _cover_url(parser.source, base)
    return None


def _fetch_feed(url: str) -> str:
    _ensure_public_url(url)
    deadline = monotonic() + 6
    request = Request(
        url,
        headers={
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
            "User-Agent": FEED_USER_AGENT,
        },
    )
    opener = build_opener(
        ProxyHandler({}), _NoRedirects(),
        link_import._PublicHTTPHandler(deadline),
        link_import._PublicHTTPSHandler(ssl.create_default_context(), deadline),
    )
    try:
        with opener.open(request, timeout=6) as response:
            _ensure_public_peer(response)
            payload = bytearray()
            read = getattr(response, "read1", None) or response.read
            while len(payload) <= MAX_FEED_BYTES:
                remaining = link_import._remaining_seconds(deadline)
                link_import._set_response_timeout(response, remaining)
                chunk = read(min(64_000, MAX_FEED_BYTES + 1 - len(payload)))
                if not chunk:
                    break
                payload.extend(chunk)
    except link_import.LinkImportError as error:
        if error.status_code == 422:
            raise BlockedSourceError("该地址实际解析到内网或保留地址，已拒绝") from error
        raise SourceUnresolvedError("无法连接该来源") from error
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError("Feed exceeded the maximum size")
    return bytes(payload).decode("utf-8-sig")


def preview_feed(url: str) -> tuple[str, int]:
    """Validate a reader-supplied feed URL and describe it.

    Returns the publication title and the number of entries found. Nothing is
    stored: the caller shows the result so the reader can decide whether to
    subscribe.
    """
    _ensure_public_url(url)
    payload = _fetch_feed(url)
    if "<!DOCTYPE" in payload.upper():
        raise NotAFeedError("不支持包含文档类型声明的内容")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as error:
        raise NotAFeedError("该地址不是可解析的 RSS 或 Atom 源") from error

    if root.tag == f"{ATOM}feed":
        title = (root.findtext(f"{ATOM}title") or "").strip()
        entries = root.findall(f"{ATOM}entry")
    else:
        channel = root.find("channel")
        if channel is None:
            raise NotAFeedError("该地址不是 RSS 或 Atom 源")
        title = (channel.findtext("title") or "").strip()
        entries = channel.findall("item")

    if not entries:
        raise NotAFeedError("该源没有可用条目")
    return title or (urlsplit(url).hostname or "自定义来源"), len(entries)


def _feed_articles(feed: OnlineFeed) -> list[Article]:
    url = str(feed.url)
    payload = _fetch_feed(url)
    if "<!DOCTYPE" in payload.upper():
        raise ValueError("Document type declarations are unsupported")
    root = ET.fromstring(payload)
    atom = root.tag == f"{ATOM}feed"
    entries = root.findall(f"{ATOM}entry" if atom else "./channel/item")
    found = []
    for entry in entries[:MAX_ENTRIES]:
        if atom:
            link = next((value.get("href", "") for value in entry.findall(f"{ATOM}link")
                         if value.get("rel", "alternate") == "alternate"), "")
            title = entry.findtext(f"{ATOM}title", "").strip()
            author = entry.findtext(f"{ATOM}author/{ATOM}name", "").strip()
            content = entry.find(f"{ATOM}content")
        else:
            link = entry.findtext("link", "").strip()
            title = entry.findtext("title", "").strip()
            author = entry.findtext("{http://purl.org/dc/elements/1.1/}creator", "").strip()
            content = entry.find(f"{RSS_CONTENT}encoded")
        if not (title and link and content is not None):
            continue
        original = urljoin(url, link)
        try:
            parsed = urlsplit(original)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or len(original) > 2048:
                continue
        except ValueError:
            continue
        if atom and content.get("type", "text") == "text":
            html = ""
            text = (content.text or "").strip()
        else:
            html = "".join(ET.tostring(child, encoding="unicode") for child in content) if len(content) else content.text or ""
            parser = _ArticleText()
            parser.feed(html)
            parser.close()
            text = parser.text()
        if not text or len(text) > 120_000:
            continue
        article = prepare_article(ArticleImport(
            title=title[:180], text=text, topic=feed.topic, source=feed.source, author=author[:120],
        ))
        article.origin = Origin.ONLINE.value
        if feed.difficulty:
            article.difficulty = feed.difficulty.value
        article.original_url = original
        article.intro = article.paragraphs[0].text[:170].strip()
        article.cover_url = _entry_cover(entry, atom, html, original)
        found.append(article)
    return found


def refresh_feeds(db: Session, feeds: list[OnlineFeed]) -> tuple[int, int]:
    added = failed = 0
    for feed in feeds:
        try:
            incoming = _feed_articles(feed)
        except (OSError, ValueError, ET.ParseError):
            failed += 1
            continue
        for article in reversed(incoming):
            existing = db.scalar(select(Article).where(Article.original_url == article.original_url))
            if existing is not None:
                if existing.cover_url is None and article.cover_url:
                    existing.cover_url = article.cover_url
                continue
            db.add(article)
            try:
                db.flush()
                reading_integration.index_article_sentences(
                    db, article_id=article.uid, sentences=reading_sentences(article)
                )
                db.commit()
            except IntegrityError:
                db.rollback()
                if db.scalar(select(Article.id).where(Article.original_url == article.original_url)) is None:
                    raise
            else:
                added += 1
        db.commit()
    return added, failed
