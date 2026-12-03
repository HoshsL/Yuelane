import type { SyntaxAnalysis } from "../types/labs";
import { apiPost } from "./api";

export function analyzeSyntax(sentence: string, options?: { localOnly: boolean }) {
  return apiPost<SyntaxAnalysis>("/labs/syntax/analyze", { sentence, local_only: options?.localOnly });
}
