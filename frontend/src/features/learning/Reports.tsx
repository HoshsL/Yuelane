import { Tabs } from "../../components/Tabs";
import { useMemo, useState } from "react";
import { ArrowUpRight, BookOpen } from "lucide-react";
import { Button, Checkbox, Icon, Input } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { updateMe } from "../../lib/users";
import type { StudyGoals } from "../../lib/users";
import { articleHref } from "../../lib/articles";
import type { StudyReport } from "./types";
import { StudyEmpty, StudyLoading, StudyPage } from "../../components/StudyPage";
import { AbilityRadar } from "./AbilityRadar";
import { StudyCalendar } from "./StudyCalendar";
import { ReadingTrend } from "./ReadingTrend";
import { PracticeEvidence } from "../practice/PracticeEvidence";

const ranges = [{ label: "近 7 天", length: 7 }, { label: "近 30 天", length: 30 }, { label: "全部", length: 182 }];

export function Reports({ data, loading, theme }: { data: StudyReport | null; loading: boolean; theme: "light" | "dark" }) {
  const [period, setPeriod] = useState(1);
  if (loading) return <StudyPage title="学习报告" eyebrow="READING JOURNAL"><StudyLoading /></StudyPage>;
  if (!data) return <StudyPage title="学习报告" eyebrow="READING JOURNAL">
    <StudyEmpty href="/">学习报告暂时不可用。请确认本地服务已启动。</StudyEmpty>
  </StudyPage>;
  return <ReportBody data={data} period={period} setPeriod={setPeriod} theme={theme} />;
}

function GoalsEditor({ initial, streak, met }: { initial: StudyGoals; streak: number; met: number }) {
  const notify = useToast();
  const [goals, setGoals] = useState(initial);
  const [busy, setBusy] = useState(false);

  async function save() {
    if (busy) return;
    setBusy(true);
    try {
      await updateMe({ goals });
      notify("每日目标已保存。", "success");
    } catch {
      notify("目标未保存，请再试一次。", "error");
    } finally {
      setBusy(false);
    }
  }

  return <section className="report-panel goals-editor" aria-labelledby="goals-heading">
    <div className="section-heading"><h2 className="section-title" id="goals-heading">每日目标</h2>
      <small className="muted">连续 {streak} 天 · 近 30 天达标 {met} 天</small></div>
    <div className="goals-fields">
      <label>阅读分钟<Input type="number" min={1} max={240} value={goals.daily_minutes}
        onChange={(event) => setGoals({ ...goals, daily_minutes: Number(event.target.value) })} /></label>
      <label>新增词汇<Input type="number" min={1} max={100} value={goals.daily_words}
        onChange={(event) => setGoals({ ...goals, daily_words: Number(event.target.value) })} /></label>
      <label>提醒时间<Input type="time" value={goals.reminder_time}
        onChange={(event) => setGoals({ ...goals, reminder_time: event.target.value })} /></label>
      <Checkbox checked={goals.reminder_enabled}
        onChange={(event) => setGoals({ ...goals, reminder_enabled: event.target.checked })}>开启提醒</Checkbox>
      <Button variant="primary" busy={busy} disabled={busy} onClick={() => void save()}>保存目标</Button>
    </div>
  </section>;
}

function ReportBody({ data, period, setPeriod, theme }: {
  data: StudyReport; period: number; setPeriod: (period: number) => void; theme: "light" | "dark";
}) {
  const shown = useMemo(() => [...data.days].sort((a, b) => a.date.localeCompare(b.date))
    .slice(-ranges[period].length), [data.days, period]);
  const minutes = shown.reduce((sum, day) => sum + day.minutes, 0);
  const knownArticles = new Set(shown.flatMap((day) => day.articleIds)).size;
  const newWords = shown.reduce((sum, day) => sum + day.words, 0);
  const reviewed = shown.reduce((sum, day) => sum + day.reviewed, 0);
  const retained = shown.reduce((sum, day) => sum + day.retained, 0);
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
    <GoalsEditor initial={data.goals} streak={data.streak_days} met={data.goal_met_days} />
    {data.reading_speed_trend.length > 0 && <section className="report-panel" aria-labelledby="speed-heading">
      <div className="section-heading"><h2 className="section-title" id="speed-heading">阅读速度趋势</h2>
        <small className="muted">词 / 分钟</small></div>
      <ul className="speed-trend">
        {data.reading_speed_trend.slice(-7).map((point) =>
          <li key={point.date}><span>{point.date.slice(5)}</span><strong>{point.wpm}</strong></li>)}
      </ul>
    </section>}
    <PracticeEvidence from={shown[0]?.date} />
    <div className="report-overview report-band">
      <StudyCalendar data={data} />
      <section className="report-panel" aria-labelledby="ability-heading">
        <div className="section-heading"><h2 className="section-title" id="ability-heading">能力画像</h2><small className="muted">满分 100</small></div>
        <AbilityRadar skills={data.skills} />
      </section>
    </div>
    <ReadingTrend days={shown} theme={theme} />
    {data.articles.length > 0 && <section className="report-band" aria-labelledby="recent-heading"><h2 className="section-title" id="recent-heading">最近阅读</h2>
      <ul className="report-recent">{data.articles.slice(0, 5).map((article) => <li key={article.id}>
        <a href={articleHref(article.id)}>
          {article.cover ? <img src={article.cover} alt="" width={48} height={64} loading="lazy" /> : <span className="recent-cover"><Icon icon={BookOpen} size={20} /></span>}
          <span><strong lang="en">{article.title}</strong>
            <small>{[article.source, article.date.slice(5), article.progress === 100 ? "已读完" : "已读 " + article.progress + "%"].filter(Boolean).join(" · ")}</small></span>
          <Icon icon={ArrowUpRight} />
        </a>
      </li>)}</ul>
    </section>}
  </StudyPage>;
}
