import { useState } from "react";
import { Sparkles } from "lucide-react";
import { Button, Icon } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { apiPost, ApiError } from "../../lib/api";
import { localDay } from "../../lib/learning";

type AiSummary = { summary: string; suggestion: string; evidence: {
  reading_minutes: number; reviews: number; retained: number; new_words: number;
}};

export function AiInsight() {
  const notify = useToast();
  const [aiBusy, setAiBusy] = useState(false);
  const [aiSummary, setAiSummary] = useState<AiSummary | null>(null);
  const [aiVersion, setAiVersion] = useState(0);
  async function explainProgress() {
    setAiBusy(true);
    try {
      const params = new URLSearchParams({ today: localDay(), offset_minutes: String(-new Date().getTimezoneOffset()) });
      setAiSummary(await apiPost<AiSummary>(`/insights/ai-summary?${params}`, {}));
      setAiVersion((version) => version + 1);
    } catch (error) {
      notify(error instanceof ApiError ? error.message : "暂时无法生成学习解读，请重试。", "error");
    } finally {
      setAiBusy(false);
    }
  }
  return <section className="report-band ai-insight" aria-labelledby="ai-summary-heading">
      <div className="section-heading"><h2 className="section-title" id="ai-summary-heading">AI 学习解读</h2></div>
      <div className="ai-insight-intro"><p className="muted">根据近 30 天的阅读和复习记录生成建议。</p>
        <Button disabled={aiBusy} busy={aiBusy} onClick={() => void explainProgress()}><Icon icon={Sparkles} size={16} />{aiSummary ? "重新生成" : "生成解读"}</Button></div>
      {aiBusy ? <div className="ai-insight-loading" role="status">
        <div className="ai-insight-orbit" aria-hidden="true"><span className="ai-insight-orbit-ring" /><span className="ai-insight-orbit-ring ai-insight-orbit-ring-outer" /><span className="ai-insight-orbit-core"><Icon icon={Sparkles} size={24} /></span></div>
        <div className="ai-insight-loading-copy"><strong>正在解读你的学习轨迹</strong><p>正在整理近 30 天的学习记录，请稍候。</p>
          <div className="ai-insight-sources" aria-hidden="true"><span>阅读记录</span><span>词汇积累</span><span>复习表现</span></div>
        </div>
      </div> : aiSummary && <div className="ai-insight-result" key={aiVersion}>
        <div className="ai-insight-result-main"><div className="ai-insight-result-icon" aria-hidden="true"><Icon icon={Sparkles} size={20} /></div>
          <div><h3>学习概况</h3><p className="ai-insight-summary">{aiSummary.summary}</p></div></div>
        <div className="ai-insight-suggestion"><h3>接下来可以尝试</h3><p>{aiSummary.suggestion}</p></div>
        <div className="ai-insight-evidence"><span className="ai-insight-evidence-label">近 30 天的数据依据</span>
          <ul><li>阅读 <strong>{aiSummary.evidence.reading_minutes}</strong> 分钟</li><li>新增 <strong>{aiSummary.evidence.new_words}</strong> 词</li><li>复习 <strong>{aiSummary.evidence.reviews}</strong> 次</li><li>记住 <strong>{aiSummary.evidence.retained}</strong> 次</li></ul>
          <p>AI 生成，请结合记录判断。</p></div>
      </div>}
    </section>;
}
