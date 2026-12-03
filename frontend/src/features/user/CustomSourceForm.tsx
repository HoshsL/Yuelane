import { useState } from "react";
import type { FormEvent } from "react";
import { Button, Input } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { ApiError } from "../../lib/api";
import { previewArticleSource, webUrl } from "../../lib/integrations";
import type { FeedSetting } from "../../lib/users";

export function CustomSourceForm({ onPreview }: { onPreview: (source: FeedSetting) => void }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [url, setUrl] = useState("");
  const [invalid, setInvalid] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const address = webUrl(url);
    setInvalid(!address);
    if (!address) {
      notify("请输入以 http:// 或 https:// 开头的订阅链接。", "error");
      return;
    }
    setBusy(true);
    try {
      const source = await previewArticleSource(address);
      onPreview(source);
      setUrl("");
      notify("来源已加入待选列表，保存订阅源后生效。", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "来源暂时无法预览，请重试。",
        reason instanceof ApiError && reason.status === 501 ? "info" : "error");
    } finally {
      setBusy(false);
    }
  }

  return <form className="source-preview-form" onSubmit={(event) => void submit(event)}>
    <label className="field">自定义订阅链接
      <Input type="url" value={url} maxLength={2048} required
        placeholder="https://example.org/feed.xml" aria-invalid={invalid || undefined}
        onChange={(event) => { setUrl(event.target.value); setInvalid(false); }} />
    </label>
    <Button type="submit" busy={busy} disabled={busy}>预览来源</Button>
  </form>;
}
