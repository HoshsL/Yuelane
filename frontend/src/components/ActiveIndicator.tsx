import { useLayoutEffect, useRef } from "react";

export function ActiveIndicator({ selection, activeSelector }: { selection: string; activeSelector: string }) {
  const marker = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const indicator = marker.current;
    const parent = indicator?.parentElement;
    if (!indicator || !parent) return;

    function position() {
      const target = parent?.querySelector<HTMLElement>(activeSelector);
      if (!indicator || !target || !target.offsetWidth) {
        indicator?.removeAttribute("data-positioned");
        return;
      }
      const { offsetLeft, offsetTop, offsetWidth, offsetHeight } = target;
      indicator.style.transform = "translate(" + offsetLeft + "px, " + (offsetTop + offsetHeight) + "px) scaleX(" + offsetWidth + ")";
      indicator.setAttribute("data-positioned", "");
    }

    position();
    const observer = new ResizeObserver(position);
    observer.observe(parent);
    return () => observer.disconnect();
  }, [activeSelector, selection]);

  return <span ref={marker} aria-hidden="true" className="active-indicator" />;
}
