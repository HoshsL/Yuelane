import { X } from "lucide-react";
import { useRef } from "react";
import type { KeyboardEventHandler, ReactNode, RefObject } from "react";
import { IconLink } from "../../components/Controls";

export function TrainingSessionFrame({ title, progress, total, children, onKeyDown, exitRef, progressLabel = "已完成训练", exitHref = "/training", onExit }: {
  title: string; progress: number; total: number; children: ReactNode;
  onKeyDown?: KeyboardEventHandler<HTMLDivElement>; exitRef?: RefObject<HTMLAnchorElement | null>;
  progressLabel?: string;
  exitHref?: string; onExit?: () => void;
}) {
  const localExit = useRef<HTMLAnchorElement>(null);
  const exit = exitRef ?? localExit;
  return <div className="review-session" onKeyDown={(event) => {
    if (onKeyDown) onKeyDown(event);
    else if (event.key === "Escape" && !event.nativeEvent.isComposing) { event.preventDefault(); exit.current?.click(); }
  }}>
    <header className="review-session-bar"><div className="shell-width">
      <IconLink href={exitHref} icon={X} label="退出训练" ref={exit} onClick={onExit} />
      {total > 0 && <div className="review-progress">
        <progress className="study-progress" value={progress} max={Math.max(total, 1)} aria-label={progressLabel} />
        <span aria-live="polite">{progress} / {total}</span>
      </div>}
    </div></header>
    <main id="main-content" className="review-session-main" tabIndex={-1}>
      <h1 className="sr-only" tabIndex={-1}>{title}</h1>{children}
    </main>
  </div>;
}
