import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { ArrowRight, Search, X } from "lucide-react";
import { Button, Icon, IconButton } from "../../components/Controls";
import { articleHref, listArticles } from "../../lib/articles";
import type { ArticlePage } from "../../lib/articles";

export function MastheadSearch() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [result, setResult] = useState<{ query: string; page?: ArticlePage }>();
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const restoreFocus = useRef(false);
  const panelId = useId();
  const inputId = useId();
  const mac = /Mac|iPhone|iPad/.test(navigator.platform);
  const query = input.trim();

  const show = useCallback(() => {
    if (open) {
      field.current?.focus({ preventScroll: true });
      return;
    }
    setInput("");
    setResult(undefined);
    setOpen(true);
  }, [open]);

  function clearOrClose() {
    if (input) {
      setInput("");
      setResult(undefined);
      field.current?.focus({ preventScroll: true });
      return;
    }
    restoreFocus.current = true;
    setOpen(false);
  }

  useLayoutEffect(() => {
    if (open) field.current?.focus({ preventScroll: true });
    else if (restoreFocus.current) {
      restoreFocus.current = false;
      trigger.current?.focus({ preventScroll: true });
    }
  }, [open]);

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (event.defaultPrevented || event.isComposing || event.altKey || event.shiftKey
          || !(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "k"
          || document.querySelector("dialog[open]")) return;
      event.preventDefault();
      show();
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [show]);

  useEffect(() => {
    if (!open) return;
    function dismissOutside(event: PointerEvent) {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false);
    }
    document.addEventListener("pointerdown", dismissOutside);
    return () => document.removeEventListener("pointerdown", dismissOutside);
  }, [open]);

  useEffect(() => {
    if (!open || !query) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      listArticles({ query, signal: controller.signal })
        .then((page) => { if (!controller.signal.aborted) setResult({ query, page }); })
        .catch(() => { if (!controller.signal.aborted) setResult({ query }); });
    }, 300);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [open, query]);

  const ready = result?.query === query;
  const items = ready ? result.page?.items : undefined;
  let status = "正在搜索…";
  if (ready) {
    if (!items) status = "无法搜索文章。请检查本地服务后再试。";
    else status = items.length ? "找到 " + items.length + " 篇文章" : "没有找到匹配的文章。";
  }

  return (
    <div className="masthead-search" ref={root} data-open={open || undefined}
      onBlur={(event) => {
        if (open && event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (!open || event.key !== "Escape" || event.nativeEvent.isComposing) return;
        event.preventDefault();
        event.stopPropagation();
        clearOrClose();
      }}>
      <Button ref={trigger} className="masthead-search-trigger" variant="ghost" aria-label="搜索文章"
        aria-expanded={open} aria-controls={panelId} aria-keyshortcuts="Control+K Meta+K" inert={open} onClick={show}>
        <span>搜索</span><kbd aria-hidden="true">{mac ? "⌘ K" : "Ctrl K"}</kbd>
      </Button>
      <div className="masthead-search-surface" aria-hidden="true"><Icon icon={Search} size={18} /></div>
      <div id={panelId} className="masthead-search-panel" inert={!open}>
        <form className="masthead-search-field" role="search" aria-label="文章"
          onSubmit={(event) => {
            event.preventDefault();
            root.current?.querySelector<HTMLAnchorElement>(".search-result")?.focus();
          }}>
          <label className="sr-only" htmlFor={inputId}>搜索文章标题、来源或作者</label>
          <input ref={field} id={inputId} type="search" name="query" autoComplete="off" enterKeyHint="search"
            value={input} maxLength={120} placeholder="搜索文章" onChange={(event) => setInput(event.target.value)} />
          <IconButton icon={X} label={input ? "清空搜索" : "收起搜索"} iconSize={14} onClick={clearOrClose} />
        </form>
        {query && (
          <div className="search-results">
            <p className={items?.length ? "sr-only" : "muted"} role="status">{status}</p>
            {items && items.length > 0 && (
              <>
                <ul className="content-change" key={query}>
                  {items.map((item) => (
                    <li key={item.id}>
                      <a className="search-result" href={articleHref(item.id)}>
                        <span>{item.title}{item.source && <small>{item.source}</small>}</span>
                        <Icon icon={ArrowRight} />
                      </a>
                    </li>
                  ))}
                </ul>
                {result?.page?.has_more && <small>仅显示前 {items.length} 篇，可再缩小搜索范围。</small>}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
