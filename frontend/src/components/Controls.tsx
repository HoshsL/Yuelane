import { useId, useLayoutEffect, useRef } from "react";
import type { ComponentPropsWithRef, InvalidEvent, ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { ChevronDown, LoaderCircle, Search, X } from "lucide-react";
import { useToast } from "./toastContext";
import { ScrollArea } from "./ScrollArea";

export function Icon({ icon: Glyph, size = 16 }: { icon: LucideIcon; size?: number }) {
  return <Glyph size={size} strokeWidth={1.75} aria-hidden="true" focusable="false" />;
}

type Variant = "primary" | "secondary" | "ghost" | "quiet" | "danger";
type ButtonProps = ComponentPropsWithRef<"button"> & { variant?: Variant; busy?: boolean };

export function Button({ variant = "secondary", className, children, busy, disabled, ...props }: ButtonProps) {
  return (
    <button
      type="button"
      className={["button", className].filter(Boolean).join(" ")}
      data-variant={variant}
      aria-busy={busy || undefined}
      aria-disabled={busy || props["aria-disabled"]}
      {...props}
      disabled={busy || disabled}
    >
      {busy && <span className="button-spinner"><Icon icon={LoaderCircle} size={14} /></span>}
      <span className="button-label">{children}</span>
    </button>
  );
}

export function ActionLink({ children, className, variant = "primary", ...props }: ComponentPropsWithRef<"a"> & {
  variant?: Variant;
}) {
  return <a className={["button", className].filter(Boolean).join(" ")} data-variant={variant} {...props}>
    <span className="button-label">{children}</span>
  </a>;
}

// Domain controls supply their layout while sharing native button and focus behaviour.
export function SurfaceButton({ className, ...props }: ComponentPropsWithRef<"button">) {
  return <button type="button" className={["surface-button", className].filter(Boolean).join(" ")} {...props} />;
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

function useValidation<T extends HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>(
  onInvalid?: (event: InvalidEvent<T>) => void,
) {
  const notify = useToast();
  return (event: InvalidEvent<T>) => {
    onInvalid?.(event);
    if (event.defaultPrevented) return;
    event.preventDefault();
    const field = event.currentTarget;
    if (field.form && field.form.querySelector(":is(input, textarea, select):invalid") !== field) return;
    field.focus();
    if (field.validity.valueMissing) notify("请填写或选择此项后再继续。", "error");
    else if (field instanceof HTMLInputElement && field.type === "url" && field.validity.typeMismatch) {
      notify("请输入格式正确的链接。", "error");
    } else notify(field.validationMessage, "error");
  };
}

export function SelectControl({ className, variant = "field", onInvalid, ...props }: ComponentPropsWithRef<"select"> & {
  variant?: "field" | "toolbar";
}) {
  return <span className={["select-control", className].filter(Boolean).join(" ")} data-variant={variant}>
    <select className="input" {...props} onInvalid={useValidation(onInvalid)} />
    <Icon icon={ChevronDown} />
  </span>;
}

export function Input({ className, onInvalid, ...props }: ComponentPropsWithRef<"input">) {
  return <input className={["input", className].filter(Boolean).join(" ")} {...props} onInvalid={useValidation(onInvalid)} />;
}

export function TextArea({ className, onInvalid, ...props }: ComponentPropsWithRef<"textarea">) {
  return <textarea className={["input", className].filter(Boolean).join(" ")} {...props} onInvalid={useValidation(onInvalid)} />;
}

type ChoiceProps = Omit<ComponentPropsWithRef<"input">, "type" | "children" | "className"> & {
  className?: string;
  children: ReactNode;
};

function Choice({ className, children, type, onInvalid, ...props }: ChoiceProps & { type: "checkbox" | "radio" }) {
  return <label className={["choice-control", className].filter(Boolean).join(" ")}>
    <input type={type} {...props} onInvalid={useValidation(onInvalid)} />
    <span className="choice-indicator" aria-hidden="true" />
    <span className="choice-copy">{children}</span>
  </label>;
}

export function Checkbox(props: ChoiceProps) { return <Choice type="checkbox" {...props} />; }
export function Radio(props: ChoiceProps) { return <Choice type="radio" {...props} />; }

export function SearchInput({ className, withIcon, ...props }: ComponentPropsWithRef<"input"> & { withIcon?: boolean }) {
  const input = <Input type="search" autoComplete="off" enterKeyHint="search"
    className={withIcon ? "search-input" : ["search-input", className].filter(Boolean).join(" ")} {...props} />;
  return withIcon ? <span className={["search-control", className].filter(Boolean).join(" ")}>
    <Icon icon={Search} />{input}
  </span> : input;
}

export function Modal({ title, children, onClose, sheet = false, drawer = false, busy = false, compact = false }: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  sheet?: boolean;
  drawer?: boolean;
  busy?: boolean;
  compact?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useLayoutEffect(() => {
    const node = dialog.current;
    const opener = document.activeElement;
    const scrollY = window.scrollY;
    node?.showModal();
    if (window.scrollY !== scrollY) window.scrollTo(0, scrollY);
    const initial = node?.querySelector<HTMLElement>("[data-initial-focus]")
      ?? node?.querySelector<HTMLElement>(".modal-heading .icon-button");
    initial?.focus({ preventScroll: true });
    return () => {
      node?.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      ref={dialog}
      className={drawer ? "modal word-drawer" : sheet ? "modal mobile-sheet" : compact ? "modal modal-compact" : "modal"}
      aria-labelledby={titleId}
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
      <ScrollArea className="modal-scroll">
        <div className="modal-body">
          <div className="modal-heading">
            <h2 id={titleId} className="section-title">{title}</h2>
            <IconButton icon={X} label="关闭" onClick={onClose} disabled={busy} />
          </div>
          {children}
        </div>
      </ScrollArea>
    </dialog>
  );
}
