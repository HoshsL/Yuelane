import { useEffect, useState } from "react";
import { ArrowUpRight, Bookmark, FileText, RefreshCw, X } from "lucide-react";
import { Tabs } from "../../components/Tabs";
import { ActionLink, Button, Icon, IconButton, SelectControl } from "../../components/Controls";
import { articleHref, DIFFICULTIES, refreshOnlineArticles, TOPICS } from "../../lib/articles";
import type { ArticleSummary, Difficulty, Duration } from "../../lib/articles";
import { titleLanguage } from "../../lib/articleTitle";
import { ArticleList } from "./ArticleList";
import { ArticleMeta } from "./ArticleMeta";
import { PersonalArticles } from "./PersonalArticles";
import type { DiscoveryLibrary } from "./useDiscovery";

const themes = [["", "全部"], ...Object.entries(TOPICS)] as const;
const durations = { short: "不到 5 分钟", medium: "5–10 分钟", long: "超过 10 分钟" } as const;

export function Discovery({ library, onImport, onBookmark, isBookmarking, bookmarkError }: {
  library: DiscoveryLibrary;
  onImport: () => void;
  onBookmark: (article: ArticleSummary) => void;
  isBookmarking: boolean;
  bookmarkError: string;
}) {
  const [refreshing, setRefreshing] = useState(false);
  const [refreshStatus, setRefreshStatus] = useState<{ message: string; failed: boolean } | null>(null);

  useEffect(() => {
    if (!refreshStatus || refreshStatus.failed) return;
    const timer = window.setTimeout(() => setRefreshStatus(null), 3500);
    return () => window.clearTimeout(timer);
  }, [refreshStatus]);
  const recommended = library.reading.data?.recommended;
  const continuation = library.reading.data?.continuation;
  const recommendationReason = library.reading.data?.recommendation_reason;
  const feature = continuation ?? recommended;

  async function refresh() {
    if (refreshing) return;
    setRefreshing(true);
    setRefreshStatus(null);
    try {
      const result = await refreshOnlineArticles();
      setRefreshStatus({
        message: (result.added ? "新增 " + result.added + " 篇文章。" : "没有新增文章。")
          + (result.failed ? " 有 " + result.failed + " 个来源暂时无法更新。" : ""),
        failed: result.failed > 0,
      });
      library.reload();
    } catch {
      setRefreshStatus({ message: "外刊暂时无法更新，请重试。", failed: true });
    } finally {
      setRefreshing(false);
    }
  }

  return <main id="main-content" className="library-content page-content" tabIndex={-1}>
    <h1 className="sr-only" tabIndex={-1}>发现</h1>
    <div className="discovery-opening">
      <section className="editorial-hero" data-cover={Boolean(feature?.cover) || undefined}
        data-start={(!feature && Boolean(library.reading.data) && !library.reading.failed) || undefined}
        aria-labelledby="recommend-title">
        <div className="hero-copy">
          <h2 className="editorial-kicker" id="recommend-title">{continuation ? "继续阅读" : "今日推荐"}</h2>
          {feature ? <>
            <h3 className="hero-title" lang={titleLanguage(feature.title)}>
              <a href={articleHref(feature.id)}>{feature.title}</a>
            </h3>
            {feature.intro && <p className="hero-intro" lang="en">{feature.intro}</p>}
            <ArticleMeta article={feature} history={Boolean(continuation)} />
            {!continuation && recommendationReason && <p className="recommendation-note">{recommendationReason}</p>}
            {continuation && <progress className="resume-progress" value={continuation.reading.fraction} max={1}
              aria-label="文章阅读进度" />}
            <div className="hero-actions">
              <ActionLink href={articleHref(feature.id)}>{continuation ? "继续阅读" : "开始阅读"}</ActionLink>
              <Button variant="ghost" aria-pressed={feature.reading.bookmarked} disabled={isBookmarking}
                onClick={() => onBookmark(feature)}>
                <Icon icon={Bookmark} />{feature.reading.bookmarked ? "已收藏" : "收藏"}
              </Button>
            </div>
            {bookmarkError && <p className="error-text" role="alert">{bookmarkError}</p>}
          </> : library.reading.failed
            ? <div className="list-message"><p role="alert">今日推荐暂时无法载入。</p><Button onClick={library.reload}>重试</Button></div>
            : library.reading.data ? <div className="discovery-start">
              <div>
                <h3 className="hero-title">从一篇英文原文开始</h3>
                <p role="status" className="discovery-note">暂无待开始的推荐。选一篇已有文章，或把想读的英文原文带进来。</p>
              </div>
              <div className="discovery-start-actions">
                <Button variant="primary" aria-haspopup="dialog" onClick={onImport}><Icon icon={FileText} />导入文章</Button>
                <ActionLink href="#browse-title" variant="ghost">分类浏览<Icon icon={ArrowUpRight} /></ActionLink>
              </div>
            </div> : <p role="status" className="discovery-note">正在载入推荐…</p>}
        </div>
        {feature?.cover && <img className="article-cover" src={feature.cover.src}
          srcSet={feature.cover.srcSet} sizes="(max-width: 767px) 90vw, 548px" width={1104} height={736}
          alt={feature.cover.alt} fetchPriority="high" />}
      </section>
    </div>

    <section className="catalog" aria-labelledby="browse-title">
      <div className="section-heading">
        <h2 className="section-title" id="browse-title">分类浏览</h2>
        {library.reading.data?.feeds_configured && <Button variant="ghost" onClick={() => void refresh()}
          busy={refreshing} disabled={refreshing}><Icon icon={RefreshCw} />更新外刊</Button>}
      </div>
      <div className="refresh-status-region" role="status" aria-live="polite" aria-atomic="true">
        {refreshStatus && <div className="refresh-status">
          <span>{refreshStatus.message}</span>
          {refreshStatus.failed && <IconButton icon={X} label="关闭更新提示" onClick={() => setRefreshStatus(null)} />}
        </div>}
      </div>
      <div className="catalog-filters">
        <Tabs role="tablist" label="文章主题" value={library.topic} idPrefix="topic"
          ariaControls="browse-results"
          items={themes.map(([value, label]) => ({ id: value, label }))}
          onChange={(value) => library.changeTopic(value as DiscoveryLibrary["topic"])} />
        <div className="catalog-controls">
          <label>难度<SelectControl className="difficulty-filter" value={library.difficulty}
            onChange={(event) => library.changeDifficulty(event.target.value as Difficulty | "")}>
            <option value="">不限</option>
            {Object.entries(DIFFICULTIES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </SelectControl></label>
          <label>阅读时长<SelectControl className="duration-filter" value={library.duration}
            onChange={(event) => library.changeDuration(event.target.value as Duration | "")}>
            <option value="">不限</option>
            {Object.entries(durations).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </SelectControl></label>
        </div>
      </div>
      <div id="browse-results" role="tabpanel" aria-labelledby={"topic-" + themes.findIndex(([value]) => value === library.topic)}>
        <ArticleList {...library.browsing} setOffset={library.setOffset} retry={library.reload}
          empty={library.reading.data?.feeds_configured === false && !library.topic && !library.difficulty && !library.duration
            ? "暂未接入外刊来源。" : "没有符合条件的文章。"} />
      </div>
    </section>
    <PersonalArticles library={library} onImport={onImport} />
  </main>;
}
