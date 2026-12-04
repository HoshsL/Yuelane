import { useToast } from "../../components/Toast";
import { useState } from "react";
import type { FormEvent } from "react";
import { Button, Modal, SelectControl, Input, TextArea } from "../../components/Controls";
import { Tabs } from "../../components/Tabs";
import { ApiError as ArticleError, importArticle, TOPICS } from "../../lib/articles";
import { ApiError } from "../../lib/api";
import type { Article, Topic } from "../../lib/articles";
import { importArticleLink, webUrl } from "../../lib/integrations";

const modes = [{ id: "text", label: "粘贴原文" }, { id: "link", label: "文章链接" }];

export function ImportDialog({ onClose, onImport }: { onClose: () => void; onImport: (article: Article) => void }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState("text");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    const title = String(fields.get("title") ?? "").trim();
    const text = String(fields.get("text") ?? "").trim();
    if (!title || !text) {
      notify("请填写文章标题和正文。", "error");
      return;
    }
    setBusy(true);

    try {
      const article = await importArticle({
        title,
        text,
        source: String(fields.get("source") ?? ""),
        author: String(fields.get("author") ?? ""),
        topic: fields.get("topic") as Topic,
      });
      onImport(article);
      notify("文章已导入。", "success");
    } catch (reason) {
      setBusy(false);
      notify(reason instanceof ArticleError && reason.status === 422
        ? "请检查标题和正文长度，修改后重新导入。"
        : "文章未保存。请确认本地服务已运行，再试一次。", "error");
    }
  }

  async function submitLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    const url = webUrl(String(fields.get("url") ?? ""));


    if (!url) {
      notify("请输入以 http:// 或 https:// 开头的文章链接。", "error");
      return;
    }
    setBusy(true);
    try {
      onImport(await importArticleLink(url, fields.get("topic") as Topic));
      notify("文章已导入。", "success");
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 501) notify(reason.message);
      else notify(reason instanceof ApiError ? reason.message : "未能导入链接，请重试。", "error");
      setBusy(false);
    }
  }

  return (
    <Modal title="导入文章" onClose={onClose} busy={busy}>
      <Tabs label="导入方式" items={modes} value={mode} onChange={(next) => {
        if (busy) return;
        setMode(next);


      }} />
      <form className="import-form" autoComplete="off" onSubmit={submit} hidden={mode !== "text"}>
        <label className="field">
          <span>文章标题</span>
          <Input name="title" maxLength={180} required data-initial-focus />
        </label>
        <div className="form-columns">
          <label className="field">
            <span>来源（选填）</span>
            <Input name="source" maxLength={120} />
          </label>
          <label className="field">
            <span>作者（选填）</span>
            <Input name="author" maxLength={120} />
          </label>
        </div>
        <label className="field">
          <span>主题</span>
          <SelectControl name="topic" defaultValue="uncategorized">
            {Object.entries(TOPICS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </SelectControl>
        </label>
        <label className="field">
          <span>英文正文</span>
          <TextArea name="text" rows={7} maxLength={120_000} aria-describedby="import-help" required />
          <small id="import-help">粘贴纯文本，段落之间留一个空行。</small>
        </label>

        <div className="form-actions">
          <Button type="submit" variant="primary" className="import-submit" busy={busy}>导入文章</Button>
          <Button onClick={onClose} disabled={busy}>取消</Button>
        </div>
      </form>
      <form className="import-form" autoComplete="off" onSubmit={submitLink} hidden={mode !== "link"}>
        <label className="field">
          <span>文章链接</span>
          <Input name="url" type="url" maxLength={2048} required
            placeholder="https://example.org/article" aria-describedby="link-import-help" />
          <small id="link-import-help">从公开网页提取标题、作者和正文；仅支持返回完整 HTML 的文章页面。</small>
        </label>
        <label className="field">
          <span>主题</span>
          <SelectControl name="topic" defaultValue="uncategorized">
            {Object.entries(TOPICS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </SelectControl>
        </label>


        <div className="form-actions">
          <Button type="submit" variant="primary" busy={busy} disabled={busy}>导入链接</Button>
          <Button onClick={onClose} disabled={busy}>取消</Button>
        </div>
      </form>
    </Modal>
  );
}
