import fixture from "./fixtures/edition_v1.json";
import type { Article, ArticleCover, ArticleSummary, ImportFields, ReadingPosition, Topic } from "../src/lib/articles";

function cover(src: URL, small: URL, alt: string): ArticleCover {
  return { src: src.href, srcSet: small.href + " 636w, " + src.href + " 1104w", alt };
}

const covers: Record<string, ArticleCover> = {
  "low-tide": cover(
    new URL("./covers/low-tide.webp", import.meta.url),
    new URL("./covers/low-tide-small.webp", import.meta.url),
    "退潮后的岩岸，一条深绿色水道穿过裸露的石面",
  ),
  "reading-room": cover(
    new URL("./covers/reading-room.webp", import.meta.url),
    new URL("./covers/reading-room-small.webp", import.meta.url),
    "图书馆阅览室的木桌、书架和透进自然光的窗户",
  ),
};

const unread = { paragraph_index: 0, paragraph_offset: 0, fraction: 0, bookmarked: false };
const records = new Map<number, Article>();
const editorial: number[] = [];

for (const sample of fixture) {
  const id = records.size + 1;
  editorial.push(id);
  records.set(id, {
    ...sample,
    id,
    source: "测试读本（Mock）",
    topic: sample.topic as Topic,
    cover: sample.cover_key ? covers[sample.cover_key] : undefined,
    reading: { ...unread },
    paragraphs: sample.paragraphs.map((text, position) => ({ text, position })),
  });
}

function summary({ paragraphs: _paragraphs, ...article }: Article): ArticleSummary {
  return article;
}

function respond(body: unknown, status = 200) {
  return Response.json(body, { status });
}

function mockImport(data: ImportFields) {
  const title = data.title.trim();
  const text = data.text.trim().replace(/\r\n?/g, "\n");
  if (!title || !text) return respond({ detail: "invalid_article" }, 422);
  const id = records.size + 1;
  const article: Article = {
    id, title, topic: data.topic, source: data.source.trim() || null, author: data.author.trim() || null,
    intro: null, cover_key: null, reading: { ...unread },
    reading_minutes: Math.max(1, Math.ceil(text.split(/\s+/).length / 220)),
    paragraphs: text.split(/\n[ \t]*\n+/).filter((part) => part.trim()).map((part, position) => ({
      position, text: part.trim().replace(/[ \t]*\n[ \t]*/g, " "),
    })),
  };
  records.set(id, article);
  return respond(article, 201);
}

export function mockArticles(path: string, options?: RequestInit) {
  options?.signal?.throwIfAborted();
  const query = new URL("/articles" + path, "http://mock.invalid").searchParams;
  const route = path.split("?", 1)[0];
  const method = options?.method ?? "GET";
  if (route === "/editorial" && method === "GET") {
    const [featured, ...picks] = editorial.map((id) => summary(records.get(id)!));
    return respond({ featured: featured ?? null, picks });
  }
  if (route === "") {
    if (method === "POST") return mockImport(JSON.parse(String(options?.body)) as ImportFields);
    const topic = query.get("topic");
    const onlyBookmarks = query.get("bookmarked") === "true";
    const term = query.get("q")?.trim().toLowerCase();
    const offset = Number(query.get("offset") ?? 0);
    const pageSize = 8;
    const filtered = [...records.values()].reverse().filter((article) =>
      (!topic || article.topic === topic)
      && (!onlyBookmarks || article.reading.bookmarked)
      && (!term || [article.title, article.source, article.author].some((value) => value?.toLowerCase().includes(term))),
    );
    return respond({ items: filtered.slice(offset, offset + pageSize).map(summary), has_more: filtered.length > offset + pageSize });
  }

  const match = /^\/(\d+)(?:\/(bookmark|progress))?$/.exec(route);
  const article = match ? records.get(Number(match[1])) : undefined;
  if (!article || !match) return respond({ detail: "article_not_found" }, 404);
  if (!match[2] && method === "GET") return respond(article);
  if (method === "PUT" && match[2] === "bookmark") {
    article.reading.bookmarked = (JSON.parse(String(options?.body)) as { bookmarked: boolean }).bookmarked;
    return respond(article.reading);
  }
  if (method === "PUT" && match[2] === "progress") {
    const position = JSON.parse(String(options?.body)) as ReadingPosition;
    if (!article.paragraphs[position.paragraph_index]) return respond({ detail: "paragraph_not_found" }, 422);
    article.reading = { ...article.reading, ...position };
    return respond(article.reading);
  }
  return respond({ detail: "method_not_allowed" }, 405);
}
