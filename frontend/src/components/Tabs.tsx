import type { KeyboardEvent } from "react";
import { ActiveIndicator } from "./ActiveIndicator";

export type TabItem<Id extends string = string> = { id: Id; label: string; hint?: string };

/**
 * The project's single tab/segmented control.
 *
 * `group` is used for filtering a list; `tablist` for switching panels. Both
 * share the underline indicator and arrow-key navigation, so pages do not
 * reimplement the behaviour each time.
 */
export function Tabs<Id extends string>({ items, value, onChange, label, role = "group", idPrefix, ariaControls, className }: {
  items: readonly TabItem<Id>[];
  value: Id;
  onChange: (id: Id) => void;
  label: string;
  role?: "group" | "tablist";
  idPrefix?: string;
  ariaControls?: string;
  className?: string;
}) {
  const activeAttribute = role === "tablist" ? "aria-selected" : "aria-pressed";

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLElement>("[data-tab]"));
    const focused = buttons.indexOf(event.target as HTMLElement);
    const index = focused >= 0 ? focused : items.findIndex((item) => item.id === value);
    if (index < 0) return;
    let next = index;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % items.length;
    else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + items.length) % items.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = items.length - 1;
    else return;
    event.preventDefault();
    onChange(items[next].id);
    buttons[next]?.focus();
  }

  return (
    <div className={["theme-tabs", className].filter(Boolean).join(" ")} role={role} aria-label={label} onKeyDown={onKeyDown}>
      {items.map((item) => (
        <button
          key={item.id}
          data-tab
          type="button"
          role={role === "tablist" ? "tab" : undefined}
          id={idPrefix ? `${idPrefix}-${item.id}` : undefined}
          aria-controls={ariaControls}
          {...{ [activeAttribute]: item.id === value }}
          tabIndex={role === "tablist" ? (item.id === value ? 0 : -1) : undefined}
          onClick={() => onChange(item.id)}
        >
          <span data-indicator-label className={item.hint ? "tab-caption" : undefined}>
            {item.label}{item.hint && <small>{item.hint}</small>}
          </span>
        </button>
      ))}
      <ActiveIndicator selection={value} activeSelector={`[${activeAttribute}="true"]`} />
    </div>
  );
}
