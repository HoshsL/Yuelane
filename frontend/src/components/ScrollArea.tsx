import type { ComponentPropsWithRef } from "react";

/**
 * Shared scroll container for panels and overlays.
 *
 * Keeps scrollbar styling, gutter and overscroll behaviour consistent instead
 * of letting every scrollable surface expose the browser default.
 */
export function ScrollArea({ className, children, ...props }: ComponentPropsWithRef<"div">) {
  return <div className={["scroll-area", className].filter(Boolean).join(" ")} tabIndex={0} {...props}>
    {children}
  </div>;
}
