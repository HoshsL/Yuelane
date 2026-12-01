import type { PropsWithChildren, ReactNode } from "react";
import { ActionLink } from "../../components/Controls";

export function StudyPage({ title, children, aside }: PropsWithChildren<{
  title: string; aside?: ReactNode;
}>) {
  return <main id="main-content" className="library-content page-content study-page" tabIndex={-1}>
    <h1 className="sr-only" tabIndex={-1}>{title}</h1>
    {aside && <div className="study-toolbar">{aside}</div>}
    {children}
  </main>;
}

export function StudyEmpty({ children, href = "/", action = "去发现文章" }: PropsWithChildren<{ href?: string; action?: string }>) {
  return <div className="section-empty study-empty"><p>{children}</p><ActionLink href={href}>{action}</ActionLink></div>;
}

export function StudyLoading() { return <p className="section-empty study-empty" role="status">正在载入…</p>; }
