import { useLayoutEffect, useRef } from "react";

export function ActiveIndicator({ selection, activeSelector }: { selection: string; activeSelector: string }) {
  const marker = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const indicator = marker.current;
    const parent = indicator?.parentElement;
    if (!indicator || !parent) return;
    const target = parent.querySelector<HTMLElement>(activeSelector);
    const label = target?.querySelector<HTMLElement>("[data-indicator-label]") ?? target;
    if (!target || !label) {
      indicator.removeAttribute("data-positioned");
      return;
    }

    const position = (slide: boolean) => {
      const bounds = parent.getBoundingClientRect();
      const text = label.getBoundingClientRect();
      const item = target.getBoundingClientRect();
      if (!text.width) {
        indicator.removeAttribute("data-positioned");
        return;
      }
      const left = text.left - bounds.left;
      const transform = "translateX(" + left + "px) scaleX(" + text.width + ")";
      if (indicator.style.transform !== transform) {
        indicator.toggleAttribute("data-slide", slide && indicator.hasAttribute("data-positioned"));
        indicator.style.transform = transform;
      }
      indicator.style.setProperty("--indicator-row-end", (item.bottom - bounds.top) + "px");
      indicator.setAttribute("data-positioned", "");
    };

    position(true);
    const observer = new ResizeObserver(() => position(false));
    observer.observe(parent);
    observer.observe(label);
    return () => observer.disconnect();
  }, [activeSelector, selection]);

  return <span ref={marker} aria-hidden="true" className="active-indicator" />;
}
