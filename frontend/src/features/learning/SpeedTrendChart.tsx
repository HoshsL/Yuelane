import { useId } from "react";

type Point = { date: string; wpm: number };
type Positioned = Point & { x: number; y: number };

const WIDTH = 640;
const HEIGHT = 180;
const PAD = { left: 36, right: 16, top: 18, bottom: 28 };

function smoothPath(points: Positioned[]) {
  if (points.length === 0) return "";
  if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
  let path = `M ${points[0].x} ${points[0].y}`;
  for (let index = 0; index < points.length - 1; index += 1) {
    const previous = points[index - 1] ?? points[index];
    const current = points[index];
    const next = points[index + 1];
    const after = points[index + 2] ?? next;
    const c1x = current.x + (next.x - previous.x) / 6;
    const c1y = current.y + (next.y - previous.y) / 6;
    const c2x = next.x - (after.x - current.x) / 6;
    const c2y = next.y - (after.y - current.y) / 6;
    path += ` C ${c1x} ${c1y}, ${c2x} ${c2y}, ${next.x} ${next.y}`;
  }
  return path;
}

export function SpeedTrendChart({ points }: { points: Point[] }) {
  const gradientId = "speed-fill-" + useId().replace(/:/g, "");
  if (points.length === 0) return <p className="list-message" role="status">暂无阅读速度记录。</p>;

  const peak = Math.max(10, ...points.map((point) => point.wpm));
  const max = Math.ceil(peak / 20) * 20;
  const baseline = HEIGHT - PAD.bottom;
  const positioned: Positioned[] = points.map((point, index) => ({
    ...point,
    x: PAD.left + (points.length === 1 ? 0 : index / (points.length - 1)) * (WIDTH - PAD.left - PAD.right),
    y: baseline - Math.min(max, point.wpm) / max * (baseline - PAD.top),
  }));
  const line = smoothPath(positioned);
  const first = positioned[0];
  const last = positioned[positioned.length - 1];
  const area = positioned.length > 1
    ? `${line} L ${last.x} ${baseline} L ${first.x} ${baseline} Z`
    : "";
  const labelIndexes = [...new Set([0, Math.floor((points.length - 1) / 2), points.length - 1])];
  const summary = points.map((point) => `${point.date} ${point.wpm} 词每分钟`).join("，");

  return <div className="speed-chart">
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label="阅读速度趋势折线图">
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" className="speed-chart-stop-top" />
          <stop offset="100%" className="speed-chart-stop-bottom" />
        </linearGradient>
      </defs>
      {[0, 0.5, 1].map((ratio) => {
        const y = baseline - ratio * (baseline - PAD.top);
        return <g key={ratio}>
          <line className="speed-chart-grid" x1={PAD.left} y1={y} x2={WIDTH - PAD.right} y2={y} />
          <text className="speed-chart-axis" x={PAD.left - 8} y={y + 4} textAnchor="end">{Math.round(max * ratio)}</text>
        </g>;
      })}
      {area && <path className="speed-chart-area" d={area} fill={`url(#${gradientId})`} />}
      {positioned.length > 1 && <path className="speed-chart-line" d={line} />}
      {positioned.map((point) => <circle key={point.date} className="speed-chart-point"
        cx={point.x} cy={point.y} r={3.5}><title>{`${point.date}：${point.wpm} 词/分钟`}</title></circle>)}
      {labelIndexes.map((index) => <text key={index} className="speed-chart-axis"
        x={positioned[index].x} y={HEIGHT - 8} textAnchor={index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"}>
        {points[index].date.slice(5)}
      </text>)}
    </svg>
    <ul className="sr-only">{points.map((point) => <li key={point.date}>{`${point.date}：${point.wpm} 词/分钟`}</li>)}</ul>
    <span className="sr-only">{summary}</span>
  </div>;
}
