import { useEffect, useMemo, useState } from "react";
import { listArticles, loadDiscovery, loadGroups } from "../../lib/articles";
import type { ArticleFilters, ArticlePage, Difficulty, Duration, Topic } from "../../lib/articles";
import { waitForReadingSaves } from "../reader/readingPosition";

type Remote<T> = { data?: T; failed: boolean };

function useRemote<T>(load: (signal: AbortSignal) => Promise<T>, enabled: boolean, revision: string) {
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
          data: previous.request === load ? previous.data : undefined,
          failed: true,
          request: load,
        }));
      }
    });
    return () => request.abort();
  }, [load, enabled, revision]);
  return result.request === load ? result : { failed: false };
}

function usePage(filters: ArticleFilters, enabled: boolean, revision: string) {
  const load = useMemo(() => (signal: AbortSignal) => listArticles({ ...filters, signal }), [filters]);
  const result = useRemote<ArticlePage>(load, enabled, revision);
  return { page: result.data, failed: result.failed };
}

export function useLibrary(active: boolean, dataRevision: number) {
  const [topic, setTopic] = useState<Topic | "">("");
  const [difficulty, setDifficulty] = useState<Difficulty | "">("");
  const [duration, setDuration] = useState<Duration | "">("");
  const [offset, setOffset] = useState(0);
  const [shelf, setShelf] = useState<"imported" | "saved">("imported");
  const [group, setGroup] = useState<number | undefined>(undefined);
  const [shelfOffset, setShelfOffset] = useState(0);
  const [retry, setRetry] = useState(0);
  const revision = dataRevision + ":" + retry;
  const reload = () => setRetry((value) => value + 1);
  const browseFilters = useMemo(() => ({ origin: "online", topic, difficulty, duration, offset } as const), [topic, difficulty, duration, offset]);
  const shelfFilters = useMemo(() => shelf === "saved"
    ? { bookmarked: true, offset: shelfOffset }
    : { origin: "imported", groupId: group, offset: shelfOffset } as const, [shelf, group, shelfOffset]);

  return {
    reading: useRemote(loadDiscovery, active, revision),
    browsing: usePage(browseFilters, active, revision),
    personal: usePage(shelfFilters, active, revision),
    groups: useRemote(loadGroups, active, revision),
    reload,
    topic, difficulty, duration, offset, setOffset,
    changeTopic: (value: Topic | "") => { setTopic(value); setOffset(0); },
    changeDifficulty: (value: Difficulty | "") => { setDifficulty(value); setOffset(0); },
    changeDuration: (value: Duration | "") => { setDuration(value); setOffset(0); },
    shelf, group, shelfOffset, setShelfOffset,
    changeShelf: (value: "imported" | "saved") => { setShelf(value); setShelfOffset(0); },
    changeGroup: (value: number | undefined) => { setGroup(value); setShelfOffset(0); },
  };
}

export type DiscoveryLibrary = ReturnType<typeof useLibrary>;
