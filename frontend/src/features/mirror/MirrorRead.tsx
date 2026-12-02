import { Button } from "../../components/Controls";
import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import { MIRROR_SAMPLE } from "../../data/demo";
import { apiPost } from "../../lib/api";
import type { MirrorAnalysis } from "../../types/labs";
import {
  GeneratedBadge,
  SectionHeading,
  StatusMessage,
} from "../labs/shared";

type ViewMode = "original" | "simplified" | "explanation";

function Paragraphs({ text }: { text: string }) {
  return (
    <>
      {text.split(/\n{2,}/).map((paragraph, index) => (
        <p key={`${paragraph.slice(0, 24)}-${index}`}>{paragraph}</p>
      ))}
    </>
  );
}

export function MirrorRead() {
  const [title, setTitle] = useState(MIRROR_SAMPLE.title);
  const [text, setText] = useState(MIRROR_SAMPLE.text);
  const [level, setLevel] = useState<"A2" | "B1" | "B2">("B1");
  const [view, setView] = useState<ViewMode>("simplified");
  const [analysis, setAnalysis] = useState<MirrorAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const wordCount = useMemo(
    () => text.trim().split(/\s+/).filter(Boolean).length,
    [text],
  );

  const generate = async (event: FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await apiPost<MirrorAnalysis>("/labs/mirror/read", {
        title,
        text,
        target_level: level,
      });
      setAnalysis(result);
      setView("simplified");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "生成失败，请重试。");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="lab-section" aria-labelledby="mirror-heading">
      <SectionHeading
        eyebrow="MirrorRead · 双层文章"
        title="保留事实，换一种阅读坡度"
        description="在原文、简化英文与中文解释之间切换。数字和来源句会逐条核对，生成内容始终与原文明示区分。"
      />
      <form className="lab-input-panel" onSubmit={generate}>
        <div className="field-grid">
          <div className="field">
            <label htmlFor="mirror-title">文章标题</label>
            <input
              id="mirror-title"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              maxLength={300}
            />
          </div>
          <div className="field">
            <label htmlFor="mirror-level">简化级别</label>
            <select
              id="mirror-level"
              value={level}
              onChange={(event) =>
                setLevel(event.target.value as "A2" | "B1" | "B2")
              }
            >
              <option value="A2">A2 · 基础句</option>
              <option value="B1">B1 · 中等</option>
              <option value="B2">B2 · 接近原文</option>
            </select>
          </div>
        </div>
        <div className="field">
          <div className="label-row">
            <label htmlFor="mirror-text">英文正文</label>
            <span>{wordCount} 词</span>
          </div>
          <textarea
            id="mirror-text"
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={7}
            maxLength={20000}
          />
        </div>
        <div className="form-actions">
          <button
            className="button button-secondary"
            type="button"
            onClick={() => {
              setTitle(MIRROR_SAMPLE.title);
              setText(MIRROR_SAMPLE.text);
              setAnalysis(null);
            }}
          >
            载入示例
          </button>
          <Button variant="primary" type="submit" busy={loading}>
            {loading ? "正在生成" : "生成双层文章"}
          </Button>
        </div>
      </form>
      {error ? <StatusMessage tone="error">{error}</StatusMessage> : null}

      {analysis ? (
        <div className="mirror-result">
          <header className="result-header">
            <div>
              <p className="eyebrow">{analysis.target_level} · {analysis.title}</p>
              <h3>同一篇文章的三个阅读层次</h3>
            </div>
            <GeneratedBadge>
              {analysis.provider === "ai-gateway" ? "AI 生成" : "本地规则生成"}
            </GeneratedBadge>
          </header>
          <div className="fact-check" aria-label="事实校验结果">
            <span className={analysis.fact_check.numbers_preserved ? "check-ok" : "check-warn"}>
              数字 {analysis.fact_check.numbers_preserved ? "完整保留" : "需要复核"}
            </span>
            <span className={analysis.fact_check.sentences_covered ? "check-ok" : "check-warn"}>
              句段 {analysis.fact_check.mapped_sentence_count} / {analysis.fact_check.source_sentence_count} 覆盖
            </span>
            <span>{analysis.cached ? "本地缓存" : "本次生成"}</span>
          </div>
          {analysis.warning ? (
            <StatusMessage>{analysis.warning}</StatusMessage>
          ) : null}
          <div className="view-switcher" role="group" aria-label="阅读层次">
            {(
              [
                ["original", "原文"],
                ["simplified", "简化英文"],
                ["explanation", "中文解释"],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={view === value ? "is-active" : ""}
                aria-pressed={view === value}
                onClick={() => setView(value)}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="mirror-reader">
            {view === "original" ? (
              <article className="reader-copy">
                <Paragraphs text={analysis.original} />
              </article>
            ) : null}
            {view === "simplified" ? (
              <article className="reader-copy">
                <Paragraphs text={analysis.simplified} />
              </article>
            ) : null}
            {view === "explanation" ? (
              analysis.explanation ? (
                <article className="reader-copy">
                  <Paragraphs text={analysis.explanation} />
                </article>
              ) : (
                <div className="availability-note">
                  <p>{analysis.explanation_status}</p>
                  <span>
                    在 `.env` 中配置 OpenAI 兼容的 `YUELANE_AI_BASE_URL`、
                    `YUELANE_AI_API_KEY` 与 `YUELANE_AI_MODEL` 后可使用。
                  </span>
                </div>
              )
            ) : null}
          </div>
          <div className="mapping-list">
            <h4>句段对应</h4>
            {analysis.mappings.map((mapping, index) => (
              <div className="mapping-row" key={mapping.sentence_id}>
                <span className="mapping-index">{String(index + 1).padStart(2, "0")}</span>
                <div>
                  <p>{mapping.source}</p>
                  {mapping.simplified !== mapping.source ? (
                    <p className="mapping-simplified">{mapping.simplified}</p>
                  ) : (
                    <p className="mapping-simplified">原文已足够短，保留原句。</p>
                  )}
                  {mapping.numeric_facts.length > 0 ? (
                    <small>数字：{mapping.numeric_facts.join(" · ")}</small>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="empty-state">
          <p>原始文章先读，简化版本按需出现。</p>
          <span>未配置模型时仍可使用本地简化、数字校验与句段对照。</span>
        </div>
      )}
    </section>
  );
}
