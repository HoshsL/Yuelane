import { useEffect, useRef, useState } from "react";
import { prefersReducedMotion } from "../../lib/motion";
import type { StudyDay } from "./learning";

export function ReadingTrend({ days, theme }: { days: StudyDay[]; theme: "light" | "dark" }) {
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

