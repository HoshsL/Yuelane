import { useEffect, useState } from "react";
import { Bookmark, Search } from "lucide-react";
import { Button, Icon, Input } from "../../components/Controls";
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
  return <div className="saved-sentences">
    <form className="saved-sentences-search" role="search" onSubmit={(event) => { event.preventDefault(); setOffset(0); setQuery(search.trim()); }}>
      <Input value={search} onChange={(event) => setSearch(event.target.value)} aria-label="搜索收藏句或文章" placeholder="搜索句子、翻译或文章" />
      <Button type="submit"><Icon icon={Search} size={16} />搜索</Button>
    </form>
    {failed ? <div className="saved-sentences-empty" role="alert"><p>收藏句暂时无法载入。</p><Button onClick={() => setRevision((n) => n + 1)}>重试</Button></div>
      : !page ? <p className="saved-sentences-loading" role="status">正在载入收藏句…</p>
      : page.items.length === 0 ? <div className="saved-sentences-empty" role="status">
        <span className="saved-sentences-mark" aria-hidden="true"><Icon icon={Bookmark} size={22} /></span>
        <h3>{query ? "没有找到相关句子" : "还没有收藏句"}</h3>
        <p>{query ? "试试其他关键词，或清空搜索后查看全部收藏。" : "阅读时开启划词模式，选中喜欢的句子即可收藏。"}</p>
        {query && <Button variant="ghost" onClick={() => { setSearch(""); setQuery(""); setOffset(0); }}>查看全部</Button>}
      </div>
      : <ul className="saved-sentences-list">{page.items.map((item) => <li key={item.id}>
        <blockquote lang="en">{item.text}</blockquote>
        {item.translation && <p className="saved-sentence-translation">{item.translation}</p>}
        <div className="saved-sentence-footer"><p><a href={articleHref(item.article_ref)}>{item.article_title}</a><time dateTime={item.created_at}>{item.created_at.slice(0, 10)}</time></p>
          <Button variant="ghost" onClick={() => void remove(item.id)}>移除</Button></div>
      </li>)}</ul>}
    {page && (offset > 0 || page.has_more) && <div className="saved-sentences-pagination"><Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 20))}>上一页</Button>
      <Button disabled={!page.has_more} onClick={() => setOffset(offset + 20)}>下一页</Button></div>}
  </div>;
}
