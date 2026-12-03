import { requestJson } from "./api";
export { ApiError } from "./api";

export const TOPICS = {
  science: "科学",
  economy: "经济",
  culture: "文化",
  society: "社会",
  technology: "技术",
  uncategorized: "未分类",
} as const;

export type Topic = keyof typeof TOPICS;
export const DIFFICULTIES = { easy: "入门", intermediate: "中级", advanced: "进阶" } as const;
export type Difficulty = keyof typeof DIFFICULTIES;
export type Duration = "short" | "medium" | "long";
export type Origin = "online" | "imported";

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
  cover_url: string | null;
  cover?: ArticleCover;
  reading_minutes: number;
  reading: ReadingState;
  origin: Origin;
  difficulty: Difficulty | null;
  difficulty_score?: number | null;
  original_url: string | null;
  group_id: number | null;
  archived: boolean;
  has_history: boolean;
};

export type Article = ArticleSummary & { uid?: string; paragraphs: { position: number; text: string }[] };
export type DiscoveryReading = {
  recommended: ArticleSummary | null;
  continuation: ArticleSummary | null;
  recommendation_reason?: string | null;
  feeds_configured: boolean;
};
export type ArticleGroup = { id: number; name: string };
export type ArticlePage = { items: ArticleSummary[]; has_more: boolean };
export type ImportFields = { title: string; source: string; author: string; topic: Topic; text: string };

function request<T>(path: string, options?: RequestInit): Promise<T> {
  return requestJson<T>("/articles" + path, options);
}

function json(method: string, value: object): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(value) };
}

export type ArticleFilters = {
  topic?: Topic | "";
  origin?: Origin;
  difficulty?: Difficulty | "";
  duration?: Duration | "";
  groupId?: number;
  bookmarked?: boolean;
  archived?: boolean;
  query?: string;
  offset?: number;
  signal?: AbortSignal;
};

export function listArticles(filters: ArticleFilters = {}) {
  const params = new URLSearchParams();
  if (filters.topic) params.set("topic", filters.topic);
  if (filters.query) params.set("q", filters.query);
  if (filters.bookmarked) params.set("bookmarked", "true");
  if (filters.archived) params.set("archived", "true");
  if (filters.offset) params.set("offset", String(filters.offset));
  if (filters.origin) params.set("origin", filters.origin);
  if (filters.difficulty) params.set("difficulty", filters.difficulty);
  if (filters.duration) params.set("duration", filters.duration);
  if (filters.groupId !== undefined) params.set("group_id", String(filters.groupId));
  return request<ArticlePage>("?" + params, { signal: filters.signal });
}

export const loadDiscovery = (signal?: AbortSignal) => request<DiscoveryReading>("/discovery", { signal });
export const refreshOnlineArticles = () => request<{ added: number; failed: number }>("/online/refresh", { method: "POST" });
export const loadGroups = (signal?: AbortSignal) => request<ArticleGroup[]>("/groups", { signal });
export const createGroup = (name: string) => request<ArticleGroup>("/groups", json("POST", { name }));
export const moveToGroup = (id: number, groupId: number | null) =>
  request<ArticleSummary>("/" + id + "/group", json("PUT", { group_id: groupId }));
export const loadArticle = (id: number, signal?: AbortSignal) => request<Article>("/" + id, { signal });
export const importArticle = (fields: ImportFields) => request<Article>("", json("POST", fields));
export const setBookmark = (id: number, bookmarked: boolean) =>
  request<ReadingState>("/" + id + "/bookmark", json("PUT", { bookmarked }));
export const putPosition = (id: number, { paragraph_index, paragraph_offset, fraction }: ReadingPosition) =>
  request<ReadingState>("/" + id + "/progress", {
    ...json("PUT", { paragraph_index, paragraph_offset, fraction }),
    keepalive: true,
  });
export const archiveArticle = (id: number) =>
  request<ArticleSummary>("/" + id + "/archive", { method: "POST" });
export const deleteArticle = (id: number) =>
  request<{ removed: boolean }>("/" + id, { method: "DELETE" });
export const cleanupReadArticles = () =>
  request<{ archived: number }>("/cleanup-read", { method: "DELETE" });

export const articleHref = (id: number) => "/read/" + id;
