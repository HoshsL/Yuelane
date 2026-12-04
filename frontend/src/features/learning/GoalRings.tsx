import { SurfaceButton } from "../../components/Controls";
import type { StudyGoals } from "../../lib/users";
import { closedRings, goalRings } from "./goalProgress";
import type { GoalKey, GoalProgress } from "./goalProgress";
import { useChartSelection } from "./useChartSelection";

const RADII = [56, 42, 28];
const CIRCUMFERENCES = RADII.map((radius) => 2 * Math.PI * radius);

export function GoalRings({ goals, progress }: { goals: StudyGoals; progress: GoalProgress }) {
  const selection = useChartSelection<GoalKey>();
  const rings = goalRings(progress, goals);
  const closed = closedRings(rings);
  const active = rings.find((ring) => ring.key === selection.active);

  return <div className="goal-rings-layout" onKeyDown={selection.clearOnEscape}>
    <div className="goal-rings-dial">
      <svg viewBox="0 0 140 140" aria-hidden="true" focusable="false">
        {rings.map((ring, index) => <g className="goal-ring-interaction" key={ring.key}
          data-ring={index} data-muted={Boolean(active && active.key !== ring.key) || undefined}
          {...selection.pointerEvents(ring.key)}>
          <circle className="goal-ring-track" cx={70} cy={70} r={RADII[index]} />
          {ring.ratio > 0 && <circle className="goal-ring-value" cx={70} cy={70} r={RADII[index]}
            strokeDasharray={CIRCUMFERENCES[index]}
            strokeDashoffset={CIRCUMFERENCES[index] * (1 - ring.ratio)}
            transform="rotate(-90 70 70)" />}
          <circle className="goal-ring-hit" cx={70} cy={70} r={RADII[index]} />
        </g>)}
        <text className="goal-ring-count" x={70} y={66} textAnchor="middle" dominantBaseline="central">
          {active ? `${Math.round(active.ratio * 100)}%` : `${closed}/3`}
        </text>
        <text className="goal-ring-caption" x={70} y={82} textAnchor="middle">
          {active ? active.label : "已闭合"}
        </text>
      </svg>
    </div>
    <div className="goal-ring-list" role="group" aria-label={`今日三环，已闭合 ${closed} 项`}>
      {rings.map((ring, index) => <SurfaceButton className="goal-ring-row" key={ring.key} data-ring={index}
        data-active={active?.key === ring.key || undefined}
        aria-label={`${ring.label}，已完成 ${ring.value}，目标 ${ring.target}${ring.closed ? "，已闭合" : ""}`}
        {...selection.buttonEvents(ring.key)}>
        <span className="goal-ring-dot" aria-hidden="true" />
        <span className="goal-ring-label">{ring.label}</span>
        <span className="goal-ring-reading"><strong>{ring.value}</strong> / {ring.target}</span>
      </SurfaceButton>)}
    </div>
  </div>;
}
