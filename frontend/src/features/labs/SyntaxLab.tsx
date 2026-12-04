import { useToast } from "../../components/Toast";
import { Button, TextArea, SurfaceButton } from "../../components/Controls";
import { useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { analyzeSyntax } from "../../lib/labs";
import type {
  DependencyNode,
  SpanRole,
  SyntaxAnalysis,
  SyntaxClause,
  SyntaxSentenceAnalysis,
} from "../../types/labs";
import {
  SectionHeading,
} from "./shared";

function roleAt(unit: SyntaxSentenceAnalysis, position: number): SpanRole {
  return (
    unit.spans.find(
      (span) => position >= span.start && position < span.end,
    )?.role ?? "main"
  );
}

function SentenceMarkup({
  analysis,
  folded,
  onToggle,
}: {
  analysis: SyntaxSentenceAnalysis;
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
        <SurfaceButton
          className="folded-clause"
          key={clause.id}
          type="button"
          onClick={() => onToggle(clause)}
          aria-label={`展开 ${clause.label} 从句`}
        >
          {clause.label} · 已折叠
        </SurfaceButton>,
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
  const notify = useToast();
  const [sentence, setSentence] = useState("");
  const [analysis, setAnalysis] = useState<SyntaxAnalysis | null>(null);
  const [activeSentence, setActiveSentence] = useState(0);
  const [foldedIds, setFoldedIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);

  const sentenceUnits = useMemo<SyntaxSentenceAnalysis[]>(() => {
    if (!analysis) return [];
    if (analysis.sentences?.length) return analysis.sentences;
    return [{
      id: analysis.id,
      sentence: analysis.sentence,
      main_clause: analysis.main_clause,
      spans: analysis.spans,
      clauses: analysis.clauses,
      dependencies: analysis.dependencies,
      grammar_notes: analysis.grammar_notes,
    }];
  }, [analysis]);
  const unit = sentenceUnits[Math.min(activeSentence, sentenceUnits.length - 1)];
  const modifierClauses = useMemo(
    () =>
      unit?.clauses.filter((clause) => clause.parent_id !== null) ?? [],
    [unit],
  );
  const folded = useMemo(() => new Set(foldedIds), [foldedIds]);

  const analyze = async (event: FormEvent) => {
    event.preventDefault();
    setLoading(true);
    try {
      const result = await analyzeSyntax(sentence, { requireAi: true });
      setAnalysis(result);
      setActiveSentence(0);
      setFoldedIds(new Set());
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : "解析失败，请重试。", "error");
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
        id="syntax-heading"
        eyebrow="句子结构解析"
        title="先看见骨架，再恢复细节"
        description="提取主干、折叠从句并展开可追溯的语法解释。分析按需触发，不打断原文阅读。"
      />
      <form className="lab-input-panel" onSubmit={analyze}>
        <label htmlFor="syntax-input">英文句子</label>
        <TextArea
          id="syntax-input"
          value={sentence}
          onChange={(event) => setSentence(event.target.value)}
          rows={4}
          maxLength={3000}
          minLength={8}
          placeholder="粘贴要拆解的英文句子"
          required
        />
        <div className="form-actions">
          <Button variant="primary" type="submit" busy={loading} disabled={loading || sentence.trim().length < 8}>
            {loading ? "解析中" : "拆解句子"}
          </Button>
        </div>
      </form>


      {analysis && unit ? (
        <div className="analysis-layout syntax-layout">
          <article className="analysis-main">
            <div className="analysis-meta">
              <span className="badge">{analysis.analysis_mode}</span>
              <span>结构置信度 {Math.round(analysis.confidence * 100)}%</span>
              {sentenceUnits.length > 1 ? <span>{sentenceUnits.length} 个句子</span> : null}
              {analysis.cached ? <span>来自本地缓存</span> : null}
            </div>
            {sentenceUnits.length > 1 ? (
              <div className="syntax-sentence-tabs" role="tablist" aria-label="选择句子">
                {sentenceUnits.map((item, index) => (
                  <Button
                    key={item.id}
                    type="button"
                    role="tab"
                    variant={index === activeSentence ? "secondary" : "ghost"}
                    aria-selected={index === activeSentence}
                    onClick={() => {
                      setActiveSentence(index);
                      setFoldedIds(new Set());
                    }}
                  >
                    第 {index + 1} 句
                  </Button>
                ))}
              </div>
            ) : null}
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
              analysis={unit}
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
              <p>{unit.main_clause}</p>
            </div>
            {analysis.ai_explanation && <div className="translation-block"><h4>AI 结构解读</h4><p>{analysis.ai_explanation}</p></div>}
            {analysis.translation ? (
              <div className="translation-block">
                <p className="eyebrow">参考翻译</p>
                <p>{analysis.translation}</p>
              </div>
            ) : null}

            <div className="grammar-notes">
              <h3>语法成分</h3>
              {unit.grammar_notes.map((note, index) => (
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
                <SurfaceButton
                  className={`clause-item ${folded.has(clause.id) ? "is-folded" : ""}`}
                  key={clause.id}
                  type="button"
                  onClick={() => toggleClause(clause)}
                  aria-pressed={folded.has(clause.id)}
                >
                  <span className="eyebrow">{clause.label}</span>
                  <span>{clause.text}</span>
                  <small>{folded.has(clause.id) ? "展开这一层" : "折叠这一层"}</small>
                </SurfaceButton>
              ))}
            </div>
            <h3>依存关系</h3>
            <DependencyTree nodes={unit.dependencies} />
            <p className="method-note">
              {analysis.provider.startsWith("spacy")
                ? "结构由 spaCy 英文依存句法模型生成；语法标签仍建议结合上下文复核。"
                : "当前为本地启发式回退分析。安装 spaCy 英文模型后可获得更可靠的依存结构。"}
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
