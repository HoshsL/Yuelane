import { useMemo, useState } from "react";
import { ArrowUpRight, BookOpen } from "lucide-react";
import { ActiveIndicator } from "../../components/ActiveIndicator";
import { Icon } from "../../components/Controls";
import { articleHref } from "../../lib/articles";
import type { StudyReport } from "./types";
import { StudyEmpty, StudyLoading, StudyPage } from "./StudyPage";
import { AbilityRadar } from "./AbilityRadar";
import { StudyCalendar } from "./StudyCalendar";
import { ReadingTrend } from "./ReadingTrend";

const ranges = [{ label: "近 7 天", length: 7 }, { label: "近 30 天", length: 30 }, { label: "全部", length: 182 }];

export function Reports({ data, loading, theme }: { data: StudyReport | null; loading: boolean; theme: "light" | "dark" }) {
  const [period, setPeriod] = useState(1);
  if (loading) return <StudyPage title="学习报告"><StudyLoading /></StudyPage>;
  if (!data) return <StudyPage title="学习报告">
    <StudyEmpty href="/">学习报告暂时不可用。请确认本地服务已启动。</StudyEmpty>
  </StudyPage>;
  return <ReportBody data={data} period={period} setPeriod={setPeriod} theme={theme} />;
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
  return <StudyPage title="学习报告"
    aside={<div className="theme-tabs" role="group" aria-label="报告周期">
      {ranges.map(({ label }, index) => <button key={label} type="button" aria-pressed={period === index} onClick={() => setPeriod(index)}><span data-indicator-label>{label}</span></button>)}
      <ActiveIndicator selection={String(period)} activeSelector='[aria-pressed="true"]' />
    </div>}>
    <dl className="report-metrics">
      <div><dt>阅读时长</dt><dd>{minutes >= 60 && <>{Math.floor(minutes / 60)}<small> 小时 </small></>}{minutes % 60}<small> 分钟</small></dd></div>
      <div><dt>阅读文章</dt><dd>{knownArticles}<small> 篇</small></dd></div>
      <div><dt>新增词汇</dt><dd>{newWords}<small> 个</small></dd></div>
      <div><dt>复习保持率</dt><dd>{reviewed ? Math.round(100 * retained / reviewed) + "%" : "—"}</dd></div>
    </dl>
    <div className="report-overview report-band">
      <StudyCalendar data={data} />
      <section className="report-panel" aria-labelledby="ability-heading">
        <div className="section-heading"><h2 className="section-title" id="ability-heading">能力画像</h2><small className="muted">满分 100</small></div>
        <AbilityRadar skills={data.skills} theme={theme} />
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
