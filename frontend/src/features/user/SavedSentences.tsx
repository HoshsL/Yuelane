import { useEffect, useState } from "react";
import { Button, Input } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { apiGet } from "../../lib/api";
import { articleHref } from "../../lib/articles";
import { removeFavorite } from "../../lib/learning";
import type { FavoriteSentence } from "../../lib/learning";

type Item = FavoriteSentence & { article_title: string };
type Page = { items: Item[]; has_more: boolean };

export function SavedSentences() {
  const notify = useToast();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Page | null>(null);
  const [failed, setFailed] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    setPage(null); setFailed(false);
    const params = new URLSearchParams({ q: query, offset: String(offset) });
    apiGet<Page>(`/annotations/sentences?${params}`).then((result) => { if (active) setPage(result); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [query, offset, revision]);
  async function remove(id: number) {
    try { await removeFavorite(id); setRevision((n) => n + 1); notify("已移出收藏句。", "success"); }
    catch { notify("移除失败，请重试。", "error"); }
  }
  return <div>
    <form className="catalog-controls" onSubmit={(event) => { event.preventDefault(); setOffset(0); setQuery(search.trim()); }}>
      <Input value={search} onChange={(event) => setSearch(event.target.value)} aria-label="搜索收藏句或文章" placeholder="搜索句子、翻译或文章" />
      <Button type="submit">搜索</Button>
    </form>
    {failed ? <p role="alert">收藏句暂时无法载入。</p> : !page ? <p role="status">正在载入收藏句…</p>
      : page.items.length === 0 ? <p role="status">没有找到收藏句。阅读时开启划词模式，即可收藏句子。</p>
      : <ul className="favorite-list">{page.items.map((item) => <li key={item.id}>
        <blockquote lang="en">{item.text}</blockquote>
        {item.translation && <p>{item.translation}</p>}
        <p><a href={articleHref(item.article_ref)}>{item.article_title}</a> · {item.created_at.slice(0, 10)}</p>
        <Button variant="ghost" onClick={() => void remove(item.id)}>移除</Button>
      </li>)}</ul>}
    {page && <div className="catalog-controls"><Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 20))}>上一页</Button>
      <Button disabled={!page.has_more} onClick={() => setOffset(offset + 20)}>下一页</Button></div>}
  </div>;
}
