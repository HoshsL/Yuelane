import { useId } from "react";
import { SurfaceButton } from "../../components/Controls";
import { useChartSelection } from "./useChartSelection";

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
  const selection = useChartSelection<string>();
  if (points.length === 0) return <p className="list-message" role="status">暂无阅读速度记录。</p>;

  const peak = Math.max(10, ...points.map((point) => point.wpm));
  const max = Math.ceil(peak / 20) * 20;
  const plotLeft = Math.max(PAD.left, 8 + String(max).length * 14);
  const baseline = HEIGHT - PAD.bottom;
  const positioned: Positioned[] = points.map((point, index) => ({
    ...point,
    x: plotLeft + (points.length === 1 ? 0.5 : index / (points.length - 1)) * (WIDTH - plotLeft - PAD.right),
    y: baseline - Math.min(max, point.wpm) / max * (baseline - PAD.top),
  }));
  const line = smoothPath(positioned);
  const first = positioned[0];
  const last = positioned[positioned.length - 1];
  const area = positioned.length > 1
    ? `${line} L ${last.x} ${baseline} L ${first.x} ${baseline} Z`
    : "";
  const labelIndexes = [...new Set([0, Math.floor((points.length - 1) / 2), points.length - 1])];
  const active = positioned.find((point) => point.date === selection.active);
  const readout = active ?? last;

  return <div className="speed-chart" onKeyDown={selection.clearOnEscape}>
    <div className="speed-chart-readout" aria-hidden="true">
      <time dateTime={readout.date}>{readout.date}</time>
      <span><strong>{readout.wpm}</strong> 词 / 分钟</span>
    </div>
    <div className="speed-chart-plot">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} aria-hidden="true" focusable="false">
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" className="speed-chart-stop-top" />
            <stop offset="100%" className="speed-chart-stop-bottom" />
          </linearGradient>
        </defs>
        {[0, 0.5, 1].map((ratio) => {
          const y = baseline - ratio * (baseline - PAD.top);
          return <g key={ratio}>
            <line className="speed-chart-grid" x1={plotLeft} y1={y} x2={WIDTH - PAD.right} y2={y} />
            <text className="speed-chart-axis" x={plotLeft - 8} y={y + 4} textAnchor="end">{Math.round(max * ratio)}</text>
          </g>;
        })}
        {area && <path className="speed-chart-area" d={area} fill={`url(#${gradientId})`} />}
        {positioned.length > 1 && <path className="speed-chart-line" d={line} />}
        {active && <line className="speed-chart-guide" x1={active.x} x2={active.x} y1={PAD.top} y2={baseline} />}
        {positioned.map((point) => <circle key={point.date} className="speed-chart-point"
          data-active={point === active || undefined} cx={point.x} cy={point.y} r={point === active ? 6 : 3.5} />)}
        {labelIndexes.map((index) => <text key={index} className="speed-chart-axis"
          x={positioned[index].x} y={HEIGHT - 8}
          textAnchor={points.length === 1 ? "middle" : index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"}>
          {points[index].date.slice(5)}
        </text>)}
      </svg>
      <div className="speed-chart-targets" role="group" aria-label="各日阅读速度">
        {positioned.map((point, index) => {
          const previous = positioned[index - 1];
          const next = positioned[index + 1];
          const left = previous ? (previous.x + point.x) / 2 : 0;
          const right = next ? (next.x + point.x) / 2 : WIDTH;
          return <SurfaceButton key={point.date} className="speed-chart-target"
            style={{ left: `${100 * left / WIDTH}%`, width: `${100 * (right - left) / WIDTH}%` }}
            aria-label={`${point.date}，${point.wpm} 词每分钟`}
            {...selection.buttonEvents(point.date)} />;
        })}
      </div>
    </div>
  </div>;
}
