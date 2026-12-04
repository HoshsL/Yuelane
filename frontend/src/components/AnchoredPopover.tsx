import { useEffect, useLayoutEffect, useRef } from "react";
import type { PropsWithChildren } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { IconButton } from "./Controls";

export function AnchoredPopover({ anchor, title, id, children, onClose }: PropsWithChildren<{
  anchor: HTMLElement;
  title: string;
  id: string;
  onClose: () => void;
}>) {
  const node = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  const titleId = id + "-title";

  function dismiss(restore: boolean) {
    close.current();
    if (restore && anchor.isConnected) anchor.focus({ preventScroll: true });
  }

  useLayoutEffect(() => {
    const panel = node.current;
    if (!panel) return;
    const space = getComputedStyle(panel);
    const gap = Number.parseFloat(space.getPropertyValue("--yl-space-2"));
    const inset = Number.parseFloat(space.getPropertyValue("--yl-space-3"));

    function place() {
      if (!panel) return;
      const trigger = anchor.getBoundingClientRect();
      const width = document.documentElement.clientWidth;
      const height = window.innerHeight;
      const above = trigger.top - gap - inset;
      const below = height - trigger.bottom - gap - inset;
      panel.style.maxHeight = "";
      const { width: panelWidth, height: panelHeight } = panel.getBoundingClientRect();
      const useAbove = panelHeight > below && above > below;
      panel.style.maxHeight = Math.max(0, useAbove ? above : below) + "px";
      const center = trigger.left + trigger.width / 2;
      const left = Math.max(inset, Math.min(center - panelWidth / 2, width - panelWidth - inset));
      panel.style.left = left + "px";
      panel.style.top = (useAbove ? trigger.top - panel.offsetHeight - gap : trigger.bottom + gap) + "px";
      panel.dataset.side = useAbove ? "above" : "below";
    }

    place();
    panel.querySelector("button")?.focus({ preventScroll: true });

    function trackVisibility() {
      const rect = anchor.getBoundingClientRect();
      const visible = rect.bottom > gap && rect.top < window.innerHeight - gap
        && rect.right > -gap && rect.left < window.innerWidth + gap;
      if (!visible) close.current();
    }

    const resize = new ResizeObserver(() => place());
    resize.observe(anchor);
    window.addEventListener("resize", place);
    window.addEventListener("scroll", trackVisibility, true);
    return () => {
      resize.disconnect();
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", trackVisibility, true);
    };
  }, [anchor]);

  useEffect(() => {
    function handlePointer(event: PointerEvent) {
      if (event.target instanceof Node && !anchor.contains(event.target) && !node.current?.contains(event.target)) {
        dismiss(false);
      }
    }
    function handleKey(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      event.preventDefault();
      dismiss(true);
    }
    document.addEventListener("pointerdown", handlePointer);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("pointerdown", handlePointer);
      document.removeEventListener("keydown", handleKey);
    };
  }, [anchor]);

  return createPortal(
    <div ref={node} id={id} className="anchored-popover" role="dialog" aria-labelledby={titleId}>
      <div className="anchored-popover-heading">
        <h3 id={titleId}>{title}</h3>
        <IconButton icon={X} label="关闭详情" onClick={() => dismiss(true)} />
      </div>
      {children}
    </div>,
    document.body,
  );
}
