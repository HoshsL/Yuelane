import { apiPost } from "./api";
import type { Article } from "./articles";
import type { Topic } from "./articles";
import type { FeedSetting } from "./users";

type ContextExplanation = { gloss: string; explanation: string; example: string | null };

export function webUrl(input: string) {
  try {
    const url = new URL(input.trim());
    if ((url.protocol === "http:" || url.protocol === "https:") && !url.username && !url.password) return url.href;
  } catch {
    return undefined;
  }
}

export const importArticleLink = (url: string, topic: Topic) =>
  apiPost<Article>("/integrations/articles/import-link", { url, topic });

export const previewArticleSource = (url: string) =>
  apiPost<FeedSetting>("/integrations/sources/preview", { url });

export const explainContext = (sentence: string, surface: string, senseKey?: string | null) =>
  apiPost<ContextExplanation>("/integrations/ai/context-explanation", { sentence, surface, sense_key: senseKey });
