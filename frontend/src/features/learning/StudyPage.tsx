import type { PropsWithChildren, ReactNode } from "react";
import { ActionLink } from "../../components/Controls";

export function StudyPage({ title, children, aside, description }: PropsWithChildren<{
  title: string; aside?: ReactNode; description?: string;
}>) {
  return <main id="main-content" className="library-content page-content study-page" tabIndex={-1}>
    <header className="page-heading study-heading">
      <div><h1 className="page-title" tabIndex={-1}>{title}</h1>
        {description && <p className="muted">{description}</p>}
      </div>
      {aside}
    </header>
    {children}
  </main>;
}

export function StudyEmpty({ children, href = "/", action = "去发现文章" }: PropsWithChildren<{ href?: string; action?: string }>) {
  return <div className="section-empty study-empty"><p>{children}</p><ActionLink href={href}>{action}</ActionLink></div>;
}

export function StudyLoading() { return <p className="section-empty study-empty" role="status">正在载入…</p>; }
