import { useState } from "react";
import { Button, SelectControl } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { apiPost, ApiError } from "../../lib/api";
import type { MirrorAnalysis } from "../../types/readingAnalysis";

const DEMO: Record<string, [string, string, string]> = {
  A2: ["After a long review", "looked at", "before making a plan"],
  B1: ["After a detailed review", "studied", "before proposing a plan"],
  B2: ["After an extensive review", "examined", "before recommending a plan"],
};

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
    <div className="simplify-demo">
      <p className="simplify-demo-label">简化示例 · {level}</p>
      <div className="simplify-demo-stage" key={level} role="img" aria-label={`示例原文：Following an extensive review, the committee carefully examined the evidence prior to recommending a comprehensive plan. 简化后：${DEMO[level][0]}, the committee ${DEMO[level][1]} the evidence ${DEMO[level][2]}.`}>
        <p className="demo-original" aria-hidden="true"><span>Following an extensive review</span>, the committee <span>carefully examined</span> the evidence <span>prior to recommending a comprehensive plan</span>.</p>
        <p className="demo-result" aria-hidden="true">{DEMO[level][0]}, the committee <em>{DEMO[level][1]}</em> the evidence {DEMO[level][2]}.</p>
        <div className="demo-progress" aria-hidden="true"><span /></div>
      </div>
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

export function SimplifiedParagraph({ analysis, index }: { analysis: MirrorAnalysis; index: number }) {
  const mappings = analysis.mappings.filter((item) => item.paragraph_index === index);
  return <div className="simplified-paragraph" lang="en"><span className="simplified-mobile-label">简化英文 · AI 生成 · {analysis.target_level}</span>
    {mappings.map((item, i) => <span key={item.sentence_id}>
      {i > 0 && " "}<Changes original={item.source} simplified={item.simplified} />
    </span>)}
  </div>;
}
