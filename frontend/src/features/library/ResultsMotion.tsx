import { useLayoutEffect, useRef } from "react";
import type { PropsWithChildren } from "react";
import { prefersReducedMotion } from "../../lib/motion";

export function ResultsMotion({ children, pending }: PropsWithChildren<{ pending: boolean }>) {
  const frame = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const outer = frame.current;
    const inner = content.current;
    if (!outer || !inner || !outer.animate) return;
    let previous = inner.offsetHeight;
    let motion: Animation | undefined;
    const observer = new ResizeObserver(() => {
      const height = inner.offsetHeight;
      if (height === previous) return;
      const start = motion ? outer.getBoundingClientRect().height : previous;
      previous = height;
      motion?.cancel();
      outer.removeAttribute("data-resizing");
      if (prefersReducedMotion() || Math.abs(start - height) < 1) return;
      const tokens = getComputedStyle(outer);
      outer.setAttribute("data-resizing", "");
      const current = outer.animate([{ height: start + "px" }, { height: height + "px" }], {
        duration: Number.parseFloat(tokens.getPropertyValue("--yl-duration-base")),
        easing: tokens.getPropertyValue("--yl-ease-standard").trim(),
      });
      motion = current;
      void current.finished.then(() => {
        if (motion !== current) return;
        motion = undefined;
        outer.removeAttribute("data-resizing");
      }, () => {});
    });
    observer.observe(inner);
    return () => {
      observer.disconnect();
      motion?.cancel();
      outer.removeAttribute("data-resizing");
    };
  }, []);

  return <div className="catalog-results" ref={frame} aria-busy={pending || undefined}><div ref={content}>{children}</div></div>;
}
