import { useState } from "react";
import type { FormEvent } from "react";
import { Button, Modal, SelectControl } from "../../components/Controls";
import { Tabs } from "../../components/Tabs";
import { ApiError as ArticleError, importArticle, TOPICS } from "../../lib/articles";
import { ApiError } from "../../lib/api";
import type { Article, Topic } from "../../lib/articles";
import { importArticleLink, webUrl } from "../../lib/integrations";

const modes = [{ id: "text", label: "粘贴原文" }, { id: "link", label: "文章链接" }];

export function ImportDialog({ onClose, onImport }: { onClose: () => void; onImport: (article: Article) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState("text");
  const [notice, setNotice] = useState("");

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
      setError(reason instanceof ArticleError && reason.status === 422
        ? "请检查标题和正文长度，修改后重新导入。"
        : "文章未保存。请确认本地服务已运行，再试一次。");
    }
  }

  async function submitLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const url = webUrl(String(new FormData(event.currentTarget).get("url") ?? ""));
    setError("");
    setNotice("");
    if (!url) {
      setError("请输入以 http:// 或 https:// 开头的文章链接。");
      return;
    }
    setBusy(true);
    try {
      onImport(await importArticleLink(url));
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 501) setNotice(reason.message);
      else setError(reason instanceof ApiError ? reason.message : "未能导入链接，请重试。");
      setBusy(false);
    }
  }

  return (
    <Modal title="导入文章" onClose={onClose} busy={busy}>
      <Tabs label="导入方式" items={modes} value={mode} onChange={(next) => {
        if (busy) return;
        setMode(next);
        setError("");
        setNotice("");
      }} />
      <form className="import-form" autoComplete="off" onSubmit={submit} hidden={mode !== "text"}>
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
          <SelectControl name="topic" defaultValue="uncategorized">
            {Object.entries(TOPICS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </SelectControl>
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
      <form className="import-form" autoComplete="off" onSubmit={submitLink} hidden={mode !== "link"}>
        <label className="field">
          <span>文章链接</span>
          <input className="input" name="url" type="url" maxLength={2048} required
            placeholder="https://example.org/article" aria-describedby="link-import-help" />
          <small id="link-import-help">链接导入暂待接入。已有全文可用「粘贴原文」直接保存。</small>
        </label>
        {notice && <p className="muted" role="status">{notice}</p>}
        {error && <p className="error-text" role="alert">{error}</p>}
        <div className="form-actions">
          <Button type="submit" variant="primary" busy={busy} disabled={busy}>导入链接</Button>
          <Button onClick={onClose} disabled={busy}>取消</Button>
        </div>
      </form>
    </Modal>
  );
}
