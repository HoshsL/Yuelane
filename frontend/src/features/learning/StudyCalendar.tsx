import { useEffect, useId, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { SurfaceButton } from "../../components/Controls";
import { AnchoredPopover } from "../../components/AnchoredPopover";
import { articleHref } from "../../lib/articles";
import { localDay } from "../../lib/learning";
import type { StudyDay, StudyReport } from "./types";

function dayLabel(day: StudyDay) {
  return day.date + " · 阅读 " + day.minutes + " 分钟 · 复习 " + day.reviewed + " 词";
}

export function StudyCalendar({ data }: { data: StudyReport }) {
  const [selected, setSelected] = useState<{ day: StudyDay; anchor: HTMLElement }>();
  const detailId = useId();
  const today = localDay();
  const latest = new Date();
  const start = new Date(latest);
  start.setDate(start.getDate() - 175 - ((start.getDay() + 6) % 7));
  const byDate = new Map(data.days.map((day) => [day.date, day]));
  const days = Array.from({ length: 182 }, (_, index) => {
    const date = new Date(start);
    date.setDate(date.getDate() + index);
    const key = localDay(date);
    return byDate.get(key) ?? { date: key, minutes: 0, reviewed: 0, retained: 0, words: 0,
      lookups: 0, words_read: 0, wpm: 0, interruptions: 0, articleIds: [] };
  });
  const activeDays = days.filter((day) => day.minutes + day.reviewed > 0).length;
  const [focusDate, setFocusDate] = useState(today);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scroller.current) scroller.current.scrollLeft = scroller.current.scrollWidth;
  }, []);

  return <section className="report-panel" aria-labelledby="calendar-heading">
    <div className="section-heading">
      <h2 className="section-title" id="calendar-heading">打卡日历</h2>
      <small className="muted">近 26 周 · {activeDays} 天有记录</small>
    </div>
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
          return day.date > today ? <span key={day.date} aria-hidden="true" /> : <SurfaceButton key={day.date} type="button"
            style={{ "--week": Math.floor(index / 7) } as CSSProperties}
            data-level={level} data-date={day.date} data-today={day.date === today || undefined} tabIndex={day.date === focusDate ? 0 : -1}
            aria-haspopup="dialog" aria-expanded={day.date === selected?.day.date}
            aria-controls={day.date === selected?.day.date ? detailId : undefined}
            aria-label={dayLabel(day)} title={dayLabel(day)}
            onFocus={() => setFocusDate(day.date)}
            onClick={(event) => {
              const anchor = event.currentTarget;
              setSelected((current) => current?.day.date === day.date ? undefined : { day, anchor });
            }}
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
    <div className="activity-legend" aria-label="颜色深浅表示学习量">
      <span>少</span>{[0, 1, 2, 3, 4].map((level) => <i data-level={level} key={level} />)}<span>多</span>
    </div>
    {selected && <AnchoredPopover id={detailId} anchor={selected.anchor} title={selected.day.date}
      onClose={() => setSelected(undefined)}>
      <p className="calendar-detail-metrics">阅读 {selected.day.minutes} 分钟 · 复习 {selected.day.reviewed} 词</p>
      {selected.day.articleIds.length ? <ul className="calendar-detail-articles">
        {data.articles.filter((article) => selected.day.articleIds.includes(article.id)).map((article) =>
        <li key={article.id}><a lang="en" href={articleHref(article.id)}>{article.title}</a></li>)}</ul> : <p className="muted">当天没有阅读文章。</p>}
    </AnchoredPopover>}
  </section>;
}

