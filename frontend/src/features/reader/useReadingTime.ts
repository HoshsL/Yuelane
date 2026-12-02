import { useEffect } from "react";
import { localDay, recordReadingTime } from "../../lib/learning";
import type { Article } from "../../lib/articles";

const FLUSH_INTERVAL = 30_000;
const MAX_CHUNK_SECONDS = 300;

/**
 * Report foreground reading time in chunks.
 *
 * The report counts minutes, so the reader has to say how long it stayed open.
 * Time is only accrued while the page is visible: a tab left in the background
 * is not reading. Each chunk is capped so a machine waking from sleep cannot
 * report an implausible jump.
 */
export function useReadingTime(article: Article) {
  const { id, uid } = article;

  useEffect(() => {
    let pending = 0;
    let last = Date.now();

    function flush() {
      const now = Date.now();
      if (document.visibilityState === "visible") {
        pending += (now - last) / 1000;
      }
      last = now;
      const seconds = Math.min(Math.floor(pending), MAX_CHUNK_SECONDS);
      if (seconds < 1) return;
      pending -= seconds;
      void recordReadingTime({ article_ref: id, article_id: uid, day: localDay(), seconds })
        .catch(() => { pending += seconds; });
    }

    const timer = window.setInterval(flush, FLUSH_INTERVAL);
    document.addEventListener("visibilitychange", flush);
    window.addEventListener("pagehide", flush);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", flush);
      window.removeEventListener("pagehide", flush);
      flush();
    };
  }, [id, uid]);
}
