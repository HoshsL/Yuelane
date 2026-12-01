import type { ReactNode } from "react";
import type { ArticleMark } from "../../lib/learning";

/**
 * Render one paragraph with its known word senses weakened by assistance level.
 *
 * Level 0 still gets a dotted underline: the reader is telling the learner "a
 * full gloss is available here". As the level rises the underline fades, and at
 * level 3 the word is indistinguishable from ordinary text — which is the whole
 * point of the timetable it belongs to.
 */
export function SenseText({ text, marks }: { text: string; marks: ArticleMark[] }) {
  if (!marks.length) return <>{text}</>;

  const nodes: ReactNode[] = [];
  let cursor = 0;
  marks.forEach((mark, index) => {
    if (mark.start < cursor || mark.end > text.length || mark.end <= mark.start) return;
    if (mark.start > cursor) nodes.push(text.slice(cursor, mark.start));
    nodes.push(
      <span key={index} className="sense-mark" data-level={mark.level} data-kept={mark.kept || undefined}>
        {text.slice(mark.start, mark.end)}
      </span>,
    );
    cursor = mark.end;
  });
  if (cursor < text.length) nodes.push(text.slice(cursor));
  return <>{nodes}</>;
}
