import { useState } from "react";
import type { FormEvent } from "react";
import { Button, Modal } from "../../components/Controls";
import { ApiError, importArticle, TOPICS } from "../../lib/articles";
import type { Article, Topic } from "../../lib/articles";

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
