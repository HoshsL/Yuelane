import { useId } from "react";
import type { Skill } from "./types";

const CENTER = 120;
const RADIUS = 76;
const DIRECTIONS = [[0, -1], [1, 0], [0, 1], [-1, 0]] as const;
const GRID = [25, 50, 75, 100];
const SHORT_LABELS: Record<string, string> = {
  词汇广度: "词汇",
  记忆保持: "记忆",
  阅读投入: "投入",
  语境完整: "语境",
};

function point(index: number, score: number) {
  const [dx, dy] = DIRECTIONS[index];
  const distance = RADIUS * Math.max(0, Math.min(score, 100)) / 100;
  return [CENTER + dx * distance, CENTER + dy * distance] as const;
}

function polygon(scores: number[]) {
  return scores.map((score, index) => point(index, score).join(",")).join(" ");
}

export function AbilityRadar({ skills }: { skills: Skill[] }) {
  const gradientId = "radar-fill-" + useId().replace(/:/g, "");
  const dimensions = skills.slice(0, DIRECTIONS.length);
  const empty = !dimensions.some(({ score }) => score > 0);
  const scores = dimensions.map(({ score }) => score);
  const summary = dimensions.map(({ label, score }) => `${label} ${score} 分`).join("，");

  return <figure className="ability-radar" data-empty={empty || undefined}>
    <div className="radar-dial" aria-hidden="true">
      <svg viewBox="0 0 240 240">
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" className="radar-stop-start" />
            <stop offset="100%" className="radar-stop-end" />
          </linearGradient>
        </defs>
        {GRID.map((score) => <polygon key={score} className="radar-grid"
          points={polygon(DIRECTIONS.map(() => score))} />)}
        {DIRECTIONS.map((_, index) => {
          const [x, y] = point(index, 100);
          return <line key={index} className="radar-axis"
            x1={CENTER} y1={CENTER} x2={x} y2={y} />;
        })}
        {GRID.map((score) => {
          const [, y] = point(0, score);
          return <text key={score} className="radar-tick" x={CENTER + 5} y={y + 4}>{score}</text>;
        })}
        {!empty && <g className="radar-shape">
          <polygon points={polygon(scores)} fill={`url(#${gradientId})`} />
          {scores.map((score, index) => {
            const [x, y] = point(index, score);
            return <circle key={index} cx={x} cy={y} r={4.5}>
              <title>{dimensions[index].label}：{score} 分</title>
            </circle>;
          })}
          <circle className="radar-center" cx={CENTER} cy={CENTER} r={2.5} />
        </g>}
        {dimensions.map(({ label }, index) => {
          const [x, y] = point(index, 100);
          const dx = x - CENTER;
          const dy = y - CENTER;
          return <text key={label} className="radar-axis-label"
            x={CENTER + dx * 1.28} y={CENTER + dy * 1.28 + (dy > 0 ? 8 : dy < 0 ? -8 : 0)}
            textAnchor={dx > 0 ? "start" : dx < 0 ? "end" : "middle"}
            dominantBaseline={dy > 0 ? "hanging" : dy < 0 ? "auto" : "central"}>
            {SHORT_LABELS[label] ?? label.slice(0, 2)}
          </text>;
        })}
      </svg>
      {empty && <span className="radar-dial-empty">待积累</span>}
    </div>
    <dl className="radar-scores" aria-label="各项能力得分">
      {dimensions.map(({ label, score }, index) => <div key={label}>
        <dt><small aria-hidden="true">{index + 1}</small>{label}</dt>
        <dd><strong>{score}</strong><meter min={0} max={100} value={score} aria-hidden="true" /></dd>
      </div>)}
    </dl>
    <p className="sr-only">{summary}</p>
    {empty && <figcaption>完成几次阅读和复习后，这里会逐步形成你的能力画像。</figcaption>}
  </figure>;
}
