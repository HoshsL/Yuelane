import { useEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import { loadTideMap, reportParagraphEvent } from "../../lib/learning";
import type { ParagraphSignal } from "../../lib/learning";

type Payload = Parameters<typeof reportParagraphEvent>[1];

/**
 * Watch which paragraph the reader is actually in and report the behaviour.
 *
 * Two rules keep the signal honest: a paragraph is "current" only while it holds
 * the largest share of the viewport, and re-entering a paragraph already seen
 * this session is reported as a repeat read rather than a fresh look. The server
 * still drops implausible dwell times, so this side does not have to guess.
 */
export function useParagraphSignals(
  articleUid: string | undefined,
  body: RefObject<HTMLDivElement | null>,
) {
  const [signals, setSignals] = useState<ParagraphSignal[]>([]);
  const [current, setCurrent] = useState<number | null>(null);
  const currentRef = useRef<number | null>(null);
  const enteredAt = useRef(0);
  const seen = useRef(new Set<number>());

  useEffect(() => {
    if (!articleUid) return;
    let live = true;
    loadTideMap(articleUid)
      .then((map) => { if (live) setSignals(map.paragraphs); })
      .catch(() => { if (live) setSignals([]); });
    return () => { live = false; };
  }, [articleUid, current]);

  useEffect(() => {
    const node = body.current;
    if (!articleUid || !node) return;

    function send(payload: Payload) {
      void reportParagraphEvent(articleUid as string, payload).catch(() => {});
    }

    function leave() {
      if (currentRef.current === null) return;
      const dwell = Math.max(0, (Date.now() - enteredAt.current) / 1000);
      send({ paragraph_index: currentRef.current, event_type: "paragraph_exit", dwell_seconds: dwell });
      currentRef.current = null;
    }

    function enter(index: number) {
      if (seen.current.has(index)) send({ paragraph_index: index, event_type: "repeat_read" });
      seen.current.add(index);
      send({ paragraph_index: index, event_type: "paragraph_enter" });
      currentRef.current = index;
      enteredAt.current = Date.now();
      setCurrent(index);
    }

    const ratios = new Map<number, number>();
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        const index = Number((entry.target as HTMLElement).dataset.paragraph);
        if (Number.isFinite(index)) ratios.set(index, entry.intersectionRatio);
      }
      let best: number | null = null;
      let top = 0;
      for (const [index, ratio] of ratios) {
        if (ratio > top) { top = ratio; best = index; }
      }
      if (best !== null && best !== currentRef.current) {
        leave();
        enter(best);
      }
    }, { threshold: [0, 0.2, 0.5, 0.8, 1] });

    node.querySelectorAll<HTMLElement>("p[data-paragraph]").forEach((paragraph) => observer.observe(paragraph));
    return () => {
      observer.disconnect();
      leave();
    };
  }, [articleUid, body]);

  function reportLookup(wordSenseId: number) {
    if (!articleUid || currentRef.current === null) return;
    void reportParagraphEvent(articleUid, {
      paragraph_index: currentRef.current,
      event_type: "lookup",
      word_sense_id: wordSenseId,
    }).catch(() => {});
  }

  return { signals, current, reportLookup };
}
