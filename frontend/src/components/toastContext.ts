import { createContext, use } from "react";

export type ToastTone = "info" | "success" | "error";
export type ToastAction = { label: string; run: () => void };
export const NotifyContext = createContext<(text: string | null, tone?: ToastTone, action?: ToastAction) => void>(() => {});

export function useToast() {
  return use(NotifyContext);
}
