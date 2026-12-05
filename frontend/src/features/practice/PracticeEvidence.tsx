import { useEffect, useId, useState } from "react";
import { ArrowRight } from "lucide-react";
import { ActionLink, Icon } from "../../components/Controls";
import { localDay } from "../../lib/learning";
import { loadPracticeHistory, practiceLabels } from "../../lib/practice";
import type { PracticeKind, PracticeResult } from "../../lib/practice";

const kinds = Object.keys(practiceLabels) as PracticeKind[];
const dateLabel = new Intl.DateTimeFormat("zh-CN", { month: "numeric", day: "numeric" });

export function PracticeEvidence({ from }: { from?: string }) {
  const heading = useId();
  const [history, setHistory] = useState<PracticeResult[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    loadPracticeHistory()
      .then((items) => { if (active) setHistory(items); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);

  const records = history?.filter((item) => !from || localDay(new Date(item.submitted_at)) >= from);
  return <section className="report-band practice-evidence" aria-labelledby={heading}>
    <div className="section-heading">
      <h2 className="section-title" id={heading}>独立阅读记录</h2>
      <ActionLink href="/practice" variant="secondary">去练习<Icon icon={ArrowRight} /></ActionLink>
    </div>
    {failed ? <p role="alert" className="muted">练习记录暂时无法载入。</p>
      : !records ? <p role="status" className="muted">正在载入练习记录…</p>
      : records.length === 0 ? <p className="muted">这段时间还没有可核对的练习记录。</p>
      : <div className="practice-evidence-layout">
        <dl className="practice-chart" aria-label="各类练习的正确率和题数">
          {kinds.map((kind) => {
            const scored = records.filter((item) => item.kind === kind);
            const total = scored.reduce((sum, item) => sum + item.total, 0);
            const correct = scored.reduce((sum, item) => sum + item.correct, 0);
            const percent = total ? Math.round(100 * correct / total) : null;
            return <div className="practice-chart-row" key={kind}>
              <dt>{practiceLabels[kind]}</dt>
              <dd>
                <div className="practice-chart-values"><strong>{percent === null ? "暂无样本" : `${percent}%`}</strong><span>{correct} / {total} 题</span></div>
                <div className="practice-chart-track" aria-hidden="true">{percent !== null && <span style={{ width: `${percent}%` }} />}</div>
              </dd>
            </div>;
          })}
        </dl>
        <ul className="practice-history" aria-label="最近的练习结果">
          {records.slice(0, 6).map((item) => <li key={item.id}>
            <time dateTime={item.submitted_at}>{dateLabel.format(new Date(item.submitted_at))}</time>
            <span>{item.interval_days ? `第 ${item.interval_days} 天复测` : practiceLabels[item.kind]}</span>
            <strong>{item.correct} / {item.total} 题</strong>
          </li>)}
        </ul>
        {history?.length === 100 && <p className="muted">统计范围为最近 100 次练习。</p>}
      </div>}
  </section>;
}
