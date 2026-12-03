import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { PropsWithChildren } from "react";
import { createPortal } from "react-dom";
import { CircleCheck, Info, TriangleAlert, X } from "lucide-react";
import { Button, Icon, IconButton } from "./Controls";
import { NotifyContext } from "./toastContext";
import type { ToastAction, ToastTone } from "./toastContext";
export { useToast } from "./toastContext";

type Message = { text: string; tone: ToastTone; action?: ToastAction };
const icons = { info: Info, success: CircleCheck, error: TriangleAlert };

export function ToastProvider({ children }: PropsWithChildren) {
  const [message, setMessage] = useState<Message | null>(null);
  const notify = useCallback((text: string | null, tone: ToastTone = "info", action?: ToastAction) =>
    setMessage(text ? { text, tone, action } : null), []);
  const close = useCallback(() => setMessage(null), []);
  return <NotifyContext value={notify}>
    {children}
    {message && <Toast message={message} onClose={close} />}
  </NotifyContext>;
}

function currentHost() {
  return Array.from(document.querySelectorAll("dialog[open]")).at(-1) ?? document.body;
}

function Toast({ message, onClose }: { message: Message; onClose: () => void }) {
  const [host, setHost] = useState(currentHost);
  const [hover, setHover] = useState(false);
  const [focused, setFocused] = useState(false);
  const layer = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const updateHost = () => setHost(currentHost());
    updateHost();
    const observer = new MutationObserver(updateHost);
    observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["open"] });
    return () => observer.disconnect();
  }, []);

  useLayoutEffect(() => {
    const node = layer.current;
    node?.showPopover?.();
    return () => node?.hidePopover?.();
  }, [host]);

  useEffect(() => {
    if (hover || focused) return;
    const timeout = window.setTimeout(onClose, 3500);
    return () => window.clearTimeout(timeout);
  }, [message, onClose, hover, focused]);

  return createPortal(
    <div ref={layer} className="app-toast" data-tone={message.tone} popover="manual"
      onPointerEnter={() => setHover(true)} onPointerLeave={() => setHover(false)}
      onFocus={() => setFocused(true)} onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false);
      }}>
      <Icon icon={icons[message.tone]} size={20} />
      <div>
        <p role={message.tone === "error" ? "alert" : "status"} aria-atomic="true">{message.text}</p>
        {message.action && <Button className="toast-action" variant="ghost"
          onClick={() => { onClose(); message.action?.run(); }}>{message.action.label}</Button>}
      </div>
      <IconButton icon={X} label="关闭提示" onClick={onClose} />
    </div>,
    host,
  );
}
