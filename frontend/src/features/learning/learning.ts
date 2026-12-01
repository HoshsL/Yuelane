import { useEffect, useState } from "react";

export type Word = {
  id: number;
  term: string;
  pronunciation: string;
  part: string;
  definition: string;
  context?: string;
  source?: string;
  articleId?: number;
  level: number;
  due: boolean;
  added: string;
};

export type StudyDay = { date: string; minutes: number; reviewed: number; scheduled: number; words: number; articleIds: number[] };
export type StudyArticle = { id: number; title: string; source: string; progress: number; date: string; cover?: string };
export type LearningData = {
  words: Word[];
  days: StudyDay[];
  articles: StudyArticle[];
  skills: { label: string; score: number }[];
  reviewIntervals: readonly [string, string, string, string];
  reviewForecast?: number[];
};

export function localDate(date = new Date()) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

const loadMock = import.meta.env.DEV && ["development", "test"].includes(import.meta.env.MODE)
  ? () => import("../../../mocks/learning") : undefined;

export function useLearningPreview(enabled: boolean) {
  const [data, setData] = useState<LearningData | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!enabled || !loadMock) return;
    let active = true;
    void loadMock().then(({ mockLearning }) => {
      if (active) setData((current) => current ?? mockLearning());
    }).catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [enabled]);

  function saveWord(word: Word) {
    setData((current) => {
      if (!current) return current;
      const exists = current.words.some(({ id }) => id === word.id);
      return { ...current, words: exists ? current.words.map((entry) => entry.id === word.id ? word : entry) : [word, ...current.words] };
    });
  }

  function removeWord(id: number) {
    setData((current) => current && { ...current, words: current.words.filter((word) => word.id !== id) });
  }

  function rateWord(id: number, strength: number) {
    setData((current) => {
      if (!current) return current;
      const date = localDate();
      const day = current.days.find((entry) => entry.date === date);
      const reviewed = (day?.reviewed ?? 0) + 1;
      const updated = { ...(day ?? { date, minutes: 0, words: 0, articleIds: [] }), reviewed,
        scheduled: Math.max(reviewed, day?.scheduled ?? current.words.filter((word) => word.due).length) };
      return {
        ...current,
        days: [...current.days.filter((entry) => entry.date !== date), updated],
        words: current.words.map((word) => word.id === id
          ? { ...word, due: false, level: Math.min(5, Math.max(0, word.level + strength - 1)) } : word),
      };
    });
  }

  return { data, loading: Boolean(loadMock) && enabled && !data && !failed, saveWord, removeWord, rateWord };
}

export type LearningPreview = ReturnType<typeof useLearningPreview>;
