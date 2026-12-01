import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { X } from "lucide-react";
import { IconButton } from "../../components/Controls";
import { articleHref } from "../../lib/articles";
import { localDate } from "./learning";
import type { LearningData, StudyDay } from "./learning";

function dayLabel(day: StudyDay) {
  return day.date + " · 阅读 " + day.minutes + " 分钟 · 复习 " + day.reviewed + " 词";
}

export function StudyCalendar({ data }: { data: LearningData }) {
  const [selected, setSelected] = useState<StudyDay>();
  const today = localDate();
  const latest = new Date();
  const start = new Date(latest);
  start.setDate(start.getDate() - 175 - ((start.getDay() + 6) % 7));
  const byDate = new Map(data.days.map((day) => [day.date, day]));
  const days = Array.from({ length: 182 }, (_, index) => {
    const date = new Date(start);
    date.setDate(date.getDate() + index);
    const key = localDate(date);
    return byDate.get(key) ?? { date: key, minutes: 0, reviewed: 0, scheduled: 0, words: 0, articleIds: [] };
  });
  const focused = useRef(today);
  const [focusDate, setFocusDate] = useState(today);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scroller.current) scroller.current.scrollLeft = scroller.current.scrollWidth;
  }, []);

  return <section className="report-panel" aria-labelledby="calendar-heading">
    <h2 className="section-title" id="calendar-heading">打卡日历</h2>
    <div className="activity-scroller" ref={scroller}>
      <div className="activity-months" aria-hidden="true">
        {Array.from({ length: 26 }, (_, week) => {
          const first = days[week * 7].date.slice(5, 7);
          return <span key={week}>{(week === 0 || days[(week - 1) * 7].date.slice(5, 7) !== first) && Number(first) + "月"}</span>;
        })}
      </div>
      <div className="activity-days" aria-label="最近 26 周的每日学习记录">
        {days.map((day, index) => {
          const intensity = day.minutes + day.reviewed;
          const level = intensity === 0 ? 0 : intensity < 16 ? 1 : intensity < 32 ? 2 : intensity < 50 ? 3 : 4;
          return day.date > today ? <span key={day.date} aria-hidden="true" /> : <button key={day.date} type="button"
            style={{ "--week": Math.floor(index / 7) } as CSSProperties}
            data-level={level} data-date={day.date} data-today={day.date === today || undefined} tabIndex={day.date === focusDate ? 0 : -1}
            aria-pressed={day.date === selected?.date} aria-label={dayLabel(day)} title={dayLabel(day)}
            onFocus={() => { focused.current = day.date; setFocusDate(day.date); }}
            onClick={() => setSelected((current) => current?.date === day.date ? undefined : day)}
            onKeyDown={(event) => {
              const delta = { ArrowUp: -1, ArrowDown: 1, ArrowLeft: -7, ArrowRight: 7 }[event.key];
              if (delta === undefined) return;
              event.preventDefault();
              const next = days[index + delta];
              if (next && next.date <= today) scroller.current?.querySelector<HTMLButtonElement>('[data-date="' + next.date + '"]')?.focus();
            }} />;
        })}
      </div>
    </div>
    {selected && <div className="activity-detail content-change" role="region" aria-label="当日学习详情">
      <div className="section-heading"><p>{dayLabel(selected)}</p>
        <IconButton icon={X} label="关闭当日详情" onClick={() => {
          setSelected(undefined);
          scroller.current?.querySelector<HTMLButtonElement>('[data-date="' + focused.current + '"]')?.focus();
        }} />
      </div>
      {selected.articleIds.length ? <ul>{data.articles.filter((article) => selected.articleIds.includes(article.id)).map((article) =>
        <li key={article.id}><a lang="en" href={articleHref(article.id)}>{article.title}</a></li>)}</ul> : <p className="muted">当天没有阅读文章。</p>}
    </div>}
  </section>;
}

