import type { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import { Button, Icon } from "../../components/Controls";
import { ResultsMotion } from "../../components/ResultsMotion";
import { articleHref } from "../../lib/articles";
import type { ArticlePage, ArticleSummary } from "../../lib/articles";
import { titleLanguage } from "../../lib/articleTitle";
import { ArticleMeta } from "./ArticleMeta";

const pageSize = 8;

export function ArticleList({ page, failed, pending, displayedOffset, resultKey, setOffset, retry, empty, actions, origin }: {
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
        <Button variant="ghost" disabled={displayedOffset === 0} onClick={() => { if (!pending) setOffset(displayedOffset - pageSize); }}>上一页</Button>
        <Button variant="ghost" disabled={!page.has_more} onClick={() => { if (!pending) setOffset(displayedOffset + pageSize); }}>下一页</Button>
      </div>}
    </ResultsMotion>
  );
}

