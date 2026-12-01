import fixture from "./fixtures/edition_v1.json";
import type { Article, ArticleCover, ArticleGroup, ArticleSummary, Difficulty, ImportFields, ReadingPosition, Topic } from "../src/lib/articles";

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
const groups: ArticleGroup[] = [{ id: 1, name: "周末阅读" }];
const difficulties: Difficulty[] = ["easy", "intermediate", "intermediate", "advanced"];
const readingOrder = [3, 2];

for (const sample of fixture) {
  const id = records.size + 1;
  editorial.push(id);
  records.set(id, {
    ...sample,
    id,
    origin: "online",
    difficulty: difficulties[id - 1] ?? null,
    original_url: null,
    group_id: null,
    has_history: readingOrder.includes(id),
    source: "测试读本（Mock）",
    topic: sample.topic as Topic,
    cover: sample.cover_key ? covers[sample.cover_key] : undefined,
    reading: { ...unread, fraction: id === 2 ? 0.42 : id === 3 ? 1 : 0, bookmarked: id === 2 },
    paragraphs: sample.paragraphs.map((text, position) => ({ text, position })),
  });
}

for (const [title, groupId] of [["A Note from the Train Window", 1], ["The Small Ritual of Making Tea", null]] as const) {
  const id = records.size + 1;
  records.set(id, {
    id, title, origin: "imported", difficulty: null, original_url: null, group_id: groupId,
    has_history: false, source: "测试读本（Mock）", author: null, topic: "uncategorized",
    intro: null, cover_key: null, reading_minutes: 1, reading: { ...unread },
    paragraphs: [{ position: 0, text: "This short sample shows how an imported article appears in the personal library." }],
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
    origin: "imported", difficulty: null, original_url: null, group_id: null, has_history: false,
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
  if (route === "/discovery" && method === "GET") {
    const next = readingOrder.slice().reverse().map((id) => records.get(id)!).find(({ reading }) => reading.fraction > 0 && reading.fraction < 1);
    const selected = editorial.find((id) => id !== next?.id);
    return respond({ recommended: selected ? summary(records.get(selected)!) : null, continuation: next ? summary(next) : null, feeds_configured: true });
  }
  if (route === "/online/refresh" && method === "POST") return respond({ added: 0, failed: 0 });
  if (route === "/groups") {
    if (method === "GET") return respond(groups);
    const { name } = JSON.parse(String(options?.body)) as { name: string };
    const trimmed = name.trim();
    if (!trimmed || trimmed.length > 48) return respond({ detail: "invalid_group" }, 422);
    if (groups.some((group) => group.name === trimmed)) return respond({ detail: "group_already_exists" }, 409);
    const created = { id: groups.length + 1, name: trimmed };
    groups.push(created);
    return respond(created, 201);
  }
  if (route === "") {
    if (method === "POST") return mockImport(JSON.parse(String(options?.body)) as ImportFields);
    const topic = query.get("topic");
    const origin = query.get("origin");
    const difficulty = query.get("difficulty");
    const duration = query.get("duration");
    const groupId = query.get("group_id");
    const onlyBookmarks = query.get("bookmarked") === "true";
    const term = query.get("q")?.trim().toLowerCase();
    const offset = Number(query.get("offset") ?? 0);
    const pageSize = Number(query.get("limit") ?? 8);
    const filtered = [...records.values()].reverse().filter((article) =>
      (!topic || article.topic === topic)
      && (!origin || article.origin === origin)
      && (!difficulty || article.difficulty === difficulty)
      && (!duration || duration === (article.reading_minutes < 5 ? "short" : article.reading_minutes <= 10 ? "medium" : "long"))
      && (groupId === null || (article.origin === "imported" && (article.group_id ?? 0) === Number(groupId)))
      && (!onlyBookmarks || article.reading.bookmarked)
      && (!term || [article.title, article.source, article.author].some((value) => value?.toLowerCase().includes(term))),
    );
    return respond({ items: filtered.slice(offset, offset + pageSize).map(summary), has_more: filtered.length > offset + pageSize });
  }

  const match = /^\/(\d+)(?:\/(bookmark|progress|group))?$/.exec(route);
  const article = match ? records.get(Number(match[1])) : undefined;
  if (!article || !match) return respond({ detail: "article_not_found" }, 404);
  if (!match[2] && method === "GET") return respond(article);
  if (method === "PUT" && match[2] === "group") {
    const { group_id } = JSON.parse(String(options?.body)) as { group_id: number | null };
    if (article.origin !== "imported") return respond({ detail: "imported_articles_only" }, 422);
    if (group_id !== null && !groups.some(({ id }) => id === group_id)) return respond({ detail: "group_not_found" }, 404);
    article.group_id = group_id;
    return respond(summary(article));
  }
  if (method === "PUT" && match[2] === "bookmark") {
    article.reading.bookmarked = (JSON.parse(String(options?.body)) as { bookmarked: boolean }).bookmarked;
    return respond(article.reading);
  }
  if (method === "PUT" && match[2] === "progress") {
    const { paragraph_index, paragraph_offset, fraction } = JSON.parse(String(options?.body)) as ReadingPosition;
    if (!article.paragraphs[paragraph_index]) return respond({ detail: "paragraph_not_found" }, 422);
    article.reading = { ...article.reading, paragraph_index, paragraph_offset, fraction };
    article.has_history = true;
    const previous = readingOrder.indexOf(article.id);
    if (previous >= 0) readingOrder.splice(previous, 1);
    readingOrder.push(article.id);
    return respond(article.reading);
  }
  return respond({ detail: "method_not_allowed" }, 405);
}
