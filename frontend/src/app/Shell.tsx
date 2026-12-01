import type { PropsWithChildren } from "react";
import { BookOpen, ChartNoAxesColumn, FlaskConical, Menu, TimerReset } from "lucide-react";
import logo from "../../../design-system/logo.svg";
import { ActiveIndicator } from "../components/ActiveIndicator";
import { ActionLink, Icon, IconButton, Modal } from "../components/Controls";
import { MastheadSearch } from "../features/library/MastheadSearch";
import { sections } from "./navigation";

export function Masthead({ path, onMenu }: { path: string; onMenu: () => void }) {
  return (
    <header className="masthead">
      <div className="masthead-inner shell-width">
        <a className="brand" href="/" aria-label="阅澜 Yuelane · 发现">
          <img width={36} height={36} src={logo} alt="" />
          <span>阅澜</span>
        </a>
        <nav className="desktop-nav" aria-label="主导航">
          {sections.map(({ href, label }) => (
            <a key={href} href={href} aria-current={path === href ? "page" : undefined}>
              <span data-indicator-label>{label}</span>
            </a>
          ))}
          <ActiveIndicator selection={path} activeSelector='[aria-current="page"]' />
        </nav>
        <div className="masthead-actions">
          <MastheadSearch key={path} />
          <a className="icon-button" href="/labs" aria-label="学习实验室" title="学习实验室">
            <Icon icon={FlaskConical} size={18} />
          </a>
          <IconButton className="menu-trigger" icon={Menu} iconSize={20} label="打开菜单"
            aria-haspopup="dialog" onClick={onMenu} />
        </div>
      </div>
    </header>
  );
}

export function MobileMenu({ path, close }: { path: string; close: () => void }) {
  return (
    <Modal title="菜单" onClose={close} sheet>
      <nav className="mobile-nav" aria-label="主导航">
        <a href="/labs">
          <span>学习实验室</span><small>长难句、双层文章、多视角与独立指数</small>
        </a>
        {sections.map(({ href, label, description }) => (
          <a key={href} href={href} aria-current={path === href ? "page" : undefined}>
            <span>{label}</span><small>{description}</small>
          </a>
        ))}
      </nav>
    </Modal>
  );
}

export function Footer() {
  return (
    <footer className="footer"><div className="shell-width library-content">
      <span>阅澜</span><span lang="en">Read beyond the words.</span>
    </div></footer>
  );
}

const empty = {
  "/vocabulary": { title: "生词本", heading: "生词本尚未开放", icon: BookOpen },
  "/review": { title: "复习", heading: "复习尚未开放", icon: TimerReset },
  "/reports": { title: "学习报告", heading: "学习报告尚未开放", icon: ChartNoAxesColumn },
} as const;

export function SectionPage({ path }: { path: string }) {
  const section = empty[path as keyof typeof empty];
  return (
    <main id="main-content" className="library-content page-content" tabIndex={-1}>
      <div className="page-heading"><h1 className="page-title" tabIndex={-1}>{section?.title ?? "找不到页面"}</h1></div>
      <div className="section-empty">
        {section && <Icon icon={section.icon} size={24} />}
        {section && <p>{section.heading}。</p>}
        <ActionLink href="/">去发现文章</ActionLink>
      </div>
    </main>
  );
}

export function LibraryShell({ path, onMenu, children }: PropsWithChildren<{
  path: string;
  onMenu: () => void;
}>) {
  return (
    <div className="site-shell">
      <a className="skip-link" href="#main-content">跳到主要内容</a>
      <Masthead path={path} onMenu={onMenu} />
      {children}
      <Footer />
    </div>
  );
}
