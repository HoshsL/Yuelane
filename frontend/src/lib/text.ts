const SENTENCE_BOUNDARY = /(?<=[.!?])\s+(?=[A-Z0-9"“‘])/g;
const WORD = /[A-Za-z][A-Za-z'\u2019-]*/g;

export type Span = { start: number; end: number; text: string };

export function sentenceSpans(text: string): Span[] {
  const spans: Span[] = [];
  let start = 0;
  for (const match of text.matchAll(SENTENCE_BOUNDARY)) {
    const end = match.index ?? 0;
    if (end > start) spans.push({ start, end, text: text.slice(start, end) });
    start = end + match[0].length;
  }
  if (start < text.length) spans.push({ start, end: text.length, text: text.slice(start) });
  return spans;
}

export function wordSpans(text: string): Span[] {
  return Array.from(text.matchAll(WORD), (match) => {
    const start = match.index ?? 0;
    return { start, end: start + match[0].length, text: match[0] };
  });
}

export function sentenceAt(text: string, offset: number): Span {
  return sentenceSpans(text).find((span) => offset >= span.start && offset < span.end)
    ?? { start: 0, end: text.length, text };
}
