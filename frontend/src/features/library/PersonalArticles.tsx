import { useToast } from "../../components/Toast";
import { Tabs } from "../../components/Tabs";
import { useState } from "react";
import type { FormEvent } from "react";
import { Plus } from "lucide-react";
import { Button, Icon, SelectControl, Input } from "../../components/Controls";
import { ApiError, createGroup, moveToGroup } from "../../lib/articles";
import type { ArticleSummary } from "../../lib/articles";
import { ArticleList } from "./ArticleList";
import type { DiscoveryLibrary } from "./useDiscovery";

export function PersonalArticles({ library, onImport }: { library: DiscoveryLibrary; onImport: () => void }) {
  const notify = useToast();
  const [creating, setCreating] = useState(false);
  const [pending, setPending] = useState(false);
  const grouped = library.shelf === "imported";
  const groups = library.groups.data;

  async function addGroup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name") ?? "").trim();
    if (!name || pending) return;
    setPending(true);


    try {
      const created = await createGroup(name);
      library.reload();
      setCreating(false);
      notify("已创建「" + created.name + "」。", "success");
    } catch (error) {
      notify(error instanceof ApiError && error.status === 409 ? "这个分组名称已经存在。" : "分组未保存，请重试。", "error");
    } finally {
      setPending(false);
    }
  }

  async function move(article: ArticleSummary, value: string) {
    setPending(true);


    try {
      await moveToGroup(article.id, value ? Number(value) : null);
      library.reload();
      notify("文章分组已更新。", "success");
    } catch {
      notify("文章分组未更新，请重试。", "error");
    } finally {
      setPending(false);
    }
  }

  return <section className="catalog" aria-labelledby="personal-title">
    <div className="section-heading">
      <div>
        <span className="section-eyebrow">MY ARCHIVE</span>
        <h2 className="section-title" id="personal-title">我的文章</h2>
        <p className="discovery-note">粘贴英文正文，即可保存为自己的读本。</p>
      </div>
      <Button aria-haspopup="dialog" onClick={onImport}><Icon icon={Plus} />导入文章</Button>
    </div>
    <div className="catalog-filters">
      <Tabs label="我的文章来源" value={library.shelf}
        items={[{ id: "imported", label: "已导入" }, { id: "saved", label: "已收藏" }]}
        onChange={(id) => library.changeShelf(id as "imported" | "saved")} />
      {groups && <div className="catalog-controls shelf-controls" data-hidden={!grouped || undefined} inert={!grouped}>
        <label>分组
          <SelectControl variant="toolbar" className="group-filter" value={library.group ?? ""} onChange={(event) => library.changeGroup(
            event.target.value === "" ? undefined : Number(event.target.value)
          )}>
            <option value="">全部分组</option>
            <option value={0}>未分组</option>
            {groups.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </SelectControl>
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
      <label className="field">分组名称<Input name="name" maxLength={48} required /></label>
      <Button type="submit" variant="primary" busy={pending} disabled={pending}>创建</Button>
      <Button disabled={pending} onClick={() => { setCreating(false); }}>取消</Button>
    </form>}


    <ArticleList {...library.personal} setOffset={library.setShelfOffset}
      empty={grouped ? (library.group === undefined ? "还没有导入文章。" : "这个分组还没有文章。") : "还没有收藏文章。"}
      retry={library.reload} origin={library.personal.saved}
      actions={!library.personal.saved && groups?.length ? (item) =>
        <SelectControl variant="toolbar" className="article-group" value={item.group_id ?? ""} disabled={pending || library.personal.pending}
          aria-label={"为 " + item.title + " 选择分组"} onChange={(event) => void move(item, event.target.value)}>
          <option value="">未分组</option>
          {groups.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </SelectControl> : undefined}
    />
  </section>;
}

