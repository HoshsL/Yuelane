import { useEffect, useState } from "react";
import type { RefObject } from "react";
import { loadTideMap, reportParagraphEvent } from "../../lib/learning";
import type { ParagraphSignal } from "../../lib/learning";

type Payload = Parameters<typeof reportParagraphEvent>[1];

/**
 * Watch which paragraph the reader is actually in and report the behaviour.
 *
 * Count the most visible paragraph while the page is in the foreground.
 */
export function useParagraphSignals(
  articleUid: string | undefined,
  body: RefObject<HTMLDivElement | null>,
) {
  const [signals, setSignals] = useState<ParagraphSignal[]>([]);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    if (!articleUid) return;
    let live = true;
    loadTideMap(articleUid)
      .then((map) => { if (live) setSignals(map.paragraphs); })
      .catch(() => { if (live) setSignals([]); });
    return () => { live = false; };
  }, [articleUid, revision]);

  useEffect(() => {
    const node = body.current;
    if (!articleUid || !node) return;
    const uid = articleUid;
    const seen = new Set<number>();
    let current: number | null = null;
    let suspended: number | null = null;
    let enteredAt = 0;
    let active = true;

    function send(payload: Payload) {
      void reportParagraphEvent(uid, payload).then(() => {
        if (active && payload.event_type !== "paragraph_enter") setRevision((value) => value + 1);
      }).catch(() => {});
    }

    function leave() {
      if (current === null) return;
      const dwell = Math.max(0, (performance.now() - enteredAt) / 1000);
      send({ paragraph_index: current, event_type: "paragraph_exit", dwell_seconds: dwell });
      current = null;
    }

    function enter(index: number, resumed: boolean) {
      if (seen.has(index) && !resumed) send({ paragraph_index: index, event_type: "repeat_read" });
      seen.add(index);
      send({ paragraph_index: index, event_type: "paragraph_enter" });
      current = index;
      enteredAt = performance.now();
    }

    const ratios = new Map<number, number>();
    function updateCurrent() {
      if (document.hidden) return;
      let best: number | null = null;
      let top = 0;
      for (const [index, ratio] of ratios) {
        if (ratio > top) { top = ratio; best = index; }
      }
      if (best === current) return;
      leave();
      if (best !== null) enter(best, best === suspended);
      suspended = null;
    }

    function onVisibility() {
      if (document.hidden) {
        suspended = current;
        leave();
      } else {
        updateCurrent();
      }
    }

    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        const index = Number((entry.target as HTMLElement).dataset.paragraph);
        if (Number.isFinite(index)) ratios.set(index, entry.intersectionRatio);
      }
      updateCurrent();
    }, { threshold: [0, 0.2, 0.5, 0.8, 1] });

    node.querySelectorAll<HTMLElement>("p[data-paragraph]").forEach((paragraph) => observer.observe(paragraph));
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      active = false;
      document.removeEventListener("visibilitychange", onVisibility);
      observer.disconnect();
      leave();
    };
  }, [articleUid, body]);

  function reportSignal(payload: Payload) {
    if (!articleUid) return;
    void reportParagraphEvent(articleUid, payload).then(() => setRevision((value) => value + 1)).catch(() => {});
  }

  function reportLookup(paragraphIndex: number, wordSenseId: number | null) {
    reportSignal({
      paragraph_index: paragraphIndex,
      event_type: "lookup",
      word_sense_id: wordSenseId ?? undefined,
    });
  }

  function reportExplanation(paragraphIndex: number) {
    reportSignal({ paragraph_index: paragraphIndex, event_type: "explain_request" });
  }

  return { signals, reportLookup, reportExplanation };
}
