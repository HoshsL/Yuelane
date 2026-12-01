const STORAGE_KEY = "yuelane.user";
export const USER_CHANGED = "yuelane:user-changed";

export function currentUserId(): number {
  const value = Number(localStorage.getItem(STORAGE_KEY));
  return Number.isSafeInteger(value) && value > 0 ? value : 1;
}

export function setCurrentUserId(id: number): void {
  localStorage.setItem(STORAGE_KEY, String(id));
  window.dispatchEvent(new Event(USER_CHANGED));
}

export function userHeaders(): Record<string, string> {
  return { "X-Yuelane-User": String(currentUserId()) };
}
