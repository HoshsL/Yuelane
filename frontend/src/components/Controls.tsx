import { useLayoutEffect, useRef } from "react";
import type { ComponentPropsWithRef, PropsWithChildren, ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { ChevronDown, LoaderCircle, Search, X } from "lucide-react";

export function Icon({ icon: Glyph, size = 16 }: { icon: LucideIcon; size?: number }) {
  return <Glyph size={size} strokeWidth={1.75} aria-hidden="true" focusable="false" />;
}

type Variant = "primary" | "secondary" | "ghost" | "quiet" | "danger";
type ButtonProps = ComponentPropsWithRef<"button"> & { variant?: Variant; busy?: boolean };

export function Button({ variant = "secondary", className, children, busy, ...props }: ButtonProps) {
  return (
    <button
      type="button"
      className={["button", className].filter(Boolean).join(" ")}
      data-variant={variant}
      aria-busy={busy || undefined}
      aria-disabled={busy || props["aria-disabled"]}
      {...props}
    >
      {busy && <span className="button-spinner"><Icon icon={LoaderCircle} size={14} /></span>}
      <span className="button-label">{children}</span>
    </button>
  );
}

export function ActionLink({ href, children, variant = "primary" }: PropsWithChildren<{
  href: string;
  variant?: Variant;
}>) {
  return <a className="button" data-variant={variant} href={href}><span className="button-label">{children}</span></a>;
}

export function IconButton({ icon, label, iconSize = 18, className, children, ...props }: ComponentPropsWithRef<"button"> & {
  icon: LucideIcon;
  label: string;
  iconSize?: number;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={["icon-button", className].filter(Boolean).join(" ")}
      {...props}
    >
      <Icon icon={icon} size={iconSize} />
      {children}
    </button>
  );
}

export function IconLink({ icon, label, iconSize = 18, className, ...props }: ComponentPropsWithRef<"a"> & {
  icon: LucideIcon;
  label: string;
  iconSize?: number;
}) {
  return (
    <a
      className={["icon-button", className].filter(Boolean).join(" ")}
      aria-label={label}
      title={label}
      {...props}
    >
      <Icon icon={icon} size={iconSize} />
    </a>
  );
}

export function SelectControl({ className, ...props }: ComponentPropsWithRef<"select">) {
  return <span className={["select-control", className].filter(Boolean).join(" ")}>
    <select className="input" {...props} />
    <Icon icon={ChevronDown} />
  </span>;
}

export function SearchInput({ className, withIcon, ...props }: ComponentPropsWithRef<"input"> & { withIcon?: boolean }) {
  const input = <input type="search" autoComplete="off" enterKeyHint="search"
    className={withIcon ? "input search-input" : ["search-input", className].filter(Boolean).join(" ")} {...props} />;
  return withIcon ? <span className={["search-control", className].filter(Boolean).join(" ")}>
    <Icon icon={Search} />{input}
  </span> : input;
}

export function Modal({ title, children, onClose, sheet = false, drawer = false, busy = false }: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  sheet?: boolean;
  drawer?: boolean;
  busy?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);

  useLayoutEffect(() => {
    const node = dialog.current;
    const opener = document.activeElement;
    node?.showModal();
    node?.querySelector<HTMLElement>("[data-initial-focus]")?.focus({ preventScroll: true });
    return () => {
      node?.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      ref={dialog}
      className={drawer ? "modal word-drawer" : sheet ? "modal mobile-sheet" : "modal"}
      aria-labelledby="modal-title"
      onKeyDown={(event) => {
        if (event.key !== "Escape") return;
        event.preventDefault();
        event.stopPropagation();
        if (!busy) onClose();
      }}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      onClick={(event) => { if (event.target === event.currentTarget && !busy) onClose(); }}
    >
      <div className="modal-body">
        <div className="modal-heading">
          <h2 id="modal-title" className="section-title">{title}</h2>
          <IconButton icon={X} label="关闭" onClick={onClose} disabled={busy} />
        </div>
        {children}
      </div>
    </dialog>
  );
}
