import { useEffect, useState } from "react";
import { loadArticleMarks } from "../../lib/learning";
import type { ArticleMark } from "../../lib/learning";

/**
 * Word sense marks for one article, keyed for rendering and for the popover.
 *
 * The article detail request is what triggers annotation, so this must run after
 * it — which it does, because the reader only mounts once the article is loaded.
 */
export function useArticleMarks(articleId: number) {
  const [marks, setMarks] = useState<ArticleMark[]>([]);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let live = true;
    loadArticleMarks(articleId)
      .then((body) => { if (live) setMarks(body.marks); })
      .catch(() => { if (live) setMarks([]); });
    return () => { live = false; };
  }, [articleId, version]);

  function refresh() {
    setVersion((count) => count + 1);
  }

  const byParagraph = new Map<number, ArticleMark[]>();
  const bySense = new Map<number, ArticleMark>();
  for (const mark of marks) {
    const group = byParagraph.get(mark.paragraph_index);
    if (group) group.push(mark);
    else byParagraph.set(mark.paragraph_index, [mark]);
    if (!bySense.has(mark.word_sense_id)) bySense.set(mark.word_sense_id, mark);
  }

  return { marks, byParagraph, bySense, refresh };
}
