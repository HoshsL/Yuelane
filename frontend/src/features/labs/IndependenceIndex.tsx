import { Button } from "../../components/Controls";
import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { apiGet, apiPost } from "../../lib/api";
import type {
  IndependenceMetrics,
  IndependenceResult,
} from "../../types/labs";
import {
  SectionHeading,
  StatusMessage,
} from "./shared";
import { PracticeEvidence } from "../practice/PracticeEvidence";

const METRIC_FIELDS: Array<{
  key: keyof IndependenceMetrics;
  label: string;
  min: number;
  max: number;
  unit: string;
}> = [
  {
    key: "unaided_accuracy",
    label: "无辅助理解正确率",
    min: 0,
    max: 100,
    unit: "%",
  },
  {
    key: "vocabulary_coverage",
    label: "词汇覆盖率",
    min: 0,
    max: 100,
    unit: "%",
  },
  {
    key: "reading_speed_wpm",
    label: "阅读速度",
    min: 0,
    max: 400,
    unit: "词/分",
  },
  {
    key: "transfer_accuracy",
    label: "陌生语境迁移正确率",
    min: 0,
    max: 100,
    unit: "%",
  },
  {
    key: "assistance_dependency",
    label: "辅助依赖程度",
    min: 0,
    max: 100,
    unit: "%",
  },
];

function TrendChart({ items }: { items: IndependenceResult[] }) {
  const width = 720;
  const height = 220;
  const padding = { top: 20, right: 24, bottom: 38, left: 36 };
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  const points = items.map((item, index) => ({
    x:
      padding.left +
      (items.length === 1 ? plotWidth / 2 : (index / (items.length - 1)) * plotWidth),
    y: padding.top + (1 - item.score / 100) * plotHeight,
    item,
  }));
  const path = points
    .map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`)
    .join(" ");
  const area =
    points.length > 1
      ? `${path} L ${points.at(-1)?.x} ${height - padding.bottom} L ${points[0].x} ${
          height - padding.bottom
        } Z`
      : "";

  return (
    <figure className="trend-chart">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`独立阅读能力指数趋势，共 ${items.length} 次记录`}
      >
        {[0, 25, 50, 75, 100].map((tick) => {
          const y = padding.top + (1 - tick / 100) * plotHeight;
          return (
            <g key={tick}>
              <line
                className="chart-grid-line"
                x1={padding.left}
                x2={width - padding.right}
                y1={y}
                y2={y}
              />
              <text className="chart-axis-label" x={4} y={y + 4}>
                {tick}
              </text>
            </g>
          );
        })}
        {area ? <path className="chart-area" d={area} /> : null}
        {points.length > 1 ? <path className="chart-line" d={path} /> : null}
        {points.map((point) => (
          <g key={point.item.id}>
            <circle
              className="chart-point"
              cx={point.x}
              cy={point.y}
              r={4}
            />
            <title>
              {new Intl.DateTimeFormat("zh-CN", {
                month: "numeric",
                day: "numeric",
              }).format(new Date(point.item.captured_at))}
              ：{point.item.score}，{point.item.band}
            </title>
          </g>
        ))}
        {points.length > 0 ? (
          <>
            <text
              className="chart-axis-label"
              x={points[0].x}
              y={height - 12}
              textAnchor="middle"
            >
              {new Intl.DateTimeFormat("zh-CN", {
                month: "numeric",
                day: "numeric",
              }).format(new Date(points[0].item.captured_at))}
            </text>
            {points.length > 1 ? (
              <text
                className="chart-axis-label"
                x={points.at(-1)?.x}
                y={height - 12}
                textAnchor="middle"
              >
                {new Intl.DateTimeFormat("zh-CN", {
                  month: "numeric",
                  day: "numeric",
                }).format(new Date(points.at(-1)!.item.captured_at))}
              </text>
            ) : null}
          </>
        ) : null}
      </svg>
      <figcaption>指数趋势仅基于本人已提交的评估记录。</figcaption>
      <table className="sr-only">
        <caption>独立阅读能力指数历史数据</caption>
        <thead>
          <tr><th>日期</th><th>指数</th><th>状态</th></tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td>{new Date(item.captured_at).toLocaleDateString("zh-CN")}</td>
              <td>{item.score}</td>
              <td>{item.band}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

export function IndependenceIndex() {
  const [values, setValues] = useState<Partial<Record<keyof IndependenceMetrics, string>>>({});
  const hasValues = METRIC_FIELDS.every(({ key }) => values[key]?.trim());
  const [note, setNote] = useState("");
  const [result, setResult] = useState<IndependenceResult | null>(null);
  const [history, setHistory] = useState<IndependenceResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiGet<{ items: IndependenceResult[] }>("/labs/independence/history?limit=12")
      .then((response) => setHistory(response.items))
      .catch(() => setHistory([]));
  }, []);

  const changedSinceLast = useMemo(() => {
    if (history.length < 2) {
      return null;
    }
    return Math.round((history.at(-1)!.score - history.at(-2)!.score) * 10) / 10;
  }, [history]);

  const assess = async (event: FormEvent) => {
    event.preventDefault();
    if (!hasValues || loading) return;
    const metrics: IndependenceMetrics = {
      unaided_accuracy: Number(values.unaided_accuracy),
      vocabulary_coverage: Number(values.vocabulary_coverage),
      reading_speed_wpm: Number(values.reading_speed_wpm),
      transfer_accuracy: Number(values.transfer_accuracy),
      assistance_dependency: Number(values.assistance_dependency),
    };
    setLoading(true);
    setError("");
    try {
      const next = await apiPost<IndependenceResult>(
        "/labs/independence/assess",
        { metrics, note },
      );
      setResult(next);
      setHistory((current) =>
        [...current.filter((item) => item.id !== next.id), next]
          .sort(
            (left, right) =>
              new Date(left.captured_at).getTime() -
              new Date(right.captured_at).getTime(),
          )
          .slice(-12),
      );
      setNote("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "提交失败，请重试。");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="lab-section" aria-labelledby="independence-heading">
      <SectionHeading
        id="independence-heading"
        eyebrow="Independence Index · 独立阅读"
        title="看见自己少依赖一点"
        description="查看可核对的阅读和词义练习结果，也可记录自己的阅读观察。"
      />
      <PracticeEvidence />
      <div className="independence-layout">
        <form className="assessment-form" onSubmit={assess}>
          <h3>手动记录阅读观察</h3>
          <p className="form-note">
            请填写最近一次真实阅读或测试中的观测值。权重固定、计算可解释。
          </p>
          {METRIC_FIELDS.map((field) => (
            <div className="field metric-field" key={field.key}>
              <label htmlFor={`metric-${field.key}`}>{field.label}（{field.unit}）</label>
              <input className="input"
                id={`metric-${field.key}`}
                type="number"
                min={field.min}
                max={field.max}
                step="any"
                required
                value={values[field.key] ?? ""}
                onChange={(event) =>
                  setValues((current) => ({
                    ...current,
                    [field.key]: event.target.value,
                  }))
                }
              />
            </div>
          ))}
          <div className="field">
            <label htmlFor="independence-note">备注（可选）</label>
            <input className="input"
              id="independence-note"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              placeholder="例如：Science 社论，未使用释义"
              maxLength={500}
            />
          </div>
          <Button variant="primary" type="submit" busy={loading} disabled={loading || !hasValues}>
            {loading ? "正在计算" : "记录本次评估"}
          </Button>
        </form>

        <div className="independence-output">
          {result ? (
            <>
              <div className="score-header">
                <div>
                  <p className="eyebrow">本次指数</p>
                  <p className="score-number">{result.score}</p>
                  <p>{result.band}</p>
                </div>
                <p>{result.disclaimer}</p>
              </div>
              <div className="dimension-list">
                {result.dimensions.map((dimension) => (
                  <div className="dimension-row" key={dimension.key}>
                    <div>
                      <span>{dimension.label}</span>
                      <strong>{dimension.score}</strong>
                    </div>
                    <div
                      className="dimension-track"
                      role="img"
                      aria-label={`${dimension.label}，${dimension.score} 分`}
                    >
                      <span style={{ width: `${dimension.score}%` }} />
                    </div>
                    <small>{dimension.explanation}</small>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="availability-note">
              <p>提交本次观测值后显示能力画像。</p>
            </div>
          )}
          {error ? <StatusMessage tone="error">{error}</StatusMessage> : null}
        </div>
      </div>

      <section className="history-section" aria-labelledby="history-title">
        <div className="result-header">
          <div>
            <p className="eyebrow">个人趋势</p>
            <h3 id="history-title">最近 12 次独立阅读评估</h3>
          </div>
          {changedSinceLast !== null ? (
            <span className="trend-delta">
              本次 {changedSinceLast >= 0 ? "+" : ""}{changedSinceLast}
            </span>
          ) : null}
        </div>
        {history.length > 0 ? (
          <TrendChart items={history} />
        ) : (
          <div className="empty-state">
            <p>还没有评估记录。</p>
            <span>完成第一次记录后，这里才会出现真实趋势图。</span>
          </div>
        )}
      </section>
    </section>
  );
}
