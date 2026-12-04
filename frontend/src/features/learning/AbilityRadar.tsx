import { useId, useState } from "react";
import type { KeyboardEvent } from "react";
import type { Skill } from "./types";

const CENTER = 120;
const RADIUS = 76;
const DIRECTIONS = [[0, -1], [1, 0], [0, 1], [-1, 0]] as const;
const GRID = [25, 50, 75, 100];
const ORDER = ["词汇广度", "记忆保持", "阅读投入", "语境完整"] as const;
const SHORT_LABELS: Record<string, string> = {
  词汇广度: "词汇",
  记忆保持: "记忆",
  阅读投入: "投入",
  语境完整: "语境",
};

function clamp(value: number) {
  return Math.max(0, Math.min(100, value));
}

function point(index: number, score: number) {
  const [dx, dy] = DIRECTIONS[index];
  const distance = RADIUS * clamp(score) / 100;
  return [CENTER + dx * distance, CENTER + dy * distance] as const;
}

function polygon(scores: number[]) {
  return scores.map((score, index) => point(index, score).join(",")).join(" ");
}

export function AbilityRadar({ skills }: { skills: Skill[] }) {
  const gradientId = "radar-fill-" + useId().replace(/:/g, "");
  const [hovered, setHovered] = useState<number | null>(null);
  const [locked, setLocked] = useState<number | null>(null);

  const dimensions = ORDER.map((label, index) =>
    skills.find((skill) => skill.label === label) ?? skills[index] ?? { label, score: 0 }
  );
  const scores = dimensions.map(({ score }) => clamp(score));
  const empty = scores.every((score) => score === 0);
  const active = locked ?? hovered;
  const summary = dimensions.map(({ label }, index) => `${label} ${scores[index]} 分`).join("，");

  function toggle(index: number) {
    if (empty) return;
    setLocked((current) => current === index ? null : index);
  }

  function onEscape(event: KeyboardEvent<HTMLElement>) {
    if (event.key !== "Escape") return;
    setHovered(null);
    setLocked(null);
  }

  function onNodeKey(event: KeyboardEvent<SVGGElement>, index: number) {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    toggle(index);
  }

  const tooltip = active === null || empty ? null : {
    axis: active,
    score: scores[active],
    ...point(active, scores[active]),
  };

  return <figure className="ability-radar" data-empty={empty || undefined} onKeyDown={onEscape}>
    <div className="radar-dial">
      <svg className="radar-svg" viewBox="0 0 240 240" role="group" aria-label="四维能力雷达图">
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
          return <line key={index} className="radar-axis" data-active={active === index || undefined}
            x1={CENTER} y1={CENTER} x2={x} y2={y} />;
        })}
        {GRID.map((score) => {
          const [, y] = point(0, score);
          return <text key={score} className="radar-tick" x={CENTER + 5} y={y + 4}>{score}</text>;
        })}
        {!empty && <g className="radar-shape">
          <polygon points={polygon(scores)} fill={`url(#${gradientId})`} />
          <circle className="radar-center" cx={CENTER} cy={CENTER} r={2.5} />
        </g>}
        {dimensions.map(({ label }, index) => {
          const [x, y] = point(index, scores[index]);
          const [lx, ly] = point(index, 100);
          const dx = lx - CENTER;
          const dy = ly - CENTER;
          return <g key={label} className="radar-interaction" data-active={active === index || undefined}
            role="button" tabIndex={empty ? -1 : 0} aria-label={`${label}，${scores[index]} 分`}
            onPointerEnter={empty ? undefined : () => setHovered(index)}
            onPointerLeave={empty ? undefined : () => setHovered(null)}
            onFocus={empty ? undefined : () => setHovered(index)}
            onBlur={empty ? undefined : () => setHovered(null)}
            onClick={empty ? undefined : () => toggle(index)}
            onKeyDown={empty ? undefined : (event) => onNodeKey(event, index)}>
            <circle className="radar-hit" cx={x} cy={y} r={14} />
            {!empty && <circle className="radar-point" cx={x} cy={y} r={4.5} />}
            <text className="radar-axis-label"
              x={CENTER + dx * 1.28} y={CENTER + dy * 1.28 + (dy > 0 ? 8 : dy < 0 ? -8 : 0)}
              textAnchor={dx > 0 ? "start" : dx < 0 ? "end" : "middle"}
              dominantBaseline={dy > 0 ? "hanging" : dy < 0 ? "auto" : "central"}>
              {SHORT_LABELS[label] ?? label.slice(0, 2)}
            </text>
          </g>;
        })}
      </svg>
      {empty && <span className="radar-dial-empty">待积累</span>}
      {tooltip && <span className="radar-tooltip" data-axis={tooltip.axis}
        style={{ left: `${tooltip[0] / 240 * 100}%`, top: `${tooltip[1] / 240 * 100}%` }}>
        {tooltip.score}
      </span>}
    </div>
    <div className="radar-scores" role="group" aria-label="四项能力评分">
      <div className="radar-score-head" aria-hidden="true">
        <span>能力维度</span><span>评分 / 100</span>
      </div>
      {dimensions.map(({ label }, index) => <div className="radar-score-row" key={label}
        data-active={active === index || undefined}>
        <button type="button" className="radar-score-trigger" disabled={empty}
          aria-label={`${label}，${scores[index]} 分`} aria-pressed={locked === index}
          onPointerEnter={() => setHovered(index)} onPointerLeave={() => setHovered(null)}
          onFocus={() => setHovered(index)} onBlur={() => setHovered(null)}
          onClick={() => toggle(index)}>
          <span className="radar-score-index">{String(index + 1).padStart(2, "0")}</span>
          <span className="radar-score-name">{label}</span>
          <span className="radar-score-value"><strong>{scores[index]}</strong><small>/100</small></span>
          <span className="radar-score-track" aria-hidden="true">
            <span className="radar-score-fill" style={{ inlineSize: `${scores[index]}%` }} />
          </span>
        </button>
      </div>)}
    </div>
    <p className="sr-only">{summary}</p>
    {empty && <figcaption>完成几次阅读和复习后，这里会逐步形成你的能力画像。</figcaption>}
  </figure>;
}
