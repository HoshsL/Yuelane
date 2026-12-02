import { apiDelete, apiGet, apiPost } from "./api";

export type SenseCandidate = {
  sense_key: string;
  pos: string | null;
  definition_zh: string;
  definition_en: string | null;
  hits: number;
  confidence: number;
};

export type ResolveResult = {
  surface: string;
  lemma: string;
  chosen_sense_key: string | null;
  confidence: number;
  ambiguous: boolean;
  reason: string;
  word_sense_id: number | null;
  kept: boolean;
  candidates: SenseCandidate[];
};

export type VocabularyWord = {
  word_sense_id: number;
  card_id: number;
  term: string;
  phonetic: string | null;
  pos: string | null;
  definition: string;
  definition_en: string | null;
  context: string | null;
  source: string | null;
  article_ref: number | null;
  level: number;
  level_label: string;
  mastery: number;
  state: string;
  due: boolean;
  due_at: string;
  added_at: string;
  review_count: number;
  lapse_count: number;
};

export type VocabularyCounts = { all: number; learning: number; mastered: number; due: number };

export type VocabularyPage = {
  items: VocabularyWord[];
  total: number;
  counts: VocabularyCounts;
  sources: string[];
};

export type KeepWord = {
  sense_key?: string;
  word_sense_id?: number;
  term?: string;
  definition?: string;
  pos?: string | null;
  article_id?: string;
  article_ref?: number;
  source_title?: string;
  context?: string;
};

export type ReviewCard = {
  card_id: number;
  word_sense_id: number;
  term: string;
  phonetic: string | null;
  pos: string | null;
  definition: string;
  definition_en: string | null;
  context: string | null;
  source: string | null;
  state: string;
  due_at: string;
  stability: number;
  difficulty: number;
  review_count: number;
  lapse_count: number;
  intervals: string[];
};

export type ReviewQueue = { items: ReviewCard[]; due_total: number; total_cards: number };

export type GradeResult = {
  card_id: number;
  word_sense_id: number;
  rating: number;
  interval_days: number;
  due_at: string;
  state: string;
  reason: string;
  mastery: number;
  level: number;
  level_label: string;
  level_changed: boolean;
  level_reason: string;
};

export type ReportDay = {
  date: string;
  minutes: number;
  reviewed: number;
  retained: number;
  words: number;
  article_ids: number[];
};

export type ReportSkill = { label: string; score: number; hint: string };

export type RecentArticle = {
  id: number;
  title: string;
  source: string | null;
  progress: number;
  date: string;
};

export type StudyReport = {
  days: ReportDay[];
  articles: RecentArticle[];
  skills: ReportSkill[];
  forecast: number[];
  total_cards: number;
  due_today: number;
};

export type ArticleMark = {
  word_sense_id: number | null;
  sense_key: string | null;
  lemma: string;
  surface: string;
  paragraph_index: number;
  start: number;
  end: number;
  level: number;
  level_label: string;
  hint: string | null;
  kept: boolean;
};

export type ArticleMarks = {
  article_id: string;
  marks: ArticleMark[];
  level_counts: Record<string, number>;
};

export const loadArticleMarks = (articleId: number) =>
  apiGet<ArticleMarks>(`/articles/${articleId}/marks`);

export type ParagraphSignal = {
  paragraph_index: number;
  lookups: number;
  explain_requests: number;
  repeat_reads: number;
  dwell_seconds: number;
  excluded_dwells: number;
  difficulty_signal: number;
  evidence: Record<string, number>;
  top_senses: { word_sense_id: number; lemma: string; sense_key: string; count: number }[];
};

export type TideMap = {
  article_id: string;
  paragraphs: ParagraphSignal[];
  excluded_dwells: number;
  note: string;
};

export type ParagraphEvent = {
  paragraph_index: number;
  event_type: "paragraph_enter" | "paragraph_exit" | "lookup" | "repeat_read" | "explain_request";
  word_sense_id?: number;
  dwell_seconds?: number;
};

export const reportParagraphEvent = (articleUid: string, event: ParagraphEvent) =>
  apiPost<void>(`/articles/${articleUid}/paragraph-events`, event);

export const loadTideMap = (articleUid: string) =>
  apiGet<TideMap>(`/articles/${articleUid}/tide-map`);

export const resolveWord = (sentence: string, surface: string) =>
  apiPost<ResolveResult>("/lexicon/resolve", { sentence, surface });

export function listVocabulary(filters: {
  scope?: string;
  query?: string;
  sort?: string;
  limit?: number;
  offset?: number;
} = {}) {
  const params = new URLSearchParams();
  if (filters.scope && filters.scope !== "all") params.set("scope", filters.scope);
  if (filters.query) params.set("q", filters.query);
  if (filters.sort) params.set("sort", filters.sort);
  if (filters.limit) params.set("limit", String(filters.limit));
  if (filters.offset) params.set("offset", String(filters.offset));
  const query = params.toString();
  return apiGet<VocabularyPage>("/vocabulary" + (query ? "?" + query : ""));
}

export const keepWord = (payload: KeepWord) => apiPost<VocabularyWord>("/vocabulary", payload);

export const dropWord = (wordSenseId: number) =>
  apiDelete<{ removed: boolean }>(`/vocabulary/${wordSenseId}`);

export const setMasteryLevel = (wordSenseId: number, value: number) =>
  apiPost<{ level: number; level_label: string; mastery: number }>("/mastery/events", {
    word_sense_id: wordSenseId,
    event_type: "manual_override",
    value,
  });

export const loadReviewQueue = () => apiGet<ReviewQueue>("/review/queue");

export type EchoCandidate = {
  sentence_ref: number;
  article_id: string;
  sentence_id: string;
  text: string;
  difficulty_score: number;
  confidence: number;
  score: number;
  reason: string;
};

export type EchoBatch = {
  items: { word_sense_id: number; candidates: EchoCandidate[] }[];
  requested: number;
  covered: number;
  missing: number[];
  note: string;
};

export function loadEchoCandidates(wordSenseIds: number[], limit = 1) {
  const params = new URLSearchParams({ limit: String(limit) });
  for (const id of wordSenseIds) params.append("word_sense_ids", String(id));
  return apiGet<EchoBatch>(`/echo/candidates/batch?${params}`);
}

export const recordEchoAttempt = (payload: {
  sentence_ref: number;
  word_sense_id: number;
  correct: boolean;
}) => apiPost<{ mastery: number; level: number; level_label: string; reason: string }>(
  "/echo/attempts",
  payload,
);

export const gradeCard = (cardId: number, rating: number) =>
  apiPost<GradeResult>(`/review/${cardId}/grade`, { rating });

export const loadForecast = () => apiGet<{ days: number[]; due_today: number }>("/review/forecast");

export function localDay(date = new Date()) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

export function loadReport() {
  const params = new URLSearchParams({ today: localDay(), offset_minutes: String(-new Date().getTimezoneOffset()) });
  return apiGet<StudyReport>(`/insights/report?${params}`);
}

export const recordReadingTime = (payload: {
  article_ref: number;
  article_id?: string;
  day: string;
  seconds: number;
}) => apiPost<void>("/insights/reading-time", payload);
