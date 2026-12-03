import { Button } from "../../components/Controls";
import { useState } from "react";
import type { FormEvent } from "react";
import { apiPost } from "../../lib/api";
import type {
  Evidence,
  PerspectiveAnalysis,
  PerspectiveReport,
} from "../../types/labs";
import {
  SectionHeading,
  StatusMessage,
} from "./shared";

function EvidenceList({ evidence }: { evidence: Evidence[] }) {
  return (
    <div className="evidence-list">
      {evidence.map((item) => (
        <blockquote key={`${item.report_id}-${item.quote}`}>
          <q>{item.quote}</q>
          <footer>
            {item.url ? (
              <a href={item.url} target="_blank" rel="noreferrer">
                {item.source} · {item.report_title}
              </a>
            ) : (
              <span>{item.source} · {item.report_title}</span>
            )}
          </footer>
        </blockquote>
      ))}
    </div>
  );
}

function emptyReport(index: number): PerspectiveReport {
  return { id: `report-${index}`, source: "", title: "", text: "", url: null };
}

export function Perspective() {
  const [event, setEvent] = useState("");
  const [reports, setReports] = useState(() => [emptyReport(1), emptyReport(2)]);
  const [analysis, setAnalysis] = useState<PerspectiveAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const ready = event.trim().length >= 4 && reports.every(
    (report) => report.source.trim() && report.title.trim() && report.text.trim().length >= 40,
  );

  const updateReport = (
    id: string,
    field: "source" | "title" | "text",
    value: string,
  ) => {
    setReports((current) =>
      current.map((report) =>
        report.id === id ? { ...report, [field]: value } : report,
      ),
    );
  };

  const compare = async (formEvent: FormEvent) => {
    formEvent.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await apiPost<PerspectiveAnalysis>(
        "/labs/perspective/compare",
        { event, reports },
      );
      setAnalysis(result);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "对比失败，请重试。");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="lab-section" aria-labelledby="perspective-heading">
      <SectionHeading
        id="perspective-heading"
        eyebrow="Perspective · 多视角阅读"
        title="同一事件，不只一种叙述"
        description="把共同事实、报道重点和措辞倾向并排查看。每一条判断都回到可核验的原句。"
      />
      <form className="lab-input-panel" onSubmit={compare}>
        <div className="field">
          <label htmlFor="perspective-event">共同事件</label>
          <input className="input"
            id="perspective-event"
            value={event}
            onChange={(inputEvent) => setEvent(inputEvent.target.value)}
            maxLength={300}
            minLength={4}
            required
          />
        </div>
        <div className="report-grid">
          {reports.map((report, index) => (
            <fieldset className="report-editor" key={report.id}>
              <legend>报道 {index + 1}</legend>
              <div className="field">
                <label htmlFor={`${report.id}-source`}>来源</label>
                <input className="input"
                  id={`${report.id}-source`}
                  value={report.source}
                  maxLength={120}
                  required
                  onChange={(inputEvent) =>
                    updateReport(report.id, "source", inputEvent.target.value)
                  }
                />
              </div>
              <div className="field">
                <label htmlFor={`${report.id}-title`}>标题</label>
                <input className="input"
                  id={`${report.id}-title`}
                  value={report.title}
                  maxLength={300}
                  required
                  onChange={(inputEvent) =>
                    updateReport(report.id, "title", inputEvent.target.value)
                  }
                />
              </div>
              <div className="field">
                <label htmlFor={`${report.id}-text`}>报道正文</label>
                <textarea className="input"
                  id={`${report.id}-text`}
                  value={report.text}
                  rows={7}
                  minLength={40}
                  maxLength={20000}
                  required
                  onChange={(inputEvent) =>
                    updateReport(report.id, "text", inputEvent.target.value)
                  }
                />
              </div>
            </fieldset>
          ))}
        </div>
        <div className="form-actions">
          {reports.length > 2 && <Button type="button" variant="ghost" disabled={loading}
            onClick={() => setReports((current) => current.slice(0, -1))}>移除末篇</Button>}
          {reports.length < 8 && <Button type="button" disabled={loading}
            onClick={() => setReports((current) => [...current, emptyReport(current.length + 1)])}>添加一篇报道</Button>}
          <Button variant="primary" type="submit" busy={loading} disabled={loading || !ready}>
            {loading ? "正在比对" : "比较报道"}
          </Button>
        </div>
      </form>
      {error ? <StatusMessage tone="error">{error}</StatusMessage> : null}

      {analysis ? (
        <div className="perspective-result">
          <header className="result-header">
            <div>
              <p className="eyebrow">证据对照</p>
              <h3>{analysis.event}</h3>
            </div>
            <span className="method-badge">{analysis.method}</span>
          </header>
          <div className="profile-strip">
            {analysis.report_profiles.map((profile) => (
              <article key={profile.report_id}>
                <span>{profile.source}</span>
                <h4>{profile.stance}</h4>
                <p>{profile.title}</p>
                <small>
                  {profile.framing_cues.length > 0
                    ? `措辞线索：${profile.framing_cues.join(" · ")}`
                    : "未发现显著倾向词"}
                </small>
              </article>
            ))}
          </div>
          <div className="comparison-columns">
            <section>
              <h3>共同事实</h3>
              {analysis.common_facts.length > 0 ? (
                analysis.common_facts.map((fact) => (
                  <article className="comparison-item" key={fact.fact}>
                    <h4>{fact.fact}</h4>
                    <EvidenceList evidence={fact.evidence} />
                  </article>
                ))
              ) : (
                <p className="availability-note">未找到两篇以上报道共享的可核验数字或主题词。</p>
              )}
            </section>
            <section>
              <h3>不同重点</h3>
              {analysis.differences.map((difference) => (
                <article className="comparison-item" key={difference.theme}>
                  <h4>{difference.theme}</h4>
                  <p>{difference.summary}</p>
                  <EvidenceList evidence={difference.evidence} />
                </article>
              ))}
            </section>
          </div>
          <StatusMessage>{analysis.warning}</StatusMessage>
        </div>
      ) : (
        <div className="empty-state">
          <p>从三篇报道开始，对照它们的共识与分歧。</p>
          <span>分析只引用输入原文；共同主题词不等于共同事实。</span>
        </div>
      )}
    </section>
  );
}
