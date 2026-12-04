import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { Check, ChevronDown } from "lucide-react";
import { Icon, SearchInput, SurfaceButton } from "./Controls";
import { ScrollArea } from "./ScrollArea";

export type ComboboxOption = { value: string; label: string };

/** Searchable select with project-styled trigger and option panel. */
export function Combobox({ options, value, onChange, placeholder = "请选择…", label, className }: {
  options: ComboboxOption[];
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  label: string;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const listId = useId();
  const selected = options.find((option) => option.value === value);

  const matches = useMemo(() => {
    const term = query.trim().toLowerCase();
    return term ? options.filter((option) => option.label.toLowerCase().includes(term)) : options;
  }, [options, query]);

  useEffect(() => setActive(0), [query]);

  useEffect(() => {
    if (!open) return;
    function dismiss(event: PointerEvent) {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  function choose(option: ComboboxOption) {
    onChange(option.value);
    setOpen(false);
    setQuery("");
    trigger.current?.focus({ preventScroll: true });
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (!open) {
      if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        setOpen(true);
      }
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      setOpen(false);
      trigger.current?.focus({ preventScroll: true });
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((index) => Math.min(index + 1, matches.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => Math.max(index - 1, 0));
    } else if (event.key === "Enter" && matches[active]) {
      event.preventDefault();
      choose(matches[active]);
    }
  }

  return <div className={["combobox", className].filter(Boolean).join(" ")} ref={root} onKeyDown={onKeyDown}>
    <SurfaceButton ref={trigger} className="combobox-trigger" data-placeholder={!selected || undefined}
      aria-haspopup="listbox" aria-expanded={open} aria-controls={open ? listId : undefined}
      onClick={() => setOpen((value) => !value)}>
      <span>{selected?.label ?? placeholder}</span><Icon icon={ChevronDown} />
    </SurfaceButton>
    {open && <div className="combobox-panel">
      <SearchInput withIcon autoFocus aria-label={`搜索${label}`} placeholder={`搜索${label}…`}
        value={query} onChange={(event) => setQuery(event.target.value)} />
      <ScrollArea className="combobox-options" role="listbox" aria-label={label} id={listId}>
        {matches.length ? matches.map((option, index) => <button key={option.value} type="button"
          role="option" aria-selected={option.value === value} className="combobox-option"
          data-active={index === active || undefined} onMouseEnter={() => setActive(index)}
          onClick={() => choose(option)}>
          <span>{option.label}</span>{option.value === value && <Icon icon={Check} />}
        </button>) : <p className="list-message" role="status">没有匹配项。</p>}
      </ScrollArea>
    </div>}
  </div>;
}
