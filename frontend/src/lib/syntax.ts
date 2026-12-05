import type { SyntaxAnalysis } from "../types/readingAnalysis";
import { apiPost } from "./api";

export function analyzeSyntax(sentence: string, options?: { localOnly?: boolean; requireAi?: boolean }) {
  return apiPost<SyntaxAnalysis>("/labs/syntax/analyze", { sentence, local_only: options?.localOnly, require_ai: options?.requireAi });
}
