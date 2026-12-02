"""Import full-text RSS and Atom entries from configured publication feeds."""

from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import OnlineFeed
from app.models.article import Article
from app.schemas.article import ArticleImport, Origin
from app.services import reading_integration
from app.services.articles import prepare_article, reading_sentences

ATOM = "{http://www.w3.org/2005/Atom}"
RSS_CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 20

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


def _fetch_feed(url: str) -> str:
    request = Request(
        url,
        headers={
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
            "User-Agent": FEED_USER_AGENT,
        },
    )
    with build_opener(_NoRedirects()).open(request, timeout=6) as response:
        payload = response.read(MAX_FEED_BYTES + 1)
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError("Feed exceeded the maximum size")
    return payload.decode("utf-8-sig")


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
            text = (content.text or "").strip()
        else:
            parser = _ArticleText()
            parser.feed("".join(ET.tostring(child, encoding="unicode") for child in content) if len(content) else content.text or "")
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
            if db.scalar(select(Article.id).where(Article.original_url == article.original_url)) is not None:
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
    return added, failed
