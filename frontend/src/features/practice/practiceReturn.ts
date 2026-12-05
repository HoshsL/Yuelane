import type { PracticeKind } from "../../lib/practice";

type Origin = { path: "/training" | "/practice"; kind: PracticeKind };
const ORIGIN = "yuelane-practice-origin";
const RETURN = "yuelane-practice-return";

function read(key: string): Origin | null {
  try {
    const item = JSON.parse(sessionStorage.getItem(key) ?? "null") as Origin | null;
    return item && (item.path === "/training" || item.path === "/practice") &&
      (item.kind === "reading" || item.kind === "transfer" || item.kind === "retention") ? item : null;
  } catch { return null; }
}
export function rememberPracticeOrigin(kind: PracticeKind) {
  const path = location.pathname === "/practice" ? "/practice" : "/training";
  try { sessionStorage.setItem(ORIGIN, JSON.stringify({ path, kind })); } catch { /* Storage is optional. */ }
}
export function practiceOrigin(kind: PracticeKind): Origin {
  const stored = read(ORIGIN);
  return stored?.kind === kind ? stored : { path: "/training", kind };
}
export function markPracticeReturn(origin: Origin) {
  try { sessionStorage.setItem(RETURN, JSON.stringify(origin)); } catch { /* Storage is optional. */ }
}
export function returnedPractice(): Origin | null { return read(RETURN); }
export function clearPracticeReturn() {
  try { sessionStorage.removeItem(RETURN); } catch { /* Storage is optional. */ }
}
