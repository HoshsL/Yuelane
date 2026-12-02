import { useEffect, useState } from "react";
import { ApiError } from "../../lib/api";
import { loadReport } from "../../lib/learning";
import type { StudyReport } from "./types";

export function useReport(active: boolean) {
  const [data, setData] = useState<StudyReport | null>(null);
  const [loading, setLoading] = useState(active);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!active) return;
    let live = true;
    setLoading(true);
    loadReport()
      .then((report) => {
        if (!live) return;
        setData({
          days: report.days.map((day) => ({
            date: day.date,
            minutes: day.minutes,
            reviewed: day.reviewed,
            retained: day.retained,
            words: day.words,
            articleIds: day.article_ids,
          })),
          articles: report.articles,
          skills: report.skills,
          forecast: report.forecast,
          total_cards: report.total_cards,
          due_today: report.due_today,
        });
        setError("");
      })
      .catch((reason: unknown) => {
        if (!live) return;
        setError(reason instanceof ApiError ? reason.message : "学习报告未能载入。");
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => { live = false; };
  }, [active]);

  return { data, loading, error };
}
