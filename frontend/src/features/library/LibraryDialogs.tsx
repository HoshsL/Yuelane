import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, Search } from "lucide-react";
import { Button, Icon, Modal } from "../../components/Controls";
import { ApiError, articleHref, importArticle, listArticles, TOPICS } from "../../lib/articles";
import type { Article, ArticlePage, Topic } from "../../lib/articles";

export function ImportDialog({ onClose, onImport }: { onClose: () => void; onImport: (article: Article) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    const title = String(fields.get("title") ?? "").trim();
    const text = String(fields.get("text") ?? "").trim();
    if (!title || !text) {
      setError("请填写文章标题和正文。");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const article = await importArticle({
        title,
        text,
        source: String(fields.get("source") ?? ""),
        author: String(fields.get("author") ?? ""),
        topic: fields.get("topic") as Topic,
      });
      onImport(article);
    } catch (reason) {
      setBusy(false);
      setError(reason instanceof ApiError && reason.status === 422
        ? "请检查标题和正文长度，修改后重新导入。"
        : "文章未保存。请确认本地服务已运行，再试一次。");
    }
  }

  return (
    <Modal title="导入文章" onClose={onClose} busy={busy}>
      <form className="import-form" autoComplete="off" onSubmit={submit}>
        <label className="field">
          <span>文章标题</span>
          <input className="input" name="title" maxLength={180} required data-initial-focus />
        </label>
        <div className="form-columns">
          <label className="field">
            <span>来源（选填）</span>
            <input className="input" name="source" maxLength={120} />
          </label>
          <label className="field">
            <span>作者（选填）</span>
            <input className="input" name="author" maxLength={120} />
          </label>
        </div>
        <label className="field">
          <span>主题</span>
          <select className="input" name="topic" defaultValue="uncategorized">
            {Object.entries(TOPICS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </select>
        </label>
        <label className="field">
          <span>英文正文</span>
          <textarea className="input" name="text" rows={7} maxLength={120_000} aria-describedby="import-help" required />
          <small id="import-help">粘贴纯文本，段落之间留一个空行。</small>
        </label>
        {error && <p className="error-text" role="alert">{error}</p>}
        <div className="form-actions">
          <Button type="submit" variant="primary" className="import-submit" busy={busy}>导入文章</Button>
          <Button onClick={onClose} disabled={busy}>取消</Button>
        </div>
      </form>
    </Modal>
  );
}

export function SearchDialog({ onClose }: { onClose: () => void }) {
  const [input, setInput] = useState("");
  const [result, setResult] = useState<{ query: string; page?: ArticlePage }>({ query: "" });
  const query = input.trim();

  useEffect(() => {
    if (!query) return;
    const controller = new AbortController();
    const id = window.setTimeout(() => {
      listArticles({ query, signal: controller.signal })
        .then((page) => setResult({ query, page }))
        .catch(() => { if (!controller.signal.aborted) setResult({ query }); });
    }, 160);
    return () => {
      window.clearTimeout(id);
      controller.abort();
    };
  }, [query]);

  const ready = result.query === query;
  const items = ready ? result.page?.items : undefined;

  return (
    <Modal title="搜索文章" onClose={onClose}>
      <label className="field">
        <span>标题、来源或作者</span>
        <div className="search-field">
          <Icon icon={Search} />
          <input className="input" type="search" name="query" autoComplete="off" value={input} maxLength={120}
            onChange={(event) => setInput(event.target.value)} data-initial-focus />
        </div>
      </label>
      {query && (
        <div className="search-results">
          <p className={items?.length ? "sr-only" : "muted"} role="status">
            {!ready ? "正在搜索…" : items
              ? items.length ? "找到 " + items.length + " 篇文章" : "没有找到匹配的文章。"
              : "无法搜索文章。请检查本地服务后再试。"}
          </p>
          {items && items.length > 0 && (
            <>
              <ul className="content-change" key={result.query}>
                {items.map((item) => (
                  <li key={item.id}>
                    <a className="search-result" href={articleHref(item.id)}>
                      <span>{item.title}{item.source && <small>{item.source}</small>}</span>
                      <Icon icon={ArrowRight} />
                    </a>
                  </li>
                ))}
              </ul>
              {result.page?.has_more && <small>仅显示前 {items.length} 篇，可再缩小搜索范围。</small>}
            </>
          )}
        </div>
      )}
    </Modal>
  );
}
