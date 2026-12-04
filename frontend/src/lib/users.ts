import { apiDelete, apiGet, apiPatch, apiPost } from "./api";

export type Profile = {
  id: number;
  name: string;
  created_at: string;
  onboarded_at: string | null;
};

export type FeedSetting = {
  url: string;
  source: string;
  topic?: string;
  difficulty?: string | null;
};

export type StudyGoals = {
  daily_minutes: number;
  daily_words: number;
  daily_articles: number;
  reminder_enabled: boolean;
  reminder_time: string;
};

export type Me = {
  profile: Profile;
  settings: Record<string, unknown>;
  goals: StudyGoals;
  feeds: FeedSetting[];
  feeds_from_profile: boolean;
};

export const listProfiles = () => apiGet<Profile[]>("/users");

export const readMe = () => apiGet<Me>("/users/me");

export const createProfile = (name: string) => apiPost<Profile>("/users", { name });

export const removeProfile = (id: number) => apiDelete<{ removed: boolean }>(`/users/${id}`);

export function updateMe(payload: {
  level_baseline?: Record<string, unknown>;
  feeds?: FeedSetting[];
  ai?: Record<string, string>;
  survey?: Record<string, string>;
  goals?: StudyGoals;
  onboarded?: boolean;
}) {
  return apiPatch<Me>("/users/me", payload);
}

export function seedBaseline(payload: {
  assessments: { sense_key: string; level: number }[];
  summary: Record<string, number>;
}) {
  return apiPost<{ applied: number }>("/users/me/baseline", payload);
}

export type DictionaryEntry = {
  sense_key: string;
  lemma: string;
  pos: string | null;
  definition_zh: string;
  definition_en: string | null;
  cues: string[];
};

export const listDictionaryEntries = () => apiGet<DictionaryEntry[]>("/lexicon/entries?limit=200");

export const listPresetFeeds = () => apiGet<FeedSetting[]>("/users/presets");

export function createFirstUser(payload: {
  name: string;
  survey: Record<string, string>;
  feeds?: FeedSetting[];
}) {
  return apiPost<Profile>("/users/first", payload);
}
