import { Button, Input } from "../../components/Controls";
import type { StudyGoals } from "../../lib/users";
import { closedRings, goalRings } from "./goalProgress";
import type { GoalKey, GoalProgress } from "./goalProgress";

const RADII = [56, 42, 28];
const CIRCUMFERENCES = RADII.map((radius) => 2 * Math.PI * radius);

export function GoalRings({ goals, progress, onChange, onSave, busy }: {
  goals: StudyGoals;
  progress: GoalProgress;
  onChange: (key: GoalKey, value: number) => void;
  onSave: () => void;
  busy: boolean;
}) {
  const rings = goalRings(progress, goals);
  const closed = closedRings(rings);

  return <div className="goal-rings-layout">
    <div className="goal-rings-dial">
      <svg viewBox="0 0 140 140" role="img" aria-label={`今日三环已闭合 ${closed} 项`}>
        {rings.map((ring, index) => <g key={ring.key} data-closed={ring.closed || undefined}>
          <circle className="goal-ring-track" cx={70} cy={70} r={RADII[index]} />
          <circle className="goal-ring-value" cx={70} cy={70} r={RADII[index]}
            strokeDasharray={CIRCUMFERENCES[index]}
            strokeDashoffset={CIRCUMFERENCES[index] * (1 - ring.ratio)}
            transform="rotate(-90 70 70)" />
        </g>)}
        <text className="goal-ring-count" x={70} y={70} textAnchor="middle" dominantBaseline="central">
          {closed}/3
        </text>
      </svg>
    </div>
    <div className="goal-ring-list">
      {rings.map((ring, index) => <label className="goal-ring-row" key={ring.key} data-ring={index}>
        <span className="goal-ring-dot" aria-hidden="true" />
        <span className="goal-ring-label">{ring.label}</span>
        <span className="goal-ring-reading">{ring.value} / </span>
        <Input className="goal-ring-target" type="number" min={1}
          max={ring.key === "minutes" ? 240 : ring.key === "words" ? 100 : 20}
          value={goals[ring.key === "minutes" ? "daily_minutes" : ring.key === "words" ? "daily_words" : "daily_articles"]}
          aria-label={`${ring.label}每日目标`}
          onChange={(event) => onChange(ring.key, Number(event.target.value))} />
      </label>)}
      <Button variant="primary" busy={busy} disabled={busy} onClick={onSave}>保存目标</Button>
    </div>
  </div>;
}
