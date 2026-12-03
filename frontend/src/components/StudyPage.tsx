import type { PropsWithChildren, ReactNode } from "react";
import { ActionLink } from "./Controls";

export function StudyPage({ title, eyebrow, children, aside }: PropsWithChildren<{
  title: string; eyebrow?: string; aside?: ReactNode;
}>) {
  return <main id="main-content" className="library-content page-content study-page" tabIndex={-1}>
    <header className="study-page-heading">
      <div className="study-page-title">
        {eyebrow && <span className="section-eyebrow">{eyebrow}</span>}
        <h1 className="page-title" tabIndex={-1}>{title}</h1>
      </div>
      {aside && <div className="study-toolbar">{aside}</div>}
    </header>
    {children}
  </main>;
}

export function StudyEmpty({ children, href = "/", action = "去发现文章" }: PropsWithChildren<{ href?: string; action?: string }>) {
  return <div className="section-empty study-empty"><p>{children}</p><ActionLink href={href}>{action}</ActionLink></div>;
}

export function StudyLoading() { return <p className="section-empty study-empty" role="status">正在载入…</p>; }
