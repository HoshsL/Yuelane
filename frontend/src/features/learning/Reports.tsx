import { Tabs } from "../../components/Tabs";
import { useMemo, useState } from "react";
import { localDay } from "../../lib/learning";
import type { StudyReport } from "./types";
import { StudyEmpty, StudyLoading, StudyPage } from "../../components/StudyPage";
import { AbilityRadar } from "./AbilityRadar";
import { StudyCalendar } from "./StudyCalendar";
import { ReadingTrend } from "./ReadingTrend";
import { PracticeEvidence } from "../practice/PracticeEvidence";
import { GoalRings } from "./GoalRings";
import { GoalCalendar } from "./GoalCalendar";
import { SpeedTrendChart } from "./SpeedTrendChart";
import { dayProgress } from "./goalProgress";
import { Button } from "../../components/Controls";
import { Sparkles } from "lucide-react";
import { Icon } from "../../components/Controls";
import { apiPost, ApiError } from "../../lib/api";
import { useToast } from "../../components/Toast";

const ranges = [{ label: "近 7 天", length: 7 }, { label: "近 30 天", length: 30 }, { label: "全部", length: 182 }];
type AiSummary = { summary: string; suggestion: string; evidence: {
  reading_minutes: number; reviews: number; retained: number; new_words: number;
}};

export function Reports({ data, loading, theme }: { data: StudyReport | null; loading: boolean; theme: "light" | "dark" }) {
  const [period, setPeriod] = useState(1);
  if (loading) return <StudyPage title="学习报告" eyebrow="READING JOURNAL"><StudyLoading /></StudyPage>;
  if (!data) return <StudyPage title="学习报告" eyebrow="READING JOURNAL">
    <StudyEmpty href="/">学习报告暂时不可用。请确认本地服务已启动。</StudyEmpty>
  </StudyPage>;
  return <ReportBody data={data} period={period} setPeriod={setPeriod} theme={theme} />;
}

function ReportBody({ data, period, setPeriod, theme }: {
  data: StudyReport; period: number; setPeriod: (period: number) => void; theme: "light" | "dark";
}) {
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
  const shown = useMemo(() => [...data.days].sort((a, b) => a.date.localeCompare(b.date))
    .slice(-ranges[period].length), [data.days, period]);
  const minutes = shown.reduce((sum, day) => sum + day.minutes, 0);
  const knownArticles = new Set(shown.flatMap((day) => day.articleIds)).size;
  const newWords = shown.reduce((sum, day) => sum + day.words, 0);
  const reviewed = shown.reduce((sum, day) => sum + day.reviewed, 0);
  const retained = shown.reduce((sum, day) => sum + day.retained, 0);
  const today = localDay();
  return <StudyPage title="学习报告" eyebrow="READING JOURNAL"
    aside={<Tabs label="报告周期" value={String(period)}
      items={ranges.map(({ label }, index) => ({ id: String(index), label }))}
      onChange={(id) => setPeriod(Number(id))} />}>
    <dl className="report-metrics">
      <div><dt>阅读时长</dt><dd>{minutes >= 60 && <>{Math.floor(minutes / 60)}<small> 小时 </small></>}{minutes % 60}<small> 分钟</small></dd></div>
      <div><dt>阅读文章</dt><dd>{knownArticles}<small> 篇</small></dd></div>
      <div><dt>新增词汇</dt><dd>{newWords}<small> 个</small></dd></div>
      <div><dt>复习保持率</dt><dd>{reviewed ? Math.round(100 * retained / reviewed) + "%" : "—"}</dd></div>
      <div><dt>连续学习</dt><dd>{data.streak_days}<small> 天</small></dd></div>
      <div><dt>每千词查词</dt><dd>{data.lookup_density}<small> 次</small></dd></div>
    </dl>
    <div className="report-overview report-band">
      <StudyCalendar data={data} />
      <section className="report-panel" aria-labelledby="ability-heading">
        <div className="section-heading"><h2 className="section-title" id="ability-heading">能力画像</h2></div>
        <AbilityRadar skills={data.skills} />
      </section>
    </div>
    <section className="report-band" aria-labelledby="rings-heading">
      <div className="section-heading"><h2 className="section-title" id="rings-heading">今日三环</h2>
        <small className="muted">近 30 天三环闭合 {data.goal_met_days} 天</small></div>
      <div className="goals-content">
        <GoalRings goals={data.goals} progress={dayProgress(data.days.find((day) => day.date === today))} />
        <GoalCalendar days={data.days} goals={data.goals} />
      </div>
    </section>
    {data.reading_speed_trend.length > 0 && <section className="report-band" aria-labelledby="speed-heading">
      <div className="section-heading"><h2 className="section-title" id="speed-heading">阅读速度趋势</h2></div>
      <SpeedTrendChart points={data.reading_speed_trend.slice(-7)} />
    </section>}
    <PracticeEvidence from={shown[0]?.date} />
    <section className="report-band ai-insight" aria-labelledby="ai-summary-heading">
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
    </section>
    <ReadingTrend days={shown} theme={theme} />
  </StudyPage>;
}
