export type StudyDay = {
  date: string;
  minutes: number;
  reviewed: number;
  retained: number;
  words: number;
  articleIds: number[];
};

export type StudyArticle = {
  id: number;
  title: string;
  source: string | null;
  progress: number;
  date: string;
  cover?: string;
};

export type Skill = { label: string; score: number; hint?: string };

export type StudyReport = {
  days: StudyDay[];
  articles: StudyArticle[];
  skills: Skill[];
  forecast?: number[];
  total_cards: number;
  due_today: number;
};
