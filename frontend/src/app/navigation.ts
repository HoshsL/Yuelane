import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { prefersReducedMotion } from "../lib/motion";

export const sections = [
  { href: "/", label: "发现", description: "精读与本地文章" },
  { href: "/vocabulary", label: "生词本", description: "把生词留在原来的语境里" },
  { href: "/training", label: "训练", description: "词汇、语境与阅读练习" },
  { href: "/reports", label: "报告", description: "回顾自己的阅读记录" },
  { href: "/user", label: "用户", description: "档案、订阅源与设置" },
] as const;

export function readerId(path: string) {
  const match = /^\/read\/([1-9]\d*)\/?$/.exec(path);
  const id = match ? Number(match[1]) : undefined;
  return Number.isSafeInteger(id) ? id : undefined;
}

function pageMotion(from: string, to: string) {
  const fromFocus = readerId(from) || from === "/review/session" || from.startsWith("/training/session");
  const toFocus = readerId(to) || to === "/review/session" || to.startsWith("/training/session");
  if (fromFocus && !toFocus) return "return";
  if (!fromFocus && toFocus) return "reader";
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
  onLeave: () => Promise<void> | undefined;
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

  function cancelMotion() {
    generation.current++;
    transition.current?.skipTransition();
    fallback.current?.cancel();
    document.documentElement.removeAttribute("data-route-motion");
    document.querySelector("[data-route-enter]")?.removeAttribute("data-route-enter");
  }

  function change(next: Entry, push: boolean) {
    const from = current.current;
    cancelMotion();
    if (from.key === next.key) return;
    const thisChange = generation.current;
    scrolls.current.set(from.key, window.scrollY);
    const mode = pageMotion(from.path, next.path);
    const ready = options.current.canAnimate(next.path);
    const root = document.documentElement;
    const commit = () => {
      if (thisChange !== generation.current) return;
      if (push) history.pushState({ yuelaneEntry: next.key, from: next.from }, "", next.path);
      current.current = next;
      flushSync(() => setEntry(next));
      if (!readerId(next.path) || !ready) window.scrollTo(0, scrolls.current.get(next.key) ?? 0);
      document.querySelector<HTMLElement>("#main-content h1")?.focus({ preventScroll: true });
    };

    function runTransition() {
      if (thisChange !== generation.current) return;
      if (!mode || !ready || prefersReducedMotion()) {
        commit();
        return;
      }
      if (mode !== "peer" && document.startViewTransition) {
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
        return;
      }

      const selector = mode === "peer" ? "#main-content" : "#route-view";
      const enter = () => {
        if (thisChange !== generation.current) return;
        commit();
        const incoming = document.querySelector<HTMLElement>(selector);
        const target = mode === "reader" ? incoming?.querySelector(".reader-main, .review-session-main") : incoming;
        if (!incoming || !target) return;
        incoming.dataset.routeEnter = mode;
        const finish = (event: Event) => {
          if (event.target !== target) return;
          target.removeEventListener("animationend", finish);
          target.removeEventListener("animationcancel", finish);
          if (thisChange === generation.current) delete incoming.dataset.routeEnter;
        };
        target.addEventListener("animationend", finish);
        target.addEventListener("animationcancel", finish);
      };
      const outgoing = document.querySelector<HTMLElement>(selector);
      if (mode === "return" || !outgoing?.animate) {
        enter();
      } else {
        const tokens = getComputedStyle(root);
        const leaving = outgoing.animate([{ opacity: 1 }, { opacity: 0 }], {
          duration: Number.parseFloat(tokens.getPropertyValue("--yl-duration-fast")),
          easing: tokens.getPropertyValue("--yl-ease-in-out").trim(),
          fill: "both",
        });
        fallback.current = leaving;
        outgoing.dataset.routeEnter = "leaving";
        void leaving.finished.then(() => {
          leaving.cancel();
          if (thisChange === generation.current) delete outgoing.dataset.routeEnter;
          enter();
        }, () => {});
      }
    }

    const closing = options.current.onLeave();
    if (closing) void closing.then(runTransition);
    else runTransition();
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
      cancelMotion();
    };
  }, []);

  function navigate(path: string) {
    if (current.current.path === path) {
      cancelMotion();
      return;
    }
    change({ path, key: newKey(), from: current.current.path }, true);
  }

  function back() {
    if (current.current.from) history.back();
    else navigate("/");
  }

  return { path: entry.path, navigate, back };
}
