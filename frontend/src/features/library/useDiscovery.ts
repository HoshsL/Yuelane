import { useEffect, useMemo, useState } from "react";
import { listArticles, loadDiscovery, loadGroups } from "../../lib/articles";
import type { ArticleFilters, ArticlePage, Difficulty, Duration, Topic } from "../../lib/articles";
import { waitForReadingSaves } from "../reader/readingPosition";

type Remote<T> = { data?: T; failed: boolean };

function useRemote<T>(load: (signal: AbortSignal) => Promise<T>, enabled: boolean, revision: string, retain = false) {
  const [result, setResult] = useState<Remote<T> & { request?: typeof load }>({ failed: false });
  useEffect(() => {
    if (!enabled) return;
    const request = new AbortController();
    void waitForReadingSaves().then(async () => {
      if (request.signal.aborted) return;
      try {
        const data = await load(request.signal);
        if (!request.signal.aborted) setResult({ data, failed: false, request: load });
      } catch {
        if (!request.signal.aborted) setResult((previous) => ({
          data: previous.request === load || retain ? previous.data : undefined,
          failed: true,
          request: load,
        }));
      }
    });
    return () => request.abort();
  }, [load, enabled, revision, retain]);
  return result.request === load ? { ...result, pending: false } : { data: retain ? result.data : undefined, failed: false, pending: true };
}

function usePage(filters: ArticleFilters, enabled: boolean, revision: string) {
  const load = useMemo(() => async (signal: AbortSignal) => ({
    page: await listArticles({ ...filters, signal }),
    offset: filters.offset ?? 0,
    key: JSON.stringify(filters),
    saved: Boolean(filters.bookmarked),
  }), [filters]);
  const { data, failed, pending } = useRemote(load, enabled, revision, true);
  return { page: data?.page, displayedOffset: data?.offset ?? 0, resultKey: data?.key, saved: data?.saved, failed, pending };
}

export function useLibrary(active: boolean, dataRevision: number) {
  const [topic, setTopic] = useState<Topic | "">("");
  const [difficulty, setDifficulty] = useState<Difficulty | "">("");
  const [duration, setDuration] = useState<Duration | "">("");
  const [offset, setOffset] = useState(0);
  const [shelf, setShelf] = useState<"imported" | "saved" | "archived">("imported");
  const [group, setGroup] = useState<number | undefined>(undefined);
  const [shelfOffset, setShelfOffset] = useState(0);
  const [retry, setRetry] = useState(0);
  const revision = dataRevision + ":" + retry;
  const reload = () => setRetry((value) => value + 1);
  const browseFilters = useMemo(() => ({ origin: "online", topic, difficulty, duration, offset } as const), [topic, difficulty, duration, offset]);
  const shelfFilters = useMemo(() => shelf === "saved"
    ? { bookmarked: true, offset: shelfOffset }
    : shelf === "archived"
      ? { archived: true, offset: shelfOffset }
      : { origin: "imported", groupId: group, offset: shelfOffset } as const, [shelf, group, shelfOffset]);

  return {
    reading: useRemote(loadDiscovery, active, revision),
    browsing: usePage(browseFilters, active, revision),
    personal: usePage(shelfFilters, active, revision),
    groups: useRemote(loadGroups, active, revision),
    reload,
    topic, difficulty, duration, setOffset,
    changeTopic: (value: Topic | "") => { setTopic(value); setOffset(0); },
    changeDifficulty: (value: Difficulty | "") => { setDifficulty(value); setOffset(0); },
    changeDuration: (value: Duration | "") => { setDuration(value); setOffset(0); },
    shelf, group, setShelfOffset,
    changeShelf: (value: "imported" | "saved" | "archived") => { setShelf(value); setShelfOffset(0); },
    changeGroup: (value: number | undefined) => { setGroup(value); setShelfOffset(0); },
  };
}

export type DiscoveryLibrary = ReturnType<typeof useLibrary>;
