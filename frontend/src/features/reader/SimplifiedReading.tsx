import { useState } from "react";
import { Button, SelectControl } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { apiPost, ApiError } from "../../lib/api";
import type { Article } from "../../lib/articles";
import type { MirrorAnalysis } from "../../types/labs";

export function SimplifyDialog({ title, text, onResult }: {
  title: string; text: string; onResult: (result: MirrorAnalysis) => void;
}) {
  const notify = useToast();
  const [level, setLevel] = useState("B1");
  const [busy, setBusy] = useState(false);
  async function generate() {
    setBusy(true);
    try {
      onResult(await apiPost<MirrorAnalysis>("/labs/mirror/read", { title, text, target_level: level }));
    } catch (error) {
      notify(error instanceof ApiError ? error.message : "简化失败，请稍后重试。", "error");
    } finally { setBusy(false); }
  }
  return <div className="simplify-dialog">
    <p className="muted">选择适合你的阅读程度，生成后逐段对照原文。</p>
    <div className="simplify-demo" aria-label="简化示例：The committee commenced its investigation. 简化为 The group started its investigation.">
      <p><small>原文</small><span>The committee commenced its investigation.</span></p>
      <p><small>简化</small><span>The group started its investigation.</span></p>
    </div>
    <label className="field">简化程度<SelectControl value={level} onChange={(event) => setLevel(event.target.value)}>
      <option value="A2">A2 · 基础</option><option value="B1">B1 · 中等</option><option value="B2">B2 · 接近原文</option>
    </SelectControl></label>
    <Button variant="primary" busy={busy} disabled={busy} onClick={() => void generate()}>{busy ? "正在简化…" : "开始简化"}</Button>
  </div>;
}

function Changes({ original, simplified }: { original: string; simplified: string }) {
  const words = new Set(original.toLowerCase().match(/[a-z]+(?:['’-][a-z]+)*/g) ?? []);
  return <>{simplified.split(/([A-Za-z]+(?:['’-][A-Za-z]+)*)/g).map((part, index) =>
    /^[A-Za-z]/.test(part) && !words.has(part.toLowerCase()) ? <mark key={index}>{part}</mark> : part)}</>;
}

export function SimplifiedComparison({ analysis, paragraphs, onClose }: {
  analysis: MirrorAnalysis; paragraphs: Article["paragraphs"]; onClose: () => void;
}) {
  return <section className="simplified-comparison" aria-label="原文与简化文章对照">
    <div className="simplified-heading"><div><h2>原文与简化对照</h2><p>AI 生成 · {analysis.target_level} · 着色词语表示与原文不同</p></div>
      <Button onClick={onClose}>返回原文</Button></div>
    <div className="simplified-columns" aria-hidden="true"><span>原文</span><span>简化英文</span></div>
    {paragraphs.map((paragraph, index) => {
      const mappings = analysis.mappings.filter((item) => item.paragraph_index === index);
      return <div className="simplified-pair" key={paragraph.position}>
        <p lang="en"><span className="simplified-mobile-label">原文</span>{paragraph.text}</p>
        <p lang="en"><span className="simplified-mobile-label">简化英文</span>{mappings.map((item, i) => <span key={item.sentence_id}>
          {i > 0 && " "}<Changes original={item.source} simplified={item.simplified} />
        </span>)}</p>
      </div>;
    })}
  </section>;
}
