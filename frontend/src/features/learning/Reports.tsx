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
import { IndependenceIndex } from "../labs/IndependenceIndex";

const ranges = [{ label: "近 7 天", length: 7 }, { label: "近 30 天", length: 30 }, { label: "全部", length: 182 }];

export function Reports({ data, loading, theme }: { data: StudyReport | null; loading: boolean; theme: "light" | "dark" }) {
  const [period, setPeriod] = useState(1);
  const [showObservation, setShowObservation] = useState(false);
  if (loading) return <StudyPage title="学习报告" eyebrow="READING JOURNAL"><StudyLoading /></StudyPage>;
  if (!data) return <StudyPage title="学习报告" eyebrow="READING JOURNAL">
    <StudyEmpty href="/">学习报告暂时不可用。请确认本地服务已启动。</StudyEmpty>
  </StudyPage>;
  return <ReportBody data={data} period={period} setPeriod={setPeriod} theme={theme}
    showObservation={showObservation} setShowObservation={setShowObservation} />;
}

function ReportBody({ data, period, setPeriod, theme, showObservation, setShowObservation }: {
  data: StudyReport; period: number; setPeriod: (period: number) => void; theme: "light" | "dark";
  showObservation: boolean; setShowObservation: (show: boolean) => void;
}) {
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
    <section className="report-band">
      <Button aria-expanded={showObservation} onClick={() => setShowObservation(!showObservation)}>
        {showObservation ? "收起阅读观察" : "记录独立阅读观察"}
      </Button>
      {showObservation && <IndependenceIndex showEvidence={false} />}
    </section>
    <ReadingTrend days={shown} theme={theme} />
  </StudyPage>;
}
