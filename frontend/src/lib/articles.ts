export const TOPICS = {
  science: "科学",
  economy: "经济",
  culture: "文化",
  society: "社会",
  technology: "技术",
  uncategorized: "未分类",
} as const;

export type Topic = keyof typeof TOPICS;

export type ReadingPosition = {
  paragraph_index: number;
  paragraph_offset: number;
  fraction: number;
};

export type ReadingState = ReadingPosition & { bookmarked: boolean };

export type ArticleCover = { src: string; srcSet?: string; alt: string };

export type ArticleSummary = {
  id: number;
  title: string;
  source: string | null;
  author: string | null;
  topic: Topic;
  intro: string | null;
  cover_key: string | null;
  cover?: ArticleCover;
  reading_minutes: number;
  reading: ReadingState;
};

export type Article = ArticleSummary & { paragraphs: { position: number; text: string }[] };
export type Edition = { featured: ArticleSummary | null; picks: ArticleSummary[] };
export type ArticlePage = { items: ArticleSummary[]; has_more: boolean };
export type ImportFields = { title: string; source: string; author: string; topic: Topic; text: string };

export class ApiError extends Error {
  constructor(readonly status: number) {
    super("The library request failed.");
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = import.meta.env.DEV && ["development", "test"].includes(import.meta.env.MODE)
    ? (await import("../../mocks/articles")).mockArticles(path, options)
    : await fetch("/api/v1/articles" + path, options);
  if (!response.ok) throw new ApiError(response.status);
  return response.json() as Promise<T>;
}

function json(method: string, value: object): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(value) };
}

export function listArticles(filters: {
  topic?: Topic | "";
  bookmarked?: boolean;
  query?: string;
  offset?: number;
  signal?: AbortSignal;
} = {}) {
  const params = new URLSearchParams();
  if (filters.topic) params.set("topic", filters.topic);
  if (filters.query) params.set("q", filters.query);
  if (filters.bookmarked) params.set("bookmarked", "true");
  if (filters.offset) params.set("offset", String(filters.offset));
  return request<ArticlePage>("?" + params, { signal: filters.signal });
}

export const loadEdition = (signal?: AbortSignal) => request<Edition>("/editorial", { signal });
export const loadArticle = (id: number, signal?: AbortSignal) => request<Article>("/" + id, { signal });
export const importArticle = (fields: ImportFields) => request<Article>("", json("POST", fields));
export const setBookmark = (id: number, bookmarked: boolean) =>
  request<ReadingState>("/" + id + "/bookmark", json("PUT", { bookmarked }));
export const putPosition = (id: number, position: ReadingPosition) =>
  request<ReadingState>("/" + id + "/progress", { ...json("PUT", position), keepalive: true });
export const articleHref = (id: number) => "/read/" + id;
