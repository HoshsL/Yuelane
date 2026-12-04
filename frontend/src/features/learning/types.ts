export type StudyDay = {
  date: string;
  minutes: number;
  reviewed: number;
  retained: number;
  words: number;
  lookups: number;
  words_read: number;
  wpm: number;
  interruptions: number;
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
  goals: { daily_minutes: number; daily_words: number; daily_articles: number; reminder_enabled: boolean; reminder_time: string };
  streak_days: number;
  goal_met_days: number;
  lookup_density: number;
  reading_speed_trend: { date: string; wpm: number }[];
};
