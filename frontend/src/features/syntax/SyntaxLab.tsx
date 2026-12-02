import { Button } from "../../components/Controls";
import { useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { SYNTAX_SAMPLE } from "../../data/demo";
import { apiPost } from "../../lib/api";
import type {
  DependencyNode,
  SpanRole,
  SyntaxAnalysis,
  SyntaxClause,
} from "../../types/labs";
import {
  SectionHeading,
  StatusMessage,
} from "../labs/shared";

function roleAt(analysis: SyntaxAnalysis, position: number): SpanRole {
  return (
    analysis.spans.find(
      (span) => position >= span.start && position < span.end,
    )?.role ?? "main"
  );
}

function SentenceMarkup({
  analysis,
  folded,
  onToggle,
}: {
  analysis: SyntaxAnalysis;
  folded: Set<string>;
  onToggle: (clause: SyntaxClause) => void;
}) {
  const modifierClauses = analysis.clauses
    .filter((clause) => clause.parent_id !== null)
    .sort((left, right) => left.start - right.start);
  const parts: ReactNode[] = [];
  let cursor = 0;

  const addText = (start: number, end: number, key: string) => {
    if (end <= start) {
      return;
    }
    let sectionStart = start;
    let currentRole = roleAt(analysis, start);
    for (let index = start + 1; index <= end; index += 1) {
      const nextRole =
        index < end ? roleAt(analysis, index) : null;
      if (nextRole !== currentRole) {
        parts.push(
          <span className={`syntax-text syntax-${currentRole}`} key={`${key}-${sectionStart}`}>
            {analysis.sentence.slice(sectionStart, index)}
          </span>,
        );
        sectionStart = index;
        if (nextRole) {
          currentRole = nextRole;
        }
      }
    }
  };

  for (const clause of modifierClauses) {
    if (clause.start > cursor) {
      addText(cursor, clause.start, clause.id);
    }
    if (folded.has(clause.id)) {
      parts.push(
        <button
          className="folded-clause"
          key={clause.id}
          type="button"
          onClick={() => onToggle(clause)}
          aria-label={`展开 ${clause.label} 从句`}
        >
          {clause.label} · 已折叠
        </button>,
      );
    } else {
      addText(clause.start, clause.end, clause.id);
    }
    cursor = Math.max(cursor, clause.end);
  }
  if (cursor < analysis.sentence.length) {
    addText(cursor, analysis.sentence.length, "tail");
  }
  return <p className="syntax-sentence">{parts}</p>;
}

function DependencyTree({ nodes, depth = 0 }: { nodes: DependencyNode[]; depth?: number }) {
  return (
    <ul className={`dependency-tree dependency-depth-${Math.min(depth, 2)}`}>
      {nodes.map((node) => (
        <li key={node.id}>
          <div className={`dependency-node dependency-${node.role}`}>
            <span>{node.label}</span>
            <strong>{node.detail}</strong>
          </div>
          {node.children.length > 0 ? (
            <DependencyTree nodes={node.children} depth={depth + 1} />
          ) : null}
        </li>
      ))}
    </ul>
  );
}

export function SyntaxLab() {
  const [sentence, setSentence] = useState(SYNTAX_SAMPLE);
  const [analysis, setAnalysis] = useState<SyntaxAnalysis | null>(null);
  const [foldedIds, setFoldedIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const modifierClauses = useMemo(
    () =>
      analysis?.clauses.filter((clause) => clause.parent_id !== null) ?? [],
    [analysis],
  );
  const folded = useMemo(() => new Set(foldedIds), [foldedIds]);

  const analyze = async (event: FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await apiPost<SyntaxAnalysis>("/labs/syntax/analyze", {
        sentence,
      });
      setAnalysis(result);
      setFoldedIds(new Set());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "解析失败，请重试。");
    } finally {
      setLoading(false);
    }
  };

  const toggleClause = (clause: SyntaxClause) => {
    setFoldedIds((current) => {
      const next = new Set(current);
      if (next.has(clause.id)) {
        next.delete(clause.id);
      } else {
        next.add(clause.id);
      }
      return next;
    });
  };

  return (
    <section className="lab-section" aria-labelledby="syntax-heading">
      <SectionHeading
        eyebrow="SyntaxLab · 结构解析"
        title="先看见骨架，再恢复细节"
        description="提取主干、折叠从句并展开可追溯的语法解释。分析按需触发，不打断原文阅读。"
      />
      <form className="lab-input-panel" onSubmit={analyze}>
        <label htmlFor="syntax-input">英文句子</label>
        <textarea className="input"
          id="syntax-input"
          value={sentence}
          onChange={(event) => setSentence(event.target.value)}
          rows={4}
          maxLength={3000}
        />
        <div className="form-actions">
          <Button variant="secondary"
            type="button"
            onClick={() => {
              setSentence(SYNTAX_SAMPLE);
              setAnalysis(null);
            }}
          >
            载入示例
          </Button>
          <Button variant="primary" type="submit" busy={loading}>
            {loading ? "解析中" : "拆解句子"}
          </Button>
        </div>
      </form>
      {error ? <StatusMessage tone="error">{error}</StatusMessage> : null}

      {analysis ? (
        <div className="analysis-layout syntax-layout">
          <article className="analysis-main">
            <div className="analysis-meta">
              <span className="badge">{analysis.analysis_mode}</span>
              <span>结构置信度 {Math.round(analysis.confidence * 100)}%</span>
              {analysis.cached ? <span>来自本地缓存</span> : null}
            </div>
            <div className="syntax-toolbar" aria-label="句子折叠操作">
              <Button variant="secondary"
                type="button"
                onClick={() =>
                  setFoldedIds(new Set(modifierClauses.map((clause) => clause.id)))
                }
              >
                折叠全部修饰
              </Button>
              <Button variant="ghost" type="button" onClick={() => setFoldedIds(new Set())}>
                恢复原句
              </Button>
            </div>
            <SentenceMarkup
              analysis={analysis}
              folded={folded}
              onToggle={toggleClause}
            />
            <div className="syntax-legend" aria-label="颜色图例">
              <span><i className="legend-main" /> 主干</span>
              <span><i className="legend-modifier" /> 修饰 / 从句</span>
              <span><i className="legend-connector" /> 连接</span>
            </div>

            <div className="main-clause-block">
              <p className="eyebrow">MAIN CLAUSE</p>
              <p>{analysis.main_clause}</p>
            </div>
            {analysis.translation ? (
              <div className="translation-block">
                <p className="eyebrow">参考翻译</p>
                <p>{analysis.translation}</p>
              </div>
            ) : null}

            <div className="grammar-notes">
              <h3>语法成分</h3>
              {analysis.grammar_notes.map((note, index) => (
                <div className={`grammar-note grammar-${note.role}`} key={`${note.label}-${index}`}>
                  <div>
                    <span className="eyebrow">{note.label}</span>
                    <p>{note.explanation}</p>
                  </div>
                  <q>{note.evidence}</q>
                </div>
              ))}
            </div>
          </article>

          <aside className="analysis-side" aria-label="依存关系与从句">
            <h3>从句结构</h3>
            <div className="clause-list">
              {modifierClauses.map((clause) => (
                <button
                  className={`clause-item ${folded.has(clause.id) ? "is-folded" : ""}`}
                  key={clause.id}
                  type="button"
                  onClick={() => toggleClause(clause)}
                  aria-pressed={folded.has(clause.id)}
                >
                  <span className="eyebrow">{clause.label}</span>
                  <span>{clause.text}</span>
                  <small>{folded.has(clause.id) ? "展开这一层" : "折叠这一层"}</small>
                </button>
              ))}
            </div>
            <h3>依存关系</h3>
            <DependencyTree nodes={analysis.dependencies} />
            <p className="method-note">
              当前为本地启发式分析，适合梳理主干与显式从句。复杂省略或倒装结构可能需要后续
              NLP Provider 补强。
            </p>
          </aside>
        </div>
      ) : (
        <div className="empty-state">
          <p>输入一个句子开始拆解。</p>
          <span>句子只会保存为本地分析缓存，不发送到未配置的外部模型。</span>
        </div>
      )}
    </section>
  );
}
