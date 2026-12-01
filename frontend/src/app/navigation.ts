import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

export const sections = [
  { href: "/", label: "发现", description: "精读与本地文章" },
  { href: "/vocabulary", label: "生词本", description: "把生词留在原来的语境里" },
  { href: "/review", label: "复习", description: "回顾阅读中遇到的词" },
  { href: "/reports", label: "报告", description: "回顾自己的阅读记录" },
] as const;

export function readerId(path: string) {
  const match = /^\/read\/([1-9]\d*)\/?$/.exec(path);
  const id = match ? Number(match[1]) : undefined;
  return Number.isSafeInteger(id) ? id : undefined;
}

function isFocusedPage(path: string) {
  return !!readerId(path) || path === "/review";
}

function pageMotion(from: string, to: string) {
  if (isFocusedPage(from) && !isFocusedPage(to)) return "return";
  if (!isFocusedPage(from) && readerId(to)) return "reader";
  if (!isFocusedPage(from) && to === "/review") return "review";
  if (sections.some(({ href }) => href === from) && sections.some(({ href }) => href === to)) return "peer";
  return undefined;
}

type Entry = { path: string; key: string; from?: string };
let nextKey = 0;
const newKey = () => Date.now() + "-" + ++nextKey;

function currentEntry(): Entry {
  const state = history.state as { yuelaneEntry?: string; from?: string } | null;
  return { path: window.location.pathname, key: state?.yuelaneEntry ?? newKey(), from: state?.from };
}

export function useNavigation({ onLeave, canAnimate }: {
  onLeave: () => void;
  canAnimate: (path: string) => boolean;
}) {
  const [entry, setEntry] = useState(currentEntry);
  const current = useRef(entry);
  const scrolls = useRef(new Map<string, number>());
  const transition = useRef<ViewTransition | undefined>(undefined);
  const fallback = useRef<Animation | undefined>(undefined);
  const generation = useRef(0);
  const options = useRef({ onLeave, canAnimate });
  options.current = { onLeave, canAnimate };

  function change(next: Entry, push: boolean) {
    const from = current.current;
    if (from.key === next.key) return;
    const thisChange = ++generation.current;
    options.current.onLeave();
    scrolls.current.set(from.key, window.scrollY);
    transition.current?.skipTransition();
    fallback.current?.cancel();
    const root = document.documentElement;
    delete root.dataset.routeMotion;
    document.getElementById("route-view")?.removeAttribute("data-route-enter");
    const mode = pageMotion(from.path, next.path);
    const ready = options.current.canAnimate(next.path);
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const commit = () => {
      if (thisChange !== generation.current) return;
      if (push) history.pushState({ yuelaneEntry: next.key, from: next.from }, "", next.path);
      current.current = next;
      flushSync(() => setEntry(next));
      if (!readerId(next.path) || !ready) window.scrollTo(0, scrolls.current.get(next.key) ?? 0);
      document.querySelector<HTMLElement>("#main-content h1")?.focus({ preventScroll: true });
    };

    if (!mode || !ready || reduce) {
      commit();
      return;
    }
    if (document.startViewTransition) {
      root.dataset.routeMotion = mode;
      const animation = document.startViewTransition(commit);
      transition.current = animation;
      const done = () => {
        if (transition.current === animation) {
          delete root.dataset.routeMotion;
          transition.current = undefined;
        }
      };
      void animation.finished.then(done, done);
    } else {
      const body = document.querySelector<HTMLElement>("#route-view");
      if (!body) return;
      const enter = () => {
        if (thisChange !== generation.current) return;
        commit();
        body.dataset.routeEnter = mode;
        const target = mode === "reader" ? body.querySelector(".reader-main") : body;
        if (!target) {
          delete body.dataset.routeEnter;
          return;
        }
        const finish = (event: Event) => {
          if (event.target !== target) return;
          target.removeEventListener("animationend", finish);
          if (thisChange === generation.current) delete body.dataset.routeEnter;
        };
        target.addEventListener("animationend", finish);
      };
      if (mode === "return" || !body.animate) {
        enter();
      } else {
        const tokens = getComputedStyle(root);
        const leaving = body.animate([{ opacity: 1 }, { opacity: 0 }], {
          duration: Number.parseFloat(tokens.getPropertyValue("--yl-duration-fast")),
          easing: tokens.getPropertyValue("--yl-ease-in-out").trim(),
          fill: "both",
        });
        fallback.current = leaving;
        body.dataset.routeEnter = "leaving";
        void leaving.finished.then(() => {
          leaving.cancel();
          enter();
        }, () => {});
      }
    }
  }

  useEffect(() => {
    const previous = history.scrollRestoration;
    history.scrollRestoration = "manual";
    if (!history.state?.yuelaneEntry) history.replaceState({ yuelaneEntry: current.current.key }, "");
    const pop = () => change(currentEntry(), false);
    window.addEventListener("popstate", pop);
    return () => {
      history.scrollRestoration = previous;
      window.removeEventListener("popstate", pop);
    };
  }, []);

  function navigate(path: string) {
    if (current.current.path === path) return;
    change({ path, key: newKey(), from: current.current.path }, true);
  }

  function back() {
    if (current.current.from) history.back();
    else navigate("/");
  }

  return { path: entry.path, navigate, back };
}
