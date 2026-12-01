import { useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { ArrowUpRight, BookOpen, X } from "lucide-react";
import { ActiveIndicator } from "../../components/ActiveIndicator";
import { Icon, IconButton } from "../../components/Controls";
import { articleHref } from "../../lib/articles";
import { prefersReducedMotion } from "../../lib/motion";
import { localDate } from "./learning";
import type { LearningData, StudyDay } from "./learning";
import { StudyEmpty, StudyLoading, StudyPage } from "./StudyPage";
import { AbilityRadar } from "./AbilityRadar";

const ranges = [{ label: "近 7 天", length: 7 }, { label: "近 30 天", length: 30 }, { label: "全部", length: 182 }];

function dayLabel(day: StudyDay) {
  return day.date + " · 阅读 " + day.minutes + " 分钟 · 复习 " + day.reviewed + " 词";
}

function Calendar({ data }: { data: LearningData }) {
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

function Trend({ days, theme }: { days: StudyDay[]; theme: "light" | "dark" }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const previous = useRef<number[]>([]);
  const render = useRef<((index?: number) => void) | undefined>(undefined);
  const [active, setActive] = useState<number>();
  const selected = active === undefined ? undefined : days[active];

  useEffect(() => {
    const node = canvas.current;
    const context = node?.getContext("2d");
    if (!node || !context) return;
    const from = previous.current;
    const target = days.map((day) => day.minutes);
    let animation = 0;
    let fraction = prefersReducedMotion() ? 1 : 0;
    if (fraction === 1) previous.current = target;
    let width = 0;
    let height = 0;
    const palette = getComputedStyle(node);
    const token = (name: string) => palette.getPropertyValue(name).trim();
    const max = Math.max(30, Math.ceil(Math.max(...target, 0) / 15) * 15);
    const padding = { x: 38, y: 24 };

    function paint(index?: number) {
      if (!context || !width || !height) return;
      const left = padding.x;
      const top = padding.y;
      const baseline = height - padding.y;
      const right = width - 14;
      const values = target.map((value, i) => {
        const old = from[Math.round(i * (from.length - 1) / Math.max(1, target.length - 1))] ?? 0;
        return old + (value - old) * fraction;
      });
      const points = values.map((value, i) => ({
        x: left + i / Math.max(1, values.length - 1) * (right - left),
        y: baseline - Math.min(max, value) / max * (baseline - top),
      }));
      context.clearRect(0, 0, width, height);
      context.font = "11px " + token("--yl-font-sans");
      context.textBaseline = "middle";
      context.strokeStyle = token("--yl-chart-grid");
      context.fillStyle = token("--yl-text-secondary");
      for (let i = 0; i <= 3; i++) {
        const y = baseline - (baseline - top) * i / 3;
        context.fillText(String(max * i / 3), 4, y);
        context.beginPath(); context.moveTo(left, y); context.lineTo(right, y); context.stroke();
      }
      if (!points.length) return;
      const gradient = context.createLinearGradient(0, top, 0, baseline);
      gradient.addColorStop(0, token("--yl-chart-fill-top"));
      gradient.addColorStop(1, token("--yl-chart-fill-bottom"));
      context.beginPath();
      points.forEach(({ x, y }, i) => { if (i) context.lineTo(x, y); else context.moveTo(x, y); });
      context.lineTo(points[points.length - 1].x, baseline); context.lineTo(left, baseline); context.closePath();
      context.fillStyle = gradient; context.fill();
      context.beginPath();
      points.forEach(({ x, y }, i) => { if (i) context.lineTo(x, y); else context.moveTo(x, y); });
      context.strokeStyle = token("--yl-chart-1"); context.lineWidth = 1.5; context.stroke(); context.lineWidth = 1;
      context.fillStyle = token("--yl-text-secondary");
      [0, Math.floor(days.length / 2), days.length - 1].forEach((i, labelIndex) => {
        if (!days[i]) return;
        context.textAlign = labelIndex === 0 ? "left" : labelIndex === 1 ? "center" : "right";
        context.fillText(days[i].date.slice(5), points[i].x, height - 8);
      });
      context.textAlign = "left";
      const point = index === undefined ? undefined : points[index];
      if (point) {
        context.strokeStyle = token("--yl-chart-baseline");
        context.setLineDash([3, 3]); context.beginPath(); context.moveTo(point.x, top); context.lineTo(point.x, baseline); context.stroke();
        context.setLineDash([]); context.fillStyle = token("--yl-chart-1");
        context.beginPath(); context.arc(point.x, point.y, 4, 0, 2 * Math.PI); context.fill();
      }
    }

    function resize() {
      if (!node || !context) return;
      const ratio = window.devicePixelRatio || 1;
      width = node.clientWidth; height = node.clientHeight;
      node.width = Math.round(width * ratio); node.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      paint();
    }
    render.current = paint;
    const observer = new ResizeObserver(resize);
    observer.observe(node);
    if (fraction < 1) {
      const started = performance.now();
      const tick = (now: number) => {
        const progress = Math.min(1, (now - started) / 240);
        fraction = 1 - (1 - progress) ** 3;
        paint();
        if (progress < 1) animation = requestAnimationFrame(tick);
        else previous.current = target;
      };
      animation = requestAnimationFrame(tick);
    }
    return () => { cancelAnimationFrame(animation); observer.disconnect(); };
  }, [days, theme]);

  return <section className="report-band" aria-labelledby="trend-heading">
    <div className="section-heading"><h2 className="section-title" id="trend-heading">学习趋势</h2>
      <span className="muted">{selected ? selected.date.slice(5) + " · " + selected.minutes + " 分钟" : "阅读时长 · 分钟"}</span>
    </div>
    <canvas ref={canvas} className="reading-trend" role="img" aria-label="所选周期每日阅读时长折线图"
      onPointerMove={(event) => {
        const rect = event.currentTarget.getBoundingClientRect();
        const ratio = (event.clientX - rect.left - 38) / Math.max(1, rect.width - 52);
        const index = Math.max(0, Math.min(days.length - 1, Math.round(ratio * (days.length - 1))));
        setActive(index); render.current?.(index);
      }} onPointerLeave={() => { setActive(undefined); render.current?.(); }} />
    <details className="trend-data"><summary>查看每日数据</summary>
      <ul>{days.map((day) => <li key={day.date}>{day.date}<span>{day.minutes} 分钟</span></li>)}</ul>
    </details>
  </section>;
}

export function Reports({ data, loading, theme }: { data: LearningData | null; loading: boolean; theme: "light" | "dark" }) {
  const [period, setPeriod] = useState(1);
  if (loading) return <StudyPage title="学习报告"><StudyLoading /></StudyPage>;
  if (!data?.days.length) return <StudyPage title="学习报告"><StudyEmpty>读完第一篇文章后，这里会记录你的阅读与积累。</StudyEmpty></StudyPage>;
  return <ReportBody data={data} period={period} setPeriod={setPeriod} theme={theme} />;
}

function ReportBody({ data, period, setPeriod, theme }: {
  data: LearningData; period: number; setPeriod: (period: number) => void; theme: "light" | "dark";
}) {
  const shown = useMemo(() => [...data.days].sort((a, b) => a.date.localeCompare(b.date))
    .slice(-ranges[period].length), [data.days, period]);
  const minutes = shown.reduce((sum, day) => sum + day.minutes, 0);
  const knownArticles = new Set(shown.flatMap((day) => day.articleIds)).size;
  const newWords = shown.reduce((sum, day) => sum + day.words, 0);
  const scheduled = shown.reduce((sum, day) => sum + day.scheduled, 0);
  const reviewed = shown.reduce((sum, day) => sum + day.reviewed, 0);
  return <StudyPage title="学习报告"
    aside={<div className="theme-tabs" role="group" aria-label="报告周期">
      {ranges.map(({ label }, index) => <button key={label} type="button" aria-pressed={period === index} onClick={() => setPeriod(index)}><span data-indicator-label>{label}</span></button>)}
      <ActiveIndicator selection={String(period)} activeSelector='[aria-pressed="true"]' />
    </div>}>
    <dl className="report-metrics">
      <div><dt>阅读时长</dt><dd>{minutes >= 60 && <>{Math.floor(minutes / 60)}<small> 小时 </small></>}{minutes % 60}<small> 分钟</small></dd></div>
      <div><dt>阅读文章</dt><dd>{knownArticles}<small> 篇</small></dd></div>
      <div><dt>新增词汇</dt><dd>{newWords}<small> 个</small></dd></div>
      <div><dt>复习完成率</dt><dd>{scheduled ? Math.round(100 * reviewed / scheduled) + "%" : "—"}</dd></div>
    </dl>
    <div className="report-overview report-band">
      <Calendar data={data} />
      <section className="report-panel" aria-labelledby="ability-heading">
        <div className="section-heading"><h2 className="section-title" id="ability-heading">能力画像</h2><small className="muted">满分 100</small></div>
        <AbilityRadar skills={data.skills} theme={theme} />
      </section>
    </div>
    <Trend days={shown} theme={theme} />
    <section className="report-band" aria-labelledby="recent-heading"><h2 className="section-title" id="recent-heading">最近阅读</h2>
      <ul className="report-recent">{data.articles.slice(0, 5).map((article) => <li key={article.id}>
        <a href={articleHref(article.id)}>
          {article.cover ? <img src={article.cover} alt="" width={48} height={64} loading="lazy" /> : <span className="recent-cover"><Icon icon={BookOpen} size={20} /></span>}
          <span><strong lang="en">{article.title}</strong>
            <small>{article.source} · {article.date.slice(5)} · {article.progress === 100 ? "已读完" : "已读 " + article.progress + "%"}</small></span>
          <Icon icon={ArrowUpRight} />
        </a>
      </li>)}</ul>
    </section>
  </StudyPage>;
}
