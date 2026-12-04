import { Tabs } from "../../components/Tabs";
import { useEffect, useMemo, useState } from "react";
import { Checkbox, Input } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { localDay } from "../../lib/learning";
import { updateMe } from "../../lib/users";
import type { StudyGoals } from "../../lib/users";
import type { StudyReport, StudyDay } from "./types";
import { StudyEmpty, StudyLoading, StudyPage } from "../../components/StudyPage";
import { AbilityRadar } from "./AbilityRadar";
import { StudyCalendar } from "./StudyCalendar";
import { ReadingTrend } from "./ReadingTrend";
import { PracticeEvidence } from "../practice/PracticeEvidence";
import { GoalRings } from "./GoalRings";
import { GoalCalendar } from "./GoalCalendar";
import { SpeedTrendChart } from "./SpeedTrendChart";
import { closedRings, dayProgress, goalRings } from "./goalProgress";
import type { GoalKey } from "./goalProgress";

const ranges = [{ label: "近 7 天", length: 7 }, { label: "近 30 天", length: 30 }, { label: "全部", length: 182 }];

function readFlag(key: string) {
  try { return window.localStorage.getItem(key) === "1"; } catch { return false; }
}

function writeFlag(key: string) {
  try { window.localStorage.setItem(key, "1"); } catch { /* 存储不可用时仅跳过去重 */ }
}

function pad(value: number) {
  return String(value).padStart(2, "0");
}

export function Reports({ data, loading, theme }: { data: StudyReport | null; loading: boolean; theme: "light" | "dark" }) {
  const [period, setPeriod] = useState(1);
  if (loading) return <StudyPage title="学习报告" eyebrow="READING JOURNAL"><StudyLoading /></StudyPage>;
  if (!data) return <StudyPage title="学习报告" eyebrow="READING JOURNAL">
    <StudyEmpty href="/">学习报告暂时不可用。请确认本地服务已启动。</StudyEmpty>
  </StudyPage>;
  return <ReportBody data={data} period={period} setPeriod={setPeriod} theme={theme} />;
}

function GoalsEditor({ initial, streak, met, days }: {
  initial: StudyGoals; streak: number; met: number; days: StudyDay[];
}) {
  const notify = useToast();
  const [goals, setGoals] = useState(initial);
  const [busy, setBusy] = useState(false);
  const today = localDay(new Date());
  const progress = dayProgress(days.find((day) => day.date === today));
  const rings = goalRings(progress, goals);
  const closed = closedRings(rings) === 3;

  useEffect(() => {
    if (!closed) return;
    const key = `yuelane:goal-closed:${today}`;
    if (readFlag(key)) return;
    writeFlag(key);
    notify("今日三项目标已达成，三环闭合。", "success");
  }, [closed, today, notify]);

  useEffect(() => {
    if (!goals.reminder_enabled) return;
    const check = () => {
      const now = new Date();
      if (`${pad(now.getHours())}:${pad(now.getMinutes())}` !== goals.reminder_time) return;
      const key = `yuelane:goal-reminder:${localDay(now)}`;
      if (readFlag(key)) return;
      writeFlag(key);
      notify("阅读提醒：该完成今日目标了。", "info");
    };
    check();
    const timer = window.setInterval(check, 30_000);
    return () => window.clearInterval(timer);
  }, [goals.reminder_enabled, goals.reminder_time, notify]);

  function changeGoal(key: GoalKey, value: number) {
    const field = key === "minutes" ? "daily_minutes" : key === "words" ? "daily_words" : "daily_articles";
    setGoals((current) => ({ ...current, [field]: Math.max(1, Math.round(value || 1)) }));
  }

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

  return <section className="report-band goals-editor" aria-labelledby="goals-heading">
    <div className="section-heading"><h2 className="section-title" id="goals-heading">每日目标</h2>
      <small className="muted">连续 {streak} 天 · 近 30 天三环闭合 {met} 天</small></div>
    <div className="goals-content">
      <GoalRings goals={goals} progress={progress} onChange={changeGoal}
        onSave={() => void save()} busy={busy} />
      <GoalCalendar days={days} goals={goals} />
    </div>
    <div className="goals-reminder">
      <label>提醒时间<Input type="time" value={goals.reminder_time}
        onChange={(event) => setGoals({ ...goals, reminder_time: event.target.value })} /></label>
      <Checkbox checked={goals.reminder_enabled}
        onChange={(event) => setGoals({ ...goals, reminder_enabled: event.target.checked })}>开启提醒</Checkbox>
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
    <div className="report-overview report-band">
      <StudyCalendar data={data} />
      <section className="report-panel" aria-labelledby="ability-heading">
        <div className="section-heading"><h2 className="section-title" id="ability-heading">能力画像</h2></div>
        <AbilityRadar skills={data.skills} />
      </section>
    </div>
    <GoalsEditor initial={data.goals} streak={data.streak_days} met={data.goal_met_days} days={data.days} />
    {data.reading_speed_trend.length > 0 && <section className="report-band" aria-labelledby="speed-heading">
      <div className="section-heading"><h2 className="section-title" id="speed-heading">阅读速度趋势</h2>
        <small className="muted">词 / 分钟</small></div>
      <SpeedTrendChart points={data.reading_speed_trend.slice(-7)} />
    </section>}
    <PracticeEvidence from={shown[0]?.date} />
    <ReadingTrend days={shown} theme={theme} />
  </StudyPage>;
}
