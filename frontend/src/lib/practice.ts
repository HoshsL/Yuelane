import { apiGet, apiPost } from "./api";

export type PracticeKind = "reading" | "transfer" | "retention";

export type PracticeExercise = {
  id: string;
  kind: PracticeKind;
  interval_days: number | null;
  reading: { title: string; source: string | null; paragraphs: string[] } | null;
  questions: { prompt: string; context: string; options: string[] }[];
};

export type PracticeResult = {
  id: string;
  kind: PracticeKind;
  interval_days: number | null;
  submitted_at: string;
  correct: number;
  total: number;
};

export type PracticeSubmission = PracticeResult & {
  feedback: { selected: number; answer: number; evidence: string }[];
};

export const practiceLabels: Record<PracticeKind, string> = {
  reading: "无辅助阅读",
  transfer: "陌生语境",
  retention: "延迟复测",
};

export const startPractice = (kind: PracticeKind) => apiPost<PracticeExercise | null>("/practice/sessions", { kind });

export const submitPractice = (id: string, selections: number[]) =>
  apiPost<PracticeSubmission>(`/practice/sessions/${id}/answers`, { selections });

export const loadPracticeHistory = () => apiGet<PracticeResult[]>("/practice/history");
