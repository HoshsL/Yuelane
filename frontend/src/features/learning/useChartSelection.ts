import { useState } from "react";
import type { FocusEvent, KeyboardEvent, PointerEvent } from "react";

export function useChartSelection<Key extends string | number>() {
  const [hovered, setHovered] = useState<Key>();
  const [focused, setFocused] = useState<Key>();
  const [selected, setSelected] = useState<Key>();

  function pointerEvents(key: Key) {
    return {
      onPointerEnter: (event: PointerEvent) => {
        if (event.pointerType !== "touch") setHovered(key);
      },
      onPointerLeave: () => setHovered((current) => current === key ? undefined : current),
      onClick: () => setSelected((current) => current === key ? undefined : key),
    };
  }

  function buttonEvents(key: Key) {
    return {
      ...pointerEvents(key),
      onFocus: (event: FocusEvent<HTMLButtonElement>) => {
        if (event.currentTarget.matches(":focus-visible")) setFocused(key);
      },
      onBlur: () => setFocused(undefined),
      "aria-pressed": selected === key,
    };
  }

  function clearOnEscape(event: KeyboardEvent) {
    if (event.key !== "Escape") return;
    setHovered(undefined);
    setFocused(undefined);
    setSelected(undefined);
  }

  return { active: hovered ?? focused ?? selected, pointerEvents, buttonEvents, clearOnEscape };
}
