import { useState } from "react";
import type { CSSProperties } from "react";
import { ActiveIndicator } from "../../components/ActiveIndicator";

type Period = 7 | 30;
type Bucket = { label: string; detail: string; count: number };

function dateAfter(days: number) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date;
}

function dateLabel(date: Date) {
  return `${date.getMonth() + 1}月${date.getDate()}日`;
}

function bucketsFor(values: number[], period: Period): Bucket[] {
  if (period === 7) return values.slice(0, 7).map((count, index) => {
    const date = dateAfter(index);
    return { label: index === 0 ? "今天" : index === 1 ? "明天" : "周" + "日一二三四五六"[date.getDay()],
      detail: dateLabel(date), count };
  });
  return Array.from({ length: 5 }, (_, index) => {
    const start = index * 7;
    const end = Math.min(start + 6, 29);
    return { label: `第 ${index + 1} 周`, detail: `${dateLabel(dateAfter(start))}–${dateLabel(dateAfter(end))}`,
      count: values.slice(start, end + 1).reduce((sum, count) => sum + count, 0) };
  });
}

export function ReviewForecast({ forecast, due }: { forecast?: number[]; due: number }) {
  const [period, setPeriod] = useState<Period>(7);
  const [selected, setSelected] = useState<number>();
  const values = forecast && [due, ...forecast.slice(1)];
  const buckets = values ? bucketsFor(values, period) : [];
  const max = Math.max(1, ...buckets.map(({ count }) => count));
  const total = buckets.reduce((sum, bucket) => sum + bucket.count, 0);
  const busiest = buckets.reduce<Bucket | undefined>((highest, bucket) =>
    !highest || bucket.count > highest.count ? bucket : highest, undefined);
  const active = selected === undefined ? undefined : buckets[selected];

  return <section className="review-forecast" aria-labelledby="forecast-heading">
    <div className="review-forecast-heading">
      <div><h2 className="section-title" id="forecast-heading">未来复习安排</h2>
        <p className="muted">看看接下来几天的复习节奏</p></div>
      {values && <div className="theme-tabs" role="group" aria-label="预测周期">
        {([7, 30] as const).map((option) => <button key={option} type="button" aria-pressed={period === option}
          onClick={() => { setPeriod(option); setSelected(undefined); }}><span data-indicator-label>近 {option} 天</span></button>)}
        <ActiveIndicator selection={String(period)} activeSelector='[aria-pressed="true"]' />
      </div>}
    </div>
    {values ? <>
      <p className="review-forecast-note">示例数据 · 仅用于开发预览</p>
      <div className="review-chart" role="group" aria-label={period === 7 ? "未来 7 天的每日复习安排" : "未来 30 天按周汇总的复习安排"}>
        {buckets.map((bucket, index) => <button type="button" key={bucket.detail} className="review-chart-column"
          data-today={period === 7 && index === 0 || undefined} aria-pressed={selected === index}
          aria-label={`${bucket.detail}，预计 ${bucket.count} 个词`}
          onFocus={() => setSelected(index)} onClick={() => setSelected(index)}>
          <span className="review-chart-plot"><span className="review-chart-bar"
            style={{ "--bar-height": `${bucket.count / max * 100}%` } as CSSProperties} /></span>
          <span className="review-chart-label">{bucket.label}</span><span className="review-chart-value">{bucket.count}</span>
        </button>)}
      </div>
      <div className="review-forecast-summary" aria-live="polite">
        <p>{active ? <>{active.detail} <strong>{active.count}</strong> 个词</> : <>未来 {period} 天预计 <strong>{total}</strong> 个词</>}</p>
        <p>{busiest && busiest.count > 0 ? <>最多：{busiest.detail} · {busiest.count} 个词</> : "预计数量会随复习评价和新增词汇变化。"}</p>
      </div>
      <p className="review-forecast-disclaimer">预计数量会随复习评价和新增词汇变化。</p>
    </> : <p className="review-forecast-empty">复习安排接入后，这里将展示未来的复习计划。</p>}
  </section>;
}
