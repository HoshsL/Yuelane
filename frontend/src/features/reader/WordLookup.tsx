import { useToast } from "../../components/Toast";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { MouseEvent, RefObject } from "react";
import { Button, Input } from "../../components/Controls";
import { AnchoredPopover } from "../../components/AnchoredPopover";
import { ApiError } from "../../lib/api";
import { keepWord, resolveWord, setMasteryLevel } from "../../lib/learning";
import type { ArticleMark, ResolveResult } from "../../lib/learning";
import type { Article } from "../../lib/articles";
import { SentenceHelp } from "./SentenceHelp";

const SENTENCE = /[^.!?]*[.!?]+["'\u201d)]*\s*|[^.!?]+$/g;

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

type Target = {
  surface: string;
  sentence: string;
  paragraphIndex: number;
  anchor: HTMLElement;
  fragment?: number;
};

type State =
  | { status: "loading" }
  | { status: "ready"; result: ResolveResult };

export type WordLookup = ReturnType<typeof useWordLookup>;

type LookupOptions = {
  onMarksChanged?: () => void;
  onLookup?: (paragraphIndex: number, wordSenseId: number | null) => void;
};

export function useWordLookup(article: Article, options: LookupOptions = {}) {
  const notify = useToast();
  const handlers = useRef(options);
  handlers.current = options;
  const [target, setTarget] = useState<Target | null>(null);
  const [state, setState] = useState<State>({ status: "loading" });
  const [keptAs, setKeptAs] = useState<number | null>(null);

  const close = useCallback(() => {
    setTarget(null);
  }, []);

  const onClick = useCallback((event: MouseEvent<HTMLDivElement>) => {
    if (event.defaultPrevented) return;
    if (window.getSelection()?.toString().trim()) return;
    const token = (event.target as Element).closest<HTMLElement>("[data-word]");
    if (!token?.dataset.gloss || !token.dataset.word) return;
    const paragraph = token.closest<HTMLElement>("p[data-paragraph]");
    if (!paragraph || !event.currentTarget.contains(paragraph)) return;
    event.preventDefault();
    if (token === target?.anchor) {
      close();
      return;
    }
    const { clientX, clientY } = event;
    const fragment = Array.from(token.getClientRects()).findIndex((rect) =>
      clientX >= rect.left && clientX <= rect.right && clientY >= rect.top && clientY <= rect.bottom);
    setKeptAs(null);
    setState({ status: "loading" });
    setTarget({
      surface: token.dataset.word,
      sentence: sentenceAt(paragraph.textContent ?? "", Number(token.dataset.wordStart)),
      paragraphIndex: Number(paragraph.dataset.paragraph),
      anchor: token,
      fragment: fragment >= 0 ? fragment : undefined,
    });
  }, [close, target?.anchor]);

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
        notify(message, "error");
        close();
      });
    return () => { active = false; };
  }, [target, close, notify]);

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
      notify("已收进生词本，今天复习时会出现。", "success");
      handlers.current.onMarksChanged?.();
    } catch (error) {
      notify(error instanceof ApiError ? error.message : "未能收进生词本，请稍后再试。", "error");
    }
  }

  return { target, state, keptAs, onClick, close, keep };
}

export function WordPopover({ lookup, onClose, marks, topBoundary, layoutRoot, onMarksChanged, onExplain }: {
  lookup: WordLookup;
  onClose: () => void;
  marks: Map<number, ArticleMark>;
  topBoundary: RefObject<HTMLElement | null>;
  layoutRoot: RefObject<HTMLElement | null>;
  onMarksChanged: () => void;
  onExplain: (paragraphIndex: number) => void;
}) {
  const { target, state, keptAs } = lookup;
  const anchor = target?.anchor;

  useLayoutEffect(() => {
    if (!anchor) return;
    anchor.setAttribute("data-lookup-word", "");
    return () => anchor.removeAttribute("data-lookup-word");
  }, [anchor]);

  if (!target) return null;
  const kept = keptAs !== null || (state.status === "ready" && state.result.kept);

  return (
    <AnchoredPopover anchor={target.anchor} fragment={target.fragment} topBoundary={topBoundary}
      layoutRoot={layoutRoot} title={target.surface} id="word-card" onClose={onClose}>
      {state.status === "loading" && <p className="word-popover-muted" role="status">正在查词典…</p>}

      {state.status === "ready" && <PopoverBody result={state.result} kept={kept} onKeep={lookup.keep}
        mark={state.result.word_sense_id ? marks.get(state.result.word_sense_id) : undefined}
        onMarksChanged={onMarksChanged} />}

      {target.sentence && <blockquote className="word-popover-context" lang="en">{target.sentence}</blockquote>}
      {state.status === "ready" && <SentenceHelp
        key={target.sentence + target.surface}
        sentence={target.sentence} surface={target.surface} senseKey={state.result.chosen_sense_key}
        onExplain={() => onExplain(target.paragraphIndex)} />}
    </AnchoredPopover>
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
      {result.reason && <p className="word-popover-muted">{result.reason}</p>}
      <div className="word-popover-actions">
        <Button variant="primary" disabled={kept} onClick={() => onKeep({ sense_key: chosen.sense_key })}>
          {kept ? "已在生词本" : "收进生词本"}
        </Button>
        {mark && mark.level > 0 && (
          <Button variant="ghost" onClick={() => void restore(mark, onMarksChanged)}>恢复完整提示</Button>
        )}
      </div>
      {mark && <p className="word-popover-level">辅助等级：{mark.level_label}</p>}
      {mark?.reason && <p className="word-popover-muted">{mark.reason}</p>}
    </>;
  }

  return <>
    <p className="word-popover-muted">本地词典没有收录 <strong lang="en">{result.surface}</strong>。写一句自己的释义，同样可以收进生词本。</p>
    <label className="field word-popover-field">
      <span className="sr-only">释义</span>
      <Input value={draft} maxLength={300} placeholder="例如：港口；避风处"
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
