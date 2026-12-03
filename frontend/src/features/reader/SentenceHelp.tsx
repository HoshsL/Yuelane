import { useId, useState } from "react";
import { Button } from "../../components/Controls";
import { ApiError } from "../../lib/api";
import { explainContext } from "../../lib/integrations";
import { analyzeSyntax } from "../../lib/labs";
import type { SyntaxAnalysis } from "../../types/labs";

type Help =
  | { kind: "syntax"; result: SyntaxAnalysis }
  | { kind: "context"; result: Awaited<ReturnType<typeof explainContext>> };

export function SentenceHelp({ sentence, surface, senseKey, onExplain }: {
  sentence: string;
  surface: string;
  senseKey?: string | null;
  onExplain: () => void;
}) {
  const id = useId();
  const [expanded, setExpanded] = useState<Help["kind"] | null>(null);
  const [help, setHelp] = useState<Help | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null);

  async function open(kind: Help["kind"]) {
    if (busy) return;
    if (kind === expanded) {
      setExpanded(null);
      return;
    }
    setExpanded(kind);
    setMessage(null);
    if (help?.kind === kind) return;
    setBusy(true);
    try {
      if (kind === "syntax") {
        const result = await analyzeSyntax(sentence, { localOnly: true });
        setHelp({ kind, result });
      } else {
        setHelp({ kind, result: await explainContext(sentence, surface, senseKey) });
      }
      onExplain();
    } catch (reason) {
      setMessage({
        text: reason instanceof ApiError ? reason.message : "暂时无法获取解释，请再试一次。",
        error: !(reason instanceof ApiError && reason.status === 501),
      });
    } finally {
      setBusy(false);
    }
  }

  return <div className="word-help">
    <div className="word-popover-actions">
      <Button variant="ghost" disabled={busy || sentence.length < 8 || sentence.length > 3000}
        aria-controls={id} aria-expanded={expanded === "syntax"} onClick={() => void open("syntax")}>句子结构</Button>
      <Button variant="ghost" disabled={busy || sentence.length > 3000}
        aria-controls={id} aria-expanded={expanded === "context"} onClick={() => void open("context")}>AI 语境解释</Button>
    </div>
    <div id={id} hidden={expanded === null}>
      {busy && <p className="word-popover-muted" role="status">正在载入…</p>}
      {message && <p className={message.error ? "error-text" : "word-popover-muted"}
        role={message.error ? "alert" : "status"}>{message.text}</p>}
      {expanded === "syntax" && help?.kind === "syntax" && <>
        <p className="word-popover-muted">本地句法 · 主干</p>
        <blockquote className="word-popover-context" lang="en">{help.result.main_clause}</blockquote>
        {help.result.grammar_notes.slice(0, 2).map((note, index) =>
          <p className="word-popover-muted" key={index}>{note.explanation}</p>,
        )}
      </>}
      {expanded === "context" && help?.kind === "context" && <>
        <p>{help.result.gloss}</p>
        <p className="word-popover-muted">{help.result.explanation}</p>
        {help.result.example && <blockquote className="word-popover-context" lang="en">{help.result.example}</blockquote>}
      </>}
    </div>
  </div>;
}
