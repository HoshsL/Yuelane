import { useEffect, useLayoutEffect, useState } from "react";

const key = "yuelane.appearance";
const query = "(prefers-color-scheme: dark)";
const modes = ["light", "dark", "system"] as const;
export type Appearance = (typeof modes)[number];

function parseMode(value: string | null | undefined): Appearance {
  return value === "light" || value === "dark" ? value : "system";
}

export function useAppearance() {
  const [mode, setMode] = useState(() => parseMode(document.documentElement.dataset.appearance));
  const [darkSystem, setDarkSystem] = useState(() => window.matchMedia(query).matches);
  const resolved = mode === "system" ? (darkSystem ? "dark" : "light") : mode;
  const next = modes[(modes.indexOf(mode) + 1) % modes.length];

  useEffect(() => {
    const media = window.matchMedia(query);
    const change = (event: MediaQueryListEvent) => setDarkSystem(event.matches);
    const storage = (event: StorageEvent) => {
      if (event.key === key || event.key === null) setMode(parseMode(event.newValue));
    };
    media.addEventListener("change", change);
    window.addEventListener("storage", storage);
    setDarkSystem(media.matches);
    return () => {
      media.removeEventListener("change", change);
      window.removeEventListener("storage", storage);
    };
  }, []);

  useLayoutEffect(() => {
    document.documentElement.dataset.appearance = mode;
    document.documentElement.dataset.theme = resolved;
  }, [mode, resolved]);

  function cycle() {
    setMode(next);
    try { localStorage.setItem(key, next); } catch { /* The preference still applies in this tab. */ }
  }

  return { mode, next, resolved, cycle };
}

export type AppearanceControls = ReturnType<typeof useAppearance>;
