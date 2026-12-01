import { useState } from "react";
import type { ComponentProps, FormEvent, KeyboardEvent, ReactNode } from "react";
import { ArrowRight, Bookmark, ChevronDown, Plus, RefreshCw } from "lucide-react";
import { ActiveIndicator } from "../../components/ActiveIndicator";
import { ActionLink, Button, Icon } from "../../components/Controls";
import { ApiError, articleHref, createGroup, DIFFICULTIES, moveToGroup, refreshOnlineArticles, TOPICS } from "../../lib/articles";
import type { ArticlePage, ArticleSummary, Difficulty, Duration } from "../../lib/articles";
import { titleLanguage } from "../../lib/articleTitle";
import type { DiscoveryLibrary } from "./useDiscovery";
import { ResultsMotion } from "./ResultsMotion";

const themes = [["", "全部"], ...Object.entries(TOPICS)] as const;
const durations = { short: "不到 5 分钟", medium: "5–10 分钟", long: "超过 10 分钟" } as const;
const pageSize = 8;

function DiscoverySelect({ className, ...props }: ComponentProps<"select">) {
  return <span className={className ? "discovery-select " + className : "discovery-select"}>
    <select className="input" {...props} />
    <Icon icon={ChevronDown} />
  </span>;
}

function percent(article: ArticleSummary) {
  return Math.min(99, Math.floor(article.reading.fraction * 100));
}

function ArticleMeta({ article, history = false, origin = false }: {
  article: ArticleSummary;
  history?: boolean;
  origin?: boolean;
}) {
  const metadata = [
    article.source ?? (origin ? (article.origin === "online" ? "外刊" : "自定义文章") : null),
    article.difficulty && DIFFICULTIES[article.difficulty],
    article.reading_minutes + " 分钟",
    TOPICS[article.topic],
  ].filter(Boolean).join(" · ");
  const read = article.reading.fraction >= 1 ? "已读完"
    : percent(article) ? "已读 " + percent(article) + "%" : "已开始";
  return <p className="article-meta">
    <span>{metadata}</span>
    {history && article.has_history && <span className="reading-status">{read}</span>}
  </p>;
}

function ArticleList({ page, failed, pending, displayedOffset, resultKey, setOffset, retry, empty, actions, origin }: {
  page?: ArticlePage;
  failed: boolean;
  pending: boolean;
  displayedOffset: number;
  resultKey?: string;
  setOffset: (offset: number) => void;
  retry: () => void;
  empty: string;
  actions?: (article: ArticleSummary) => ReactNode;
  origin?: boolean;
}) {
  return (
    <ResultsMotion pending={pending}>
      {failed && <div className="list-message"><p role="alert">无法载入文章列表。</p><Button onClick={retry}>重试</Button></div>}
      {!page && !failed && <p role="status" className="list-message">正在载入文章…</p>}
      {page && <div className="catalog-page-enter" key={resultKey + ":" + page.items.map(({ id }) => id).join(",")}>
        {page.items.length === 0
          ? <p className="list-message" role="status">{empty}</p>
          : <ul className="catalog-list">
            {page.items.map((article) => (
              <li className="article-row" key={article.id}>
                <a href={articleHref(article.id)} className="catalog-link">
                  <div>
                    <h3 lang={titleLanguage(article.title)}>{article.title}</h3>
                    <ArticleMeta article={article} history origin={origin} />
                  </div>
                  <Icon icon={ArrowRight} />
                </a>
                {actions?.(article)}
              </li>
            ))}
          </ul>}
      </div>}
      {page && (page.has_more || displayedOffset > 0) && <div className="pagination">
        <Button disabled={displayedOffset === 0} onClick={() => { if (!pending) setOffset(displayedOffset - pageSize); }}>上一页</Button>
        <Button disabled={!page.has_more} onClick={() => { if (!pending) setOffset(displayedOffset + pageSize); }}>下一页</Button>
      </div>}
    </ResultsMotion>
  );
}

function PersonalArticles({ library, onImport }: { library: DiscoveryLibrary; onImport: () => void }) {
  const [creating, setCreating] = useState(false);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [notice, setNotice] = useState("");
  const grouped = library.shelf === "imported";
  const groups = library.groups.data;

  async function addGroup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name") ?? "").trim();
    if (!name || pending) return;
    setPending(true);
    setMessage("");
    setNotice("");
    try {
      const created = await createGroup(name);
      library.reload();
      setCreating(false);
      setNotice("已创建「" + created.name + "」。");
    } catch (error) {
      setMessage(error instanceof ApiError && error.status === 409 ? "这个分组名称已经存在。" : "分组未保存，请重试。");
    } finally {
      setPending(false);
    }
  }

  async function move(article: ArticleSummary, value: string) {
    setPending(true);
    setMessage("");
    setNotice("");
    try {
      await moveToGroup(article.id, value ? Number(value) : null);
      library.reload();
      setNotice("文章分组已更新。");
    } catch {
      setMessage("文章分组未更新，请重试。");
    } finally {
      setPending(false);
    }
  }

  return <section className="catalog" aria-labelledby="personal-title">
    <div className="section-heading">
      <div>
        <h2 className="section-title" id="personal-title">我的文章</h2>
        <p className="discovery-note">粘贴英文正文，即可保存为自己的读本。</p>
      </div>
      <Button aria-haspopup="dialog" onClick={onImport}><Icon icon={Plus} />导入文章</Button>
    </div>
    <div className="catalog-filters">
      <div className="theme-tabs" role="group" aria-label="我的文章来源">
        <button type="button" aria-pressed={grouped} onClick={() => library.changeShelf("imported")}>
          <span data-indicator-label>已导入</span>
        </button>
        <button type="button" aria-pressed={!grouped} onClick={() => library.changeShelf("saved")}>
          <span data-indicator-label>已收藏</span>
        </button>
        <ActiveIndicator selection={library.shelf} activeSelector='[aria-pressed="true"]' />
      </div>
      {groups && <div className="catalog-controls shelf-controls" data-hidden={!grouped || undefined} inert={!grouped}>
        <label>分组
          <DiscoverySelect className="group-filter" value={library.group ?? ""} onChange={(event) => library.changeGroup(
            event.target.value === "" ? undefined : Number(event.target.value)
          )}>
            <option value="">全部分组</option>
            <option value={0}>未分组</option>
            {groups.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </DiscoverySelect>
        </label>
        <Button variant="ghost" aria-expanded={creating} onClick={() => setCreating((value) => !value)}>
          <Icon icon={Plus} />新建分组
        </Button>
      </div>}
    </div>
    {grouped && library.groups.failed && <div className="list-message">
      <p role="alert">无法载入分组。</p><Button onClick={library.reload}>重试</Button>
    </div>}
    {grouped && creating && <form className="group-editor content-change" onSubmit={addGroup}>
      <label className="field">分组名称<input className="input" name="name" maxLength={48} required /></label>
      <Button type="submit" variant="primary" busy={pending} disabled={pending}>创建</Button>
      <Button disabled={pending} onClick={() => { setCreating(false); setMessage(""); }}>取消</Button>
    </form>}
    {grouped && message && <p role="alert" className="error-text">{message}</p>}
    {grouped && notice && <p role="status" className="discovery-note">{notice}</p>}
    <ArticleList {...library.personal} setOffset={library.setShelfOffset}
      empty={grouped ? (library.group === undefined ? "还没有导入文章。" : "这个分组还没有文章。") : "还没有收藏文章。"}
      retry={library.reload} origin={library.personal.saved}
      actions={!library.personal.saved && groups?.length ? (item) =>
        <DiscoverySelect className="article-group" value={item.group_id ?? ""} disabled={pending || library.personal.pending}
          aria-label={"为 " + item.title + " 选择分组"} onChange={(event) => void move(item, event.target.value)}>
          <option value="">未分组</option>
          {groups.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </DiscoverySelect> : undefined}
    />
  </section>;
}

export function Discovery({ library, onImport, onBookmark, isBookmarking, bookmarkError }: {
  library: DiscoveryLibrary;
  onImport: () => void;
  onBookmark: (article: ArticleSummary) => void;
  isBookmarking: boolean;
  bookmarkError: string;
}) {
  const [refreshing, setRefreshing] = useState(false);
  const [refreshStatus, setRefreshStatus] = useState("");
  const recommended = library.reading.data?.recommended;
  const continuation = library.reading.data?.continuation;
  const feature = continuation ?? recommended;

  async function refresh() {
    if (refreshing) return;
    setRefreshing(true);
    setRefreshStatus("");
    try {
      const result = await refreshOnlineArticles();
      setRefreshStatus((result.added ? "新增 " + result.added + " 篇文章。" : "没有新增文章。")
        + (result.failed ? " 有 " + result.failed + " 个来源暂时无法更新。" : ""));
      library.reload();
    } catch {
      setRefreshStatus("外刊暂时无法更新，请重试。");
    } finally {
      setRefreshing(false);
    }
  }

  function onTabKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const last = themes.length - 1;
    const next = { ArrowLeft: (index + last) % themes.length, ArrowRight: (index + 1) % themes.length,
      Home: 0, End: last }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    document.getElementById("topic-" + next)?.focus();
    document.getElementById("topic-" + next)?.click();
  }

  return <main id="main-content" className="library-content page-content" tabIndex={-1}>
    <h1 className="sr-only" tabIndex={-1}>发现</h1>
    <div className="discovery-opening">
      <section className="editorial-hero" data-cover={Boolean(feature?.cover) || undefined} aria-labelledby="recommend-title">
        <div className="hero-copy">
          <h2 className="editorial-kicker" id="recommend-title">{continuation ? "继续阅读" : "今日推荐"}</h2>
          {feature ? <>
            <h3 className="hero-title" lang={titleLanguage(feature.title)}>
              <a href={articleHref(feature.id)}>{feature.title}</a>
            </h3>
            {feature.intro && <p className="hero-intro" lang="en">{feature.intro}</p>}
            <ArticleMeta article={feature} history={Boolean(continuation)} />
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
            : <p role="status" className="discovery-note">{library.reading.data ? "暂无推荐文章。" : "正在载入推荐…"}</p>}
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
      {refreshStatus && <p className="discovery-note" role="status">{refreshStatus}</p>}
      <div className="catalog-filters">
        <div role="tablist" aria-label="文章主题" className="theme-tabs">
          {themes.map(([value, label], index) => <button type="button" id={"topic-" + index} key={value} role="tab"
            aria-selected={library.topic === value} aria-controls="browse-results" tabIndex={library.topic === value ? 0 : -1}
            onClick={() => library.changeTopic(value as DiscoveryLibrary["topic"])}
            onKeyDown={(event) => onTabKey(event, index)}>
            <span data-indicator-label>{label}</span>
          </button>)}
          <ActiveIndicator selection={library.topic} activeSelector='[aria-selected="true"]' />
        </div>
        <div className="catalog-controls">
          <label>难度<DiscoverySelect className="difficulty-filter" value={library.difficulty}
            onChange={(event) => library.changeDifficulty(event.target.value as Difficulty | "")}>
            <option value="">不限</option>
            {Object.entries(DIFFICULTIES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </DiscoverySelect></label>
          <label>阅读时长<DiscoverySelect className="duration-filter" value={library.duration}
            onChange={(event) => library.changeDuration(event.target.value as Duration | "")}>
            <option value="">不限</option>
            {Object.entries(durations).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </DiscoverySelect></label>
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
