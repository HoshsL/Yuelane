import { DIFFICULTIES, TOPICS } from "../../lib/articles";
import type { ArticleSummary } from "../../lib/articles";

function percent(article: ArticleSummary) {
  return Math.min(99, Math.floor(article.reading.fraction * 100));
}

export function ArticleMeta({ article, history = false, origin = false }: {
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

