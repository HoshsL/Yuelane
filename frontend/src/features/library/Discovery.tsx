import { useEffect, useState } from "react";
import type { KeyboardEvent } from "react";
import { ArrowRight, BookOpen, Bookmark, ImageOff, Plus } from "lucide-react";
import { ActiveIndicator } from "../../components/ActiveIndicator";
import { ActionLink, Button, Icon } from "../../components/Controls";
import { articleHref, listArticles, loadEdition, TOPICS } from "../../lib/articles";
import type { ArticlePage, ArticleSummary, Edition, Topic } from "../../lib/articles";
import { titleLanguage } from "../../lib/articleTitle";

const themes: { value: Topic | ""; label: string }[] = [
  { value: "", label: "全部" },
  { value: "science", label: "科学" },
  { value: "economy", label: "经济" },
  { value: "culture", label: "文化" },
  { value: "society", label: "社会" },
  { value: "technology", label: "技术" },
];

export function useLibrary(revision: number) {
  const [edition, setEdition] = useState<Edition>();
  const [editionFailed, setEditionFailed] = useState(false);
  const [topic, setTopic] = useState<Topic | "">("");
  const [bookmarked, setBookmarked] = useState(false);
  const [offset, setOffset] = useState(0);
  const [retry, setRetry] = useState(0);
  const [catalog, setCatalog] = useState<{ key: string; data?: ArticlePage }>({ key: "" });
  const key = [topic, bookmarked, offset, retry].join(":");

  useEffect(() => {
    const controller = new AbortController();
    loadEdition(controller.signal)
      .then((data) => { setEdition(data); setEditionFailed(false); })
      .catch(() => { if (!controller.signal.aborted) setEditionFailed(true); });
    return () => controller.abort();
  }, [revision, retry]);

  useEffect(() => {
    const controller = new AbortController();
    listArticles({ topic, bookmarked, offset, signal: controller.signal })
      .then((data) => setCatalog({ key, data }))
      .catch(() => { if (!controller.signal.aborted) setCatalog({ key }); });
    return () => controller.abort();
  }, [topic, bookmarked, offset, revision, key]);

  const changeTopic = (value: Topic | "") => { setTopic(value); setOffset(0); };
  const toggleBookmarks = () => { setBookmarked((previous) => !previous); setOffset(0); };
  return {
    edition, editionFailed, topic, bookmarked, offset, changeTopic, toggleBookmarks, setOffset,
    current: catalog.key === key ? catalog : undefined,
    retry: () => { setEditionFailed(false); setRetry((count) => count + 1); },
  };
}

function Cover({ article, eager = false }: { article: ArticleSummary; eager?: boolean }) {
  const cover = article.cover;
  if (!cover) return <span className="article-cover cover-empty" aria-hidden="true"><Icon icon={ImageOff} size={24} /></span>;
  return (
    <img
      className="article-cover"
      src={cover.src}
      srcSet={cover.srcSet}
      sizes={eager ? "(max-width: 767px) calc(100vw - 40px), (max-width: 1023px) calc(100vw - 64px), 548px" : "(max-width: 767px) 96px, 620px"}
      width={1104}
      height={736}
      alt={cover.alt}
      loading={eager ? "eager" : "lazy"}
      fetchPriority={eager ? "high" : undefined}
    />
  );
}

function ArticleMeta({ article }: { article: ArticleSummary }) {
  return (
    <p className="article-meta">
      {article.source && <><span>{article.source}</span><span aria-hidden="true">·</span></>}
      <span className="reading-time">{article.reading_minutes} 分钟</span>
      <span aria-hidden="true">·</span><span>{TOPICS[article.topic]}</span>
    </p>
  );
}

export function Discovery({ library, onImport, onBookmark, isBookmarking, bookmarkError }: {
  library: ReturnType<typeof useLibrary>;
  onImport: () => void;
  onBookmark: (article: ArticleSummary) => void;
  isBookmarking: boolean;
  bookmarkError: string;
}) {
  const feature = library.edition?.featured;
  const picks = library.edition?.picks ?? [];
  const page = library.current?.data;
  const activeTopic = themes.findIndex(({ value }) => library.topic === value);
  const emptyLibrary = library.edition && !feature && !picks.length && !library.topic
    && !library.bookmarked && page?.items.length === 0;

  function onTabKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const last = themes.length - 1;
    const next = {
      ArrowLeft: (index + last) % themes.length,
      ArrowRight: (index + 1) % themes.length,
      Home: 0,
      End: last,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    library.changeTopic(themes[next].value);
    document.getElementById("topic-" + next)?.focus();
  }

  return (
    <main id="main-content" className="library-content page-content" tabIndex={-1}>
      {feature ? (
        <section className="editorial-hero" aria-label="本期精读">
          <div className="hero-copy">
            <p className="editorial-kicker">本期精读</p>
            <h1 className="hero-title" lang={titleLanguage(feature.title)} tabIndex={-1}>
              <a href={articleHref(feature.id)}>{feature.title}</a>
            </h1>
            {feature.intro && <p className="hero-intro" lang="en">{feature.intro}</p>}
            <ArticleMeta article={feature} />
            <div className="hero-actions">
              <ActionLink href={articleHref(feature.id)}>开始阅读</ActionLink>
              <Button
                aria-pressed={feature.reading.bookmarked}
                aria-disabled={isBookmarking || undefined}
                onClick={() => onBookmark(feature)}
              >
                <Icon icon={Bookmark} />
                {feature.reading.bookmarked ? "已收藏" : "收藏"}
              </Button>
            </div>
            {bookmarkError && <p className="error-text" role="alert">{bookmarkError}</p>}
          </div>
          <Cover article={feature} eager />
        </section>
      ) : (
        <div className="page-heading">
          <h1 className="page-title" tabIndex={-1}>发现</h1>
          {library.editionFailed
            ? <><p className="error-text" role="alert">无法载入精选。请确认本地服务已运行。</p><Button onClick={library.retry}>重试</Button></>
            : !library.edition && <p role="status" className="muted">正在载入精选…</p>}
        </div>
      )}

      {picks.length > 0 && (
        <section className="editorial-picks" aria-labelledby="picks-title">
          <h2 className="section-title" id="picks-title">编辑精选</h2>
          <div className="picks-layout">
            <div className="pick-main">
              <a href={articleHref(picks[0].id)} className="featured-pick">
                <Cover article={picks[0]} />
                <div className="pick-main-copy">
                  <h3 lang={titleLanguage(picks[0].title)}>{picks[0].title}</h3>
                  {picks[0].intro && <p className="pick-intro" lang="en">{picks[0].intro}</p>}
                  <ArticleMeta article={picks[0]} />
                </div>
              </a>
            </div>
            <ul className="pick-list">
              {picks.slice(1).map((pick) => (
                <li key={pick.id}>
                  <a href={articleHref(pick.id)} className="pick-link">
                    <div>
                      <h3 lang={titleLanguage(pick.title)}>{pick.title}</h3>
                      <ArticleMeta article={pick} />
                    </div>
                    <Icon icon={ArrowRight} />
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}

      {emptyLibrary ? (
        <div className="section-empty">
          <Icon icon={BookOpen} size={24} />
          <p>导入一篇英文文章，开始阅读。</p>
          <Button variant="primary" aria-haspopup="dialog" onClick={onImport}>导入文章</Button>
        </div>
      ) : <section className="catalog" aria-labelledby="catalog-title">
        <div className="section-heading">
          <h2 className="section-title" id="catalog-title">文章库</h2>
          <Button aria-haspopup="dialog" onClick={onImport}><Icon icon={Plus} />导入文章</Button>
        </div>
        <div className="catalog-filters">
          <div role="tablist" aria-label="文章主题" className="theme-tabs">
            {themes.map(({ value, label }, index) => (
              <button
                type="button"
                id={"topic-" + index}
                key={value}
                role="tab"
                aria-selected={library.topic === value}
                aria-controls="topic-results"
                tabIndex={library.topic === value ? 0 : -1}
                onClick={() => library.changeTopic(value)}
                onKeyDown={(event) => onTabKey(event, index)}
              ><span data-indicator-label>{label}</span></button>
            ))}
            <ActiveIndicator selection={library.topic} activeSelector='[aria-selected="true"]' />
          </div>
          <Button variant="ghost" aria-pressed={library.bookmarked} onClick={library.toggleBookmarks}>
            <Icon icon={Bookmark} />仅看收藏
          </Button>
        </div>
        <div role="tabpanel" id="topic-results" aria-labelledby={"topic-" + activeTopic} aria-busy={!library.current || undefined}>
          <div key={library.current?.key ?? "loading"} className={library.current ? "content-change" : undefined}>
            {!library.current ? <p role="status" className="list-message">正在载入文章…</p>
              : !page ? <div className="list-message"><p role="alert">无法载入文章列表。</p><Button onClick={library.retry}>重试</Button></div>
              : page.items.length === 0
                ? <p className="list-message" role="status">{library.bookmarked ? "这里还没有收藏的文章。" : "这个主题下暂时没有文章。"}</p>
                : (
                  <ul className="catalog-list">
                    {page.items.map((article) => (
                      <li key={article.id}>
                        <a href={articleHref(article.id)} className="catalog-link">
                          <div>
                            <h3 lang={titleLanguage(article.title)}>{article.title}</h3>
                            <ArticleMeta article={article} />
                          </div>
                          <Icon icon={ArrowRight} />
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
            {page && (page.has_more || library.offset > 0) && (
              <div className="pagination">
                <Button disabled={library.offset === 0} onClick={() => library.setOffset(library.offset - 8)}>上一页</Button>
                <Button disabled={!page.has_more} onClick={() => library.setOffset(library.offset + 8)}>下一页</Button>
              </div>
            )}
          </div>
        </div>
      </section>}
    </main>
  );
}
