import type { ReactNode } from "react";
import type { ArticleMark } from "../lib/learning";
import type { AnnotationKind } from "../lib/learning";
import { wordSpans } from "../lib/text";

export type HighlightRange = {
  start: number;
  end: number;
  kind: AnnotationKind;
};

/**
 * Render a paragraph as clickable word tokens.
 *
 * Tokens carry the state the reader needs for interaction: whether a local
 * gloss exists, the TideFade assistance level, and any reader-owned highlight.
 * The component owns no behaviour, so it stays reusable across reading views.
 */
export function AnnotatedText({ text, marks, dictionaryWords, highlights }: {
  text: string;
  marks: ArticleMark[];
  dictionaryWords: Set<string>;
  highlights: HighlightRange[];
}) {
  const nodes: ReactNode[] = [];
  let cursor = 0;
  for (const token of wordSpans(text)) {
    if (token.start > cursor) nodes.push(text.slice(cursor, token.start));
    const mark = marks.find((item) => item.start <= token.start && item.end >= token.end);
    const level = mark?.level ?? 4;
    const annotation = highlights.find((item) => item.start < token.end && item.end > token.start);
    const gloss = dictionaryWords.has(token.text.toLowerCase());
    nodes.push(
      <span
        key={token.start}
        className="word-token"
        data-word={token.text}
        data-word-start={token.start}
        data-gloss={gloss || undefined}
        tabIndex={gloss ? -1 : undefined}
        data-level={level <= 3 ? level : undefined}
        data-kept={mark?.kept || undefined}
        data-annotation={annotation?.kind}
      >{token.text}</span>,
    );
    cursor = token.end;
  }
  if (cursor < text.length) nodes.push(text.slice(cursor));
  return <>{nodes}</>;
}
