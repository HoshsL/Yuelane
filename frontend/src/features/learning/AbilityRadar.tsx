import { SurfaceButton } from "../../components/Controls";
import type { ReportSkill } from "../../lib/learning";
import { useChartSelection } from "./useChartSelection";

const CENTER = 120;
const RADIUS = 82;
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

export function AbilityRadar({ skills }: { skills: ReportSkill[] }) {
  const selection = useChartSelection<number>();
  const dimensions = ORDER.map((label) => {
    const skill = skills.find((entry) => entry.label === label);
    return { label, score: clamp(skill?.score ?? 0), hint: skill?.hint, hasSample: skill?.has_sample ?? Boolean(skill) };
  });
  const firstSample = dimensions.findIndex((dimension) => dimension.hasSample);
  const empty = firstSample === -1;
  const complete = dimensions.every((dimension) => dimension.hasSample);
  const active = selection.active ?? firstSample;
  const detail = dimensions[active];
  const activePoint = detail?.hasSample ? point(active, detail.score) : undefined;
  const calloutBelow = activePoint !== undefined && activePoint[1] < 50;

  return <figure className="ability-radar" onKeyDown={selection.clearOnEscape}>
    <div className="radar-dial">
      <svg className="radar-svg" viewBox="0 0 240 240" role="img" aria-label="四维能力雷达图">
        {GRID.map((score) => <polygon key={score} className="radar-grid"
          points={polygon(DIRECTIONS.map(() => score))} />)}
        {DIRECTIONS.map((_, index) => {
          const [x, y] = point(index, 100);
          return <line key={index} className="radar-axis" data-active={active === index || undefined}
            x1={CENTER} y1={CENTER} x2={x} y2={y} />;
        })}
        {GRID.map((score) => {
          const [, y] = point(0, score);
          return <text key={score} className="radar-tick" x={CENTER + 5} y={y + 2}>{score}</text>;
        })}
        {complete ? <polygon className="radar-shape" points={polygon(dimensions.map(({ score }) => score))} />
        : dimensions.map((dimension, index) => {
          const next = (index + 1) % dimensions.length;
          if (!dimension.hasSample || !dimensions[next].hasSample) return null;
          const [x1, y1] = point(index, dimension.score);
          const [x2, y2] = point(next, dimensions[next].score);
          return <line className="radar-shape" key={dimension.label} x1={x1} y1={y1} x2={x2} y2={y2} />;
        })}
        <circle className="radar-origin" cx={CENTER} cy={CENTER} r={1.5} />
        {dimensions.map(({ label, score, hasSample }, index) => {
          const [x, y] = point(index, score);
          const [nearX, nearY] = point(index, 25);
          const [farX, farY] = point(index, 100);
          const dx = farX - CENTER;
          const dy = farY - CENTER;
          return <g key={label} className="radar-interaction" data-active={active === index || undefined}
            {...selection.pointerEvents(index)}>
            <line className="radar-hit" x1={nearX} y1={nearY} x2={farX} y2={farY} />
            {hasSample && <circle className="radar-point" cx={x} cy={y} r={3} />}
            <text className="radar-axis-label"
              x={CENTER + dx * 1.25} y={CENTER + dy * 1.23}
              textAnchor="middle" dominantBaseline="central">
              {SHORT_LABELS[label] ?? label.slice(0, 2)}
            </text>
          </g>;
        })}
        {activePoint && <g transform={`translate(${activePoint.join(" ")})`} className="radar-callout-anchor">
          <circle className="radar-point radar-point-active" r={4.2} />
          <g key={active} className="radar-callout">
            <rect x={-15} y={calloutBelow ? 6 : -22} width={30} height={16} rx={3} />
            <path d={calloutBelow ? "M -3 7 H 3 L 0 3 Z" : "M -3 -7 H 3 L 0 -3 Z"} />
            <text x={0} y={calloutBelow ? 14 : -14} textAnchor="middle" dominantBaseline="central">{detail.score}</text>
          </g>
        </g>}
      </svg>
      {empty && <span className="radar-dial-empty">待积累</span>}
    </div>
    <div className="radar-scores" role="group" aria-label="四项能力评分">
      <div className="radar-score-head" aria-hidden="true">
        <span>能力维度</span><span>评分 / 100</span>
      </div>
      {dimensions.map(({ label, score, hasSample, hint }, index) => <div className="radar-score-row" key={label}
        data-active={active === index || undefined}>
        <SurfaceButton className="radar-score-trigger"
          aria-label={`${label}，${hasSample ? `${score} 分` : "暂无样本"}${hint ? `，${hint}` : ""}`}
          {...selection.buttonEvents(index)}>
          <span className="radar-score-index" aria-hidden="true">{String(index + 1).padStart(2, "0")}</span>
          <span className="radar-score-name">{label}</span>
          <span className="radar-score-value">{hasSample ? <><strong>{score}</strong><small>/100</small></>
            : <small>暂无样本</small>}</span>
          {hasSample && <span className="radar-score-track" aria-hidden="true">
            <span className="radar-score-fill" style={{ inlineSize: `${score}%` }} />
          </span>}
        </SurfaceButton>
      </div>)}
    </div>
    <figcaption className="radar-detail" aria-hidden="true">{detail?.hint}</figcaption>
  </figure>;
}
