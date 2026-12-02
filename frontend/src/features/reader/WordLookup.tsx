import { useCallback, useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { X } from "lucide-react";
import { Button, IconButton } from "../../components/Controls";
import { ApiError } from "../../lib/api";
import { keepWord, resolveWord, setMasteryLevel } from "../../lib/learning";
import type { ArticleMark, ResolveResult } from "../../lib/learning";
import type { Article } from "../../lib/articles";
import { SentenceHelp } from "./SentenceHelp";

const WORD = /[A-Za-z][A-Za-z'\u2019-]*/g;
const SENTENCE = /[^.!?]*[.!?]+["'\u201d)]*\s*|[^.!?]+$/g;

const POPOVER_WIDTH = 320;
const POPOVER_HEIGHT = 240;

type Hit = { word: string; start: number; end: number };

export function wordAt(text: string, offset: number): Hit | null {
  for (const match of text.matchAll(WORD)) {
    const start = match.index ?? 0;
    const end = start + match[0].length;
    if (offset >= start && offset <= end) return { word: match[0], start, end };
  }
  return null;
}

export function sentenceAt(text: string, offset: number): string {
  let last = "";
  for (const match of text.matchAll(SENTENCE)) {
    const start = match.index ?? 0;
    const end = start + match[0].length;
    if (offset >= start && offset < end) return match[0].trim();
    last = match[0];
  }
  return (last || text).trim();
}

function caretAt(x: number, y: number): { node: Text; offset: number } | null {
  const doc = document as Document & {
    caretRangeFromPoint?: (x: number, y: number) => Range | null;
    caretPositionFromPoint?: (x: number, y: number) => { offsetNode: Node; offset: number } | null;
  };
  if (doc.caretRangeFromPoint) {
    const range = doc.caretRangeFromPoint(x, y);
    if (range?.startContainer.nodeType === Node.TEXT_NODE) {
      return { node: range.startContainer as Text, offset: range.startOffset };
    }
  }
  if (doc.caretPositionFromPoint) {
    const position = doc.caretPositionFromPoint(x, y);
    if (position?.offsetNode.nodeType === Node.TEXT_NODE) {
      return { node: position.offsetNode as Text, offset: position.offset };
    }
  }
  return null;
}

type Target = {
  surface: string;
  sentence: string;
  paragraphIndex: number;
  left: number;
  top: number;
};

type State =
  | { status: "loading" }
  | { status: "ready"; result: ResolveResult }
  | { status: "error"; message: string };

export type WordLookup = ReturnType<typeof useWordLookup>;

type LookupOptions = {
  onMarksChanged?: () => void;
  onLookup?: (paragraphIndex: number, wordSenseId: number | null) => void;
};

export function useWordLookup(article: Article, options: LookupOptions = {}) {
  const handlers = useRef(options);
  handlers.current = options;
  const [target, setTarget] = useState<Target | null>(null);
  const [state, setState] = useState<State>({ status: "loading" });
  const [keptAs, setKeptAs] = useState<number | null>(null);
  const [notice, setNotice] = useState("");

  const open = useCallback((surface: string, sentence: string, paragraphIndex: number, x: number, y: number) => {
    const width = Math.min(POPOVER_WIDTH, window.innerWidth - 24);
    const left = Math.min(Math.max(12, x - width / 2), window.innerWidth - width - 12);
    const top = y + POPOVER_HEIGHT > window.innerHeight - 12 ? Math.max(12, y - POPOVER_HEIGHT - 16) : y + 16;
    setNotice("");
    setKeptAs(null);
    setState({ status: "loading" });
    setTarget({ surface, sentence, paragraphIndex, left, top });
  }, []);

  const close = useCallback(() => {
    setTarget(null);
    setNotice("");
  }, []);

  const onClick = useCallback((event: MouseEvent<HTMLDivElement>) => {
    if (event.defaultPrevented) return;
    if (window.getSelection()?.toString().trim()) return;
    const hit = caretAt(event.clientX, event.clientY);
    if (!hit) return;
    const paragraph = hit.node.parentElement?.closest<HTMLElement>("p[data-paragraph]");
    if (!paragraph || !event.currentTarget.contains(paragraph)) return;
    const leadingText = document.createRange();
    leadingText.selectNodeContents(paragraph);
    leadingText.setEnd(hit.node, hit.offset);
    const text = paragraph.textContent ?? "";
    const word = wordAt(text, leadingText.toString().length);
    if (!word) return;
    event.preventDefault();
    open(word.word, sentenceAt(text, word.start), Number(paragraph.dataset.paragraph), event.clientX, event.clientY);
  }, [open]);

  useEffect(() => {
    if (!target) return;
    let active = true;
    resolveWord(target.sentence, target.surface)
      .then((result) => {
        if (!active) return;
        setState({ status: "ready", result });
        handlers.current.onLookup?.(target.paragraphIndex, result.word_sense_id);
      })
      .catch((error: unknown) => {
        if (!active) return;
        const message = error instanceof ApiError ? error.message : "查词失败，请稍后再试。";
        setState({ status: "error", message });
      });
    return () => { active = false; };
  }, [target]);

  async function keep(payload: { sense_key?: string; term?: string; definition?: string; pos?: string | null }) {
    if (!target) return;
    try {
      const word = await keepWord({
        ...payload,
        article_id: article.uid,
        article_ref: article.id,
        source_title: article.title,
        context: target.sentence,
      });
      setKeptAs(word.word_sense_id);
      setNotice("已收进生词本，今天复习时会出现。");
      handlers.current.onMarksChanged?.();
    } catch (error) {
      setNotice(error instanceof ApiError ? error.message : "未能收进生词本，请稍后再试。");
    }
  }

  return { target, state, keptAs, notice, onClick, close, keep };
}

export function WordPopover({ lookup, onClose, marks, onMarksChanged, onExplain }: {
  lookup: WordLookup;
  onClose: () => void;
  marks: Map<number, ArticleMark>;
  onMarksChanged: () => void;
  onExplain: (paragraphIndex: number) => void;
}) {
  const node = useRef<HTMLDivElement>(null);
  const { target, state, keptAs, notice } = lookup;

  useEffect(() => {
    if (!target) return;
    node.current?.querySelector<HTMLButtonElement>("button")?.focus({ preventScroll: true });
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !node.current?.contains(event.target)) onClose();
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") { event.preventDefault(); onClose(); }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [target, onClose]);

  if (!target) return null;
  const kept = keptAs !== null || (state.status === "ready" && state.result.kept);

  return (
    <div className="word-popover" role="dialog" aria-label="词语释义" ref={node}
      style={{ left: target.left, top: target.top }}>
      <div className="word-popover-head">
        <span className="word-popover-term" lang="en">{target.surface}</span>
        <IconButton icon={X} label="关闭释义" onClick={onClose} />
      </div>

      {state.status === "loading" && <p className="word-popover-muted">正在查词典…</p>}
      {state.status === "error" && <p className="word-popover-muted" role="alert">{state.message}</p>}

      {state.status === "ready" && <PopoverBody result={state.result} kept={kept} onKeep={lookup.keep}
        mark={state.result.word_sense_id ? marks.get(state.result.word_sense_id) : undefined}
        onMarksChanged={onMarksChanged} />}

      {notice && <p className="word-popover-notice" role="status">{notice}</p>}
      {target.sentence && <blockquote className="word-popover-context" lang="en">{target.sentence}</blockquote>}
      {state.status === "ready" && <SentenceHelp
        key={target.sentence + target.surface}
        sentence={target.sentence} surface={target.surface} senseKey={state.result.chosen_sense_key}
        onExplain={() => onExplain(target.paragraphIndex)} />}
    </div>
  );
}

function PopoverBody({ result, kept, onKeep, mark, onMarksChanged }: {
  result: ResolveResult;
  kept: boolean;
  onKeep: (payload: { sense_key?: string; term?: string; definition?: string; pos?: string | null }) => void;
  mark?: ArticleMark;
  onMarksChanged: () => void;
}) {
  const [draft, setDraft] = useState("");
  const chosen = result.chosen_sense_key
    ? result.candidates.find((candidate) => candidate.sense_key === result.chosen_sense_key)
    : undefined;

  if (result.ambiguous && result.candidates.length > 0) {
    return <>
      <p className="word-popover-muted">{result.lemma} 在这句里有不止一个意思，选一个：</p>
      <ul className="word-popover-senses">
        {result.candidates.slice(0, 4).map((candidate) => (
          <li key={candidate.sense_key}>
            <span>{candidate.pos && <em>{candidate.pos}</em>}{candidate.definition_zh}</span>
            <Button variant="ghost" disabled={kept} onClick={() => onKeep({ sense_key: candidate.sense_key })}>
              {kept ? "已收" : "收词"}
            </Button>
          </li>
        ))}
      </ul>
    </>;
  }

  if (chosen) {
    return <>
      <p className="word-popover-def">
        {chosen.pos && <span className="muted">{chosen.pos} </span>}{chosen.definition_zh}
      </p>
      {chosen.definition_en && <p className="word-popover-en" lang="en">{chosen.definition_en}</p>}
      <div className="word-popover-actions">
        <Button variant="primary" disabled={kept} onClick={() => onKeep({ sense_key: chosen.sense_key })}>
          {kept ? "已在生词本" : "收进生词本"}
        </Button>
        {mark && mark.level > 0 && (
          <Button variant="ghost" onClick={() => void restore(mark, onMarksChanged)}>恢复完整提示</Button>
        )}
      </div>
      {mark && <p className="word-popover-level">辅助等级：{mark.level_label}</p>}
    </>;
  }

  return <>
    <p className="word-popover-muted">本地词典没有收录 <strong lang="en">{result.surface}</strong>。写一句自己的释义，同样可以收进生词本。</p>
    <label className="field word-popover-field">
      <span className="sr-only">释义</span>
      <input className="input" value={draft} maxLength={300} placeholder="例如：港口；避风处"
        onChange={(event) => setDraft(event.target.value)} />
    </label>
    <Button variant="primary" disabled={!draft.trim() || kept}
      onClick={() => onKeep({ term: result.lemma || result.surface, definition: draft.trim() })}>
      {kept ? "已在生词本" : "收进生词本"}
    </Button>
  </>;
}

async function restore(mark: ArticleMark, onMarksChanged: () => void) {
  if (mark.word_sense_id === null) return;
  try {
    await setMasteryLevel(mark.word_sense_id, 0);
    onMarksChanged();
  } catch {
    // The world does not end if the level is not restored; the next successful
    // write will correct it.
  }
}
