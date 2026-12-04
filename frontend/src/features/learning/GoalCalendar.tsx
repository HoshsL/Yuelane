import { useId, useState } from "react";
import { SurfaceButton } from "../../components/Controls";
import { localDay } from "../../lib/learning";
import type { StudyGoals } from "../../lib/users";
import { closedRings, dayProgress, goalRings } from "./goalProgress";
import type { StudyDay } from "./types";

function shift(date: Date, days: number) {
  const next = new Date(date);
  next.setDate(next.getDate() + days);
  return next;
}

export function GoalCalendar({ days, goals }: { days: StudyDay[]; goals: StudyGoals }) {
  const heading = useId();
  const [selected, setSelected] = useState<string>();
  const byDate = new Map(days.map((day) => [day.date, day]));
  const today = new Date();
  const todayKey = localDay(today);
  const weekStart = (today.getDay() + 6) % 7;
  const firstMonday = shift(today, -28 - weekStart);
  const cells = Array.from({ length: 35 }, (_, index) => {
    const date = shift(firstMonday, index);
    const key = localDay(date);
    const rings = goalRings(dayProgress(byDate.get(key)), goals);
    return { key, rings, closed: closedRings(rings), future: key > todayKey };
  });
  const chosen = cells.find((cell) => cell.key === selected);

  return <section className="goal-calendar" aria-labelledby={heading}>
    <div className="section-heading">
      <h3 className="section-title" id={heading}>三环闭合记录</h3>
      <small className="muted">近 5 周</small>
    </div>
    <div className="goal-calendar-weekdays" aria-hidden="true">
      {["一", "二", "三", "四", "五", "六", "日"].map((label) => <span key={label}>{label}</span>)}
    </div>
    <div className="goal-calendar-grid" role="group" aria-label="近五周的三环闭合情况">
      {cells.map((cell) => <SurfaceButton key={cell.key} type="button"
        className="goal-calendar-cell" disabled={cell.future}
        data-closed={cell.closed === 3 || undefined}
        data-partial={cell.closed > 0 && cell.closed < 3 || undefined}
        aria-pressed={selected === cell.key}
        aria-label={`${cell.key}，三环闭合 ${cell.closed} 项`}
        onClick={() => setSelected(cell.key)} />)}
    </div>
    <div className="goal-calendar-legend" aria-label="颜色表示闭合程度">
      <span><i data-state="none" />未达成</span>
      <span><i data-state="partial" />部分闭合</span>
      <span><i data-state="closed" />三环闭合</span>
    </div>
    {chosen && <div className="goal-calendar-detail" aria-live="polite">
      <strong>{chosen.key}</strong>
      <span>{chosen.closed === 3 ? "三环闭合" : `已闭合 ${chosen.closed} / 3`}</span>
      <span>{chosen.rings.map((ring) => `${ring.label} ${ring.value}/${ring.target}`).join(" · ")}</span>
    </div>}
  </section>;
}
