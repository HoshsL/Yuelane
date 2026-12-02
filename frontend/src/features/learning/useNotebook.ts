import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../lib/api";
import { listVocabulary } from "../../lib/learning";
import type { VocabularyPage } from "../../lib/learning";

const SEARCH_DELAY = 220;

export type NotebookQuery = {
  scope: string;
  query: string;
  sort: string;
  limit: number;
};

export function useNotebook(enabled: boolean, filters: NotebookQuery) {
  const [page, setPage] = useState<VocabularyPage | null>(null);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  const { scope, query, sort, limit } = filters;

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    setLoading(true);
    const timer = window.setTimeout(() => {
      listVocabulary({ scope, query, sort, limit })
        .then((result) => {
          if (!active) return;
          setPage(result);
          setError("");
        })
        .catch((reason: unknown) => {
          if (!active) return;
          setError(reason instanceof ApiError ? reason.message : "生词本未能载入。");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, query ? SEARCH_DELAY : 0);

    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [enabled, scope, query, sort, limit, version]);

  const refresh = useCallback(() => setVersion((count) => count + 1), []);

  return { page, loading, error, refresh };
}
