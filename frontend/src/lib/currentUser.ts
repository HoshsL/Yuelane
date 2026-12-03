const STORAGE_KEY = "yuelane.user";

export function currentUserId(): number {
  const value = Number(localStorage.getItem(STORAGE_KEY));
  return Number.isSafeInteger(value) && value > 0 ? value : 1;
}

export function setCurrentUserId(id: number): void {
  localStorage.setItem(STORAGE_KEY, String(id));
}

export function userHeaders(): Record<string, string> {
  return { "X-Yuelane-User": String(currentUserId()) };
}
