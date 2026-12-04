import { useLayoutEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import { putPosition } from "../../lib/articles";
import type { ReadingPosition } from "../../lib/articles";

const savedInTab = new Map<number, ReadingPosition>();
const activeSaves = new Map<number, Promise<unknown>>();
export const waitForReadingSaves = () => Promise.allSettled(activeSaves.values());

function persist(id: number, position: ReadingPosition) {
  const previous = activeSaves.get(id) ?? Promise.resolve();
  const request = previous.catch(() => {}).then(() => putPosition(id, position));
  activeSaves.set(id, request);
  const clear = () => { if (activeSaves.get(id) === request) activeSaves.delete(id); };
  void request.then(clear, clear);
  return request;
}

const clamp = (value: number) => Math.max(0, Math.min(1, value));
const scrollLimit = () => Math.max(0, (document.scrollingElement?.scrollHeight ?? 0) - window.innerHeight);
const emptyPosition = { paragraph_index: 0, paragraph_offset: 0, fraction: 0 };

export function useReadingPosition(
  id: number,
  initial: ReadingPosition,
  body: RefObject<HTMLDivElement | null>,
  bar: RefObject<HTMLElement | null>,
  progress: RefObject<HTMLProgressElement | null>,
  readingMinutes: number,
) {
  const position = useRef(savedInTab.get(id) ?? initial);
  const [saveFailed, setSaveFailed] = useState(false);
  const [timeHint, setTimeHint] = useState<number | null>(null);
  const retry = useRef<() => void>(() => {});

  useLayoutEffect(() => {
    const paragraphs = Array.from(body.current?.querySelectorAll<HTMLParagraphElement>("[data-paragraph]") ?? []);
    if (!paragraphs.length) return;
    let timer = 0;
    let hintTimer = 0;
    let frame = 0;
    let alive = true;
    let unsaved = true;
    let lastScroll = 0;
    let hintShown = position.current.fraction > 0;
    let hintVisible = false;
    let hintMinutes = 0;
    const indicator = progress.current;
    const readingLine = () => (bar.current?.offsetHeight ?? 0) + 16;

    const stored = position.current;
    const paragraph = paragraphs[stored.paragraph_index];
    let start = 0;
    if (stored.fraction === 1) {
      start = scrollLimit();
    } else if (stored.fraction > 0 && paragraph) {
      const rect = paragraph.getBoundingClientRect();
      // Before the first paragraph, the ratio retains the position within the article heading.
      start = stored.paragraph_index === 0 && stored.paragraph_offset === 0
        ? stored.fraction * scrollLimit()
        : window.scrollY + rect.top + rect.height * stored.paragraph_offset - readingLine();
    }
    window.scrollTo(0, Math.max(0, start));
    lastScroll = window.scrollY;
    if (indicator) indicator.value = stored.fraction;

    function save() {
      window.clearTimeout(timer);
      if (!unsaved) return;
      unsaved = false;
      const snapshot = position.current;
      void persist(id, snapshot).then(
        () => { if (alive) setSaveFailed(false); },
        () => { if (alive) { unsaved = true; setSaveFailed(true); } },
      );
    }

    function record() {
      const scroll = window.scrollY;
      if (scroll === lastScroll) return;
      lastScroll = scroll;
      const limit = scrollLimit();
      if (scroll <= 0 || limit <= 0) {
        position.current = emptyPosition;
      } else {
        const line = readingLine();
        let lo = 0;
        let hi = paragraphs.length - 1;
        while (lo < hi) {
          const middle = (lo + hi) >>> 1;
          if (paragraphs[middle].getBoundingClientRect().bottom <= line) lo = middle + 1;
          else hi = middle;
        }
        const rect = paragraphs[lo].getBoundingClientRect();
        position.current = {
          paragraph_index: lo,
          paragraph_offset: clamp((line - rect.top) / Math.max(1, rect.height)),
          fraction: scroll >= limit - 1 ? 1 : clamp(scroll / limit),
        };
      }
      const { fraction } = position.current;
      if (alive && !hintShown && scroll > 400 && fraction < 1) {
        hintShown = true;
        hintVisible = true;
        hintTimer = window.setTimeout(() => {
          hintVisible = false;
          setTimeHint(null);
        }, 4_200);
      }
      if (alive && hintVisible) {
        const minutes = Math.max(1, Math.ceil(readingMinutes * (1 - fraction)));
        if (minutes !== hintMinutes) {
          hintMinutes = minutes;
          setTimeHint(minutes);
        }
      }
      if (indicator) indicator.value = fraction;
      savedInTab.set(id, position.current);
      unsaved = true;
      window.clearTimeout(timer);
      timer = window.setTimeout(save, 450);
    }

    const onScroll = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        frame = 0;
        record();
      });
    };
    const flush = () => {
      record();
      save();
    };
    const onHide = () => { if (document.visibilityState === "hidden") flush(); };
    retry.current = save;
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("pagehide", flush);
    document.addEventListener("visibilitychange", onHide);
    timer = window.setTimeout(save, 450);
    return () => {
      alive = false;
      if (frame) window.cancelAnimationFrame(frame);
      window.clearTimeout(hintTimer);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pagehide", flush);
      document.removeEventListener("visibilitychange", onHide);
      if (frame) flush();
      else save();
    };
  // An article view is keyed by id. Bookmark updates do not reset its reading position.
  }, [bar, body, id, progress, readingMinutes]);

  return { position, saveFailed, timeHint, retry: () => retry.current() };
}
