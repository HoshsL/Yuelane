import type { StudyDay } from "./types";

export type GoalKey = "minutes" | "words" | "articles";
export type GoalProgress = Record<GoalKey, number>;
export type GoalRing = {
  key: GoalKey;
  label: string;
  value: number;
  target: number;
  ratio: number;
  closed: boolean;
};

const RINGS: { key: GoalKey; label: string }[] = [
  { key: "minutes", label: "阅读分钟" },
  { key: "words", label: "新增词汇" },
  { key: "articles", label: "阅读篇目" },
];

export function dayProgress(day?: StudyDay): GoalProgress {
  return {
    minutes: day?.minutes ?? 0,
    words: day?.words ?? 0,
    articles: day?.articleIds.length ?? 0,
  };
}

export function goalRings(progress: GoalProgress, goals: {
  daily_minutes: number; daily_words: number; daily_articles: number;
}): GoalRing[] {
  return RINGS.map(({ key, label }) => {
    const value = progress[key];
    const target = key === "minutes" ? goals.daily_minutes
      : key === "words" ? goals.daily_words : goals.daily_articles;
    return {
      key, label, value, target,
      ratio: Math.min(1, target > 0 ? value / target : 0),
      closed: value >= target,
    };
  });
}

export function closedRings(rings: GoalRing[]) {
  return rings.filter((ring) => ring.closed).length;
}
