import { useEffect, useLayoutEffect, useRef } from "react";
import type { PropsWithChildren, RefObject } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { IconButton } from "./Controls";
import { ScrollArea } from "./ScrollArea";

export function AnchoredPopover({ anchor, fragment, range, dismissOnAnchorClick, topBoundary, layoutRoot, title, id, children, onClose }: PropsWithChildren<{
  anchor: HTMLElement;
  fragment?: number;
  range?: Range;
  dismissOnAnchorClick?: boolean;
  topBoundary?: RefObject<HTMLElement | null>;
  layoutRoot?: RefObject<HTMLElement | null>;
  title: string;
  id: string;
  onClose: () => void;
}>) {
  const node = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  const titleId = id + "-title";

  function dismiss(restore: boolean) {
    close.current();
    if (restore && anchor.isConnected) anchor.focus({ preventScroll: true });
  }

  useLayoutEffect(() => {
    const panel = node.current;
    const inner = content.current;
    if (!panel || !inner) return;
    const space = getComputedStyle(panel);
    const gap = Number.parseFloat(space.getPropertyValue("--yl-space-2"));
    const inset = Number.parseFloat(space.getPropertyValue("--yl-space-3"));
    const borderHeight = Number.parseFloat(space.borderTopWidth) + Number.parseFloat(space.borderBottomWidth);
    const viewport = window.visualViewport;
    const header = topBoundary?.current;
    const container = layoutRoot?.current;
    const parent = anchor.parentElement;
    let frame = 0;
    let side: "above" | "below" | undefined;

    function place() {
      frame = 0;
      if (!panel || !inner) return;
      const trigger = range?.getBoundingClientRect() ?? (fragment === undefined ? null : anchor.getClientRects().item(fragment))
        ?? anchor.getBoundingClientRect();
      const viewportLeft = viewport?.offsetLeft ?? 0;
      const viewportTop = viewport?.offsetTop ?? 0;
      const viewportWidth = viewport?.width ?? document.documentElement.clientWidth;
      const viewportRight = viewportLeft + viewportWidth;
      const viewportBottom = viewportTop + (viewport?.height ?? window.innerHeight);
      const visibleTop = Math.max(viewportTop, header?.getBoundingClientRect().bottom ?? 0);
      if (!anchor.isConnected || trigger.bottom <= visibleTop || trigger.top >= viewportBottom
        || trigger.right <= viewportLeft || trigger.left >= viewportRight) {
        close.current();
        return;
      }

      const maxWidth = Math.max(0, viewportWidth - 2 * inset) + "px";
      if (panel.style.maxInlineSize !== maxWidth) panel.style.maxInlineSize = maxWidth;
      const width = panel.offsetWidth;
      const height = inner.offsetHeight + borderHeight;
      const above = trigger.top - gap - visibleTop - inset;
      const below = viewportBottom - trigger.bottom - gap - inset;
      if (!side) side = height > below && above > below ? "above" : "below";
      const available = side === "above" ? above : below;
      const opposite = side === "above" ? below : above;
      // Keep the chosen side while it has room to read, even when the definition loads or expands.
      if (available < Math.min(height, 160) && opposite > available + gap) {
        side = side === "above" ? "below" : "above";
      }
      const maxHeight = Math.max(0, side === "above" ? above : below);
      const left = Math.max(viewportLeft + inset, Math.min(trigger.left, viewportRight - width - inset));
      const top = side === "above" ? trigger.top - gap - Math.min(height, maxHeight) : trigger.bottom + gap;
      const heightLimit = height > maxHeight ? maxHeight + "px" : "";
      const translation = `${left}px ${top}px`;
      if (panel.style.maxBlockSize !== heightLimit) panel.style.maxBlockSize = heightLimit;
      if (panel.style.translate !== translation) panel.style.translate = translation;
      if (panel.dataset.side !== side) panel.dataset.side = side;
    }

    panel.scrollTop = 0;
    place();
    panel.querySelector("button")?.focus({ preventScroll: true });

    function schedule() {
      if (!frame) frame = window.requestAnimationFrame(place);
    }

    function onScroll(event: Event) {
      if (event.target instanceof Node && panel?.contains(event.target)) return;
      schedule();
    }

    const resize = new ResizeObserver(schedule);
    resize.observe(inner);
    resize.observe(anchor);
    if (parent) resize.observe(parent);
    if (header) resize.observe(header);
    if (container) resize.observe(container);
    const observer = new MutationObserver(schedule);
    if (parent) observer.observe(parent, { childList: true });
    window.addEventListener("resize", schedule);
    window.addEventListener("scroll", onScroll, { capture: true, passive: true });
    viewport?.addEventListener("resize", schedule);
    viewport?.addEventListener("scroll", schedule);
    return () => {
      window.cancelAnimationFrame(frame);
      observer.disconnect();
      resize.disconnect();
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", onScroll, true);
      viewport?.removeEventListener("resize", schedule);
      viewport?.removeEventListener("scroll", schedule);
    };
  }, [anchor, fragment, range, topBoundary, layoutRoot]);

  useEffect(() => {
    function handleClick(event: MouseEvent | PointerEvent) {
      if (event.target instanceof Node && (dismissOnAnchorClick || !anchor.contains(event.target)) && !node.current?.contains(event.target)) {
        dismiss(false);
      }
    }
    function handleKey(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      event.preventDefault();
      dismiss(true);
    }
    const eventName = dismissOnAnchorClick ? "pointerdown" : "click";
    document.addEventListener(eventName, handleClick, true);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener(eventName, handleClick, true);
      document.removeEventListener("keydown", handleKey);
    };
  }, [anchor, dismissOnAnchorClick]);

  return createPortal(
    <ScrollArea ref={node} id={id} className="anchored-popover" role="dialog" aria-labelledby={titleId}>
      <div ref={content} className="anchored-popover-content">
        <div className="anchored-popover-heading">
          <h3 id={titleId}>{title}</h3>
          <IconButton icon={X} label="关闭详情" onClick={() => dismiss(true)} />
        </div>
        {children}
      </div>
    </ScrollArea>,
    document.body,
  );
}
