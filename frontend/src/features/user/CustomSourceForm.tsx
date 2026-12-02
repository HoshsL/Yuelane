import { useState } from "react";
import type { FormEvent } from "react";
import { Button } from "../../components/Controls";
import { ApiError } from "../../lib/api";
import { previewArticleSource, webUrl } from "../../lib/integrations";
import type { FeedSetting } from "../../lib/users";

export function CustomSourceForm({ onPreview }: { onPreview: (source: FeedSetting) => void }) {
  const [busy, setBusy] = useState(false);
  const [url, setUrl] = useState("");
  const [message, setMessage] = useState("");
  const [informational, setInformational] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const address = webUrl(url);
    setInformational(false);
    if (!address) {
      setMessage("请输入以 http:// 或 https:// 开头的订阅链接。");
      return;
    }
    setMessage("");
    setBusy(true);
    try {
      const source = await previewArticleSource(address);
      onPreview(source);
      setUrl("");
      setInformational(true);
      setMessage("来源已加入待选列表，保存订阅源后生效。");
    } catch (reason) {
      setInformational(reason instanceof ApiError && reason.status === 501);
      setMessage(reason instanceof ApiError ? reason.message : "来源暂时无法预览，请重试。");
    } finally {
      setBusy(false);
    }
  }

  return <form className="source-preview-form" onSubmit={(event) => void submit(event)}>
    <label className="field">自定义订阅链接
      <input className="input" type="url" value={url} maxLength={2048} required
        placeholder="https://example.org/feed.xml" onChange={(event) => setUrl(event.target.value)} />
    </label>
    <Button type="submit" busy={busy} disabled={busy}>预览来源</Button>
    {message && <p className={informational ? "muted" : "error-text"} role={informational ? "status" : "alert"}>{message}</p>}
  </form>;
}
