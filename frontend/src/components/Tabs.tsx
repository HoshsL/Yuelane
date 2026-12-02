import type { KeyboardEvent } from "react";
import { ActiveIndicator } from "./ActiveIndicator";

export type TabItem = { id: string; label: string };

/**
 * The project's single tab/segmented control.
 *
 * `group` is used for filtering a list; `tablist` for switching panels. Both
 * share the underline indicator and arrow-key navigation, so pages do not
 * reimplement the behaviour each time.
 */
export function Tabs({ items, value, onChange, label, role = "group", idPrefix, ariaControls }: {
  items: readonly TabItem[];
  value: string;
  onChange: (id: string) => void;
  label: string;
  role?: "group" | "tablist";
  idPrefix?: string;
  ariaControls?: string;
}) {
  const activeAttribute = role === "tablist" ? "aria-selected" : "aria-pressed";

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const index = items.findIndex((item) => item.id === value);
    let next = index;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % items.length;
    else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + items.length) % items.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = items.length - 1;
    else return;
    event.preventDefault();
    onChange(items[next].id);
    (event.currentTarget.querySelectorAll<HTMLElement>("[data-tab]")[next])?.focus();
  }

  return (
    <div className="theme-tabs" role={role} aria-label={label} onKeyDown={onKeyDown}>
      {items.map((item, index) => (
        <button
          key={item.id}
          data-tab
          type="button"
          role={role === "tablist" ? "tab" : undefined}
          id={idPrefix ? `${idPrefix}-${index}` : undefined}
          aria-controls={ariaControls}
          {...{ [activeAttribute]: item.id === value }}
          tabIndex={role === "tablist" ? (item.id === value ? 0 : -1) : undefined}
          onClick={() => onChange(item.id)}
        >
          <span data-indicator-label>{item.label}</span>
        </button>
      ))}
      <ActiveIndicator selection={value} activeSelector={`[${activeAttribute}="true"]`} />
    </div>
  );
}
