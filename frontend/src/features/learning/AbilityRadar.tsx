import type { Skill } from "./types";

const center = 100;
const radius = 70;
const directions = [[0, -1], [1, 0], [0, 1], [-1, 0]] as const;
const gridScores = [25, 50, 75, 100];

function point(index: number, score: number) {
  const [dx, dy] = directions[index];
  const distance = radius * Math.max(0, Math.min(score, 100)) / 100;
  return [center + dx * distance, center + dy * distance] as const;
}

function polygon(scores: number[]) {
  return scores.map((score, index) => point(index, score).join(",")).join(" ");
}

export function AbilityRadar({ skills }: { skills: Skill[] }) {
  const dimensions = skills.slice(0, directions.length);
  const empty = !dimensions.some(({ score }) => score > 0);
  const scores = dimensions.map(({ score }) => score);
  return <figure className="ability-radar" data-empty={empty || undefined}>
    <div className="radar-dial" aria-hidden="true">
      <svg viewBox="0 0 200 200">
        {gridScores.map((score) => <polygon key={score} className="radar-grid"
          points={polygon(directions.map(() => score))} />)}
        {directions.map((_, index) => {
          const [x, y] = point(index, 100);
          const [labelX, labelY] = point(index, 100).map((value) => center + (value - center) * 1.24);
          return <g key={index}>
            <line className="radar-axis" x1={center} y1={center} x2={x} y2={y} />
            <text className="radar-index" x={labelX} y={labelY} textAnchor="middle" dominantBaseline="central">
              {index + 1}
            </text>
          </g>;
        })}
        {!empty && <g className="radar-shape">
          <polygon points={polygon(scores)} />
          {scores.map((score, index) => {
            const [x, y] = point(index, score);
            return <circle key={index} cx={x} cy={y} r={3} />;
          })}
        </g>}
      </svg>
      {empty && <span className="radar-dial-empty">待积累</span>}
    </div>
    <dl className="radar-scores" aria-label="各项能力得分，满分 100">
      {dimensions.map(({ label, score }, index) => <div key={label}>
        <dt><small aria-hidden="true">{index + 1}</small>{label}</dt>
        <dd><strong>{score}</strong><meter min={0} max={100} value={score} aria-hidden="true" /></dd>
      </div>)}
    </dl>
    {empty && <figcaption>完成几次阅读和复习后，这里会逐步形成你的能力画像。</figcaption>}
  </figure>;
}
