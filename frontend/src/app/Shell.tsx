import { useEffect, useState } from "react";
import type { MouseEvent, PropsWithChildren } from "react";
import { BookOpen, ChartNoAxesColumn, Menu, Search, TimerReset } from "lucide-react";
import logo from "../../../design-system/logo.svg";
import { ActionLink, Button, Icon, IconButton, Modal } from "../components/Controls";
import { BackLink } from "../features/reader/Reader";
import { sections } from "./navigation";

export function Masthead({ path, onSearch, onMenu }: { path: string; onSearch: () => void; onMenu: () => void }) {
  const [compact, setCompact] = useState(() => window.scrollY > 64);
  useEffect(() => {
    const onScroll = () => setCompact(window.scrollY > 64);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const mac = /Mac|iPhone|iPad/.test(navigator.platform);
  return (
    <div className="masthead-slot">
      <header className="masthead" data-compact={compact || undefined}>
        <div className="masthead-inner shell-width">
          <a className="brand" href="/" aria-label="阅澜 Yuelane · 发现">
            <img width={36} height={36} src={logo} alt="" />
            <span>阅澜</span>
          </a>
          <nav className="desktop-nav" aria-label="主导航">
            {sections.map(({ href, label }) => (
              <a key={href} href={href} aria-current={path === href ? "page" : undefined}>{label}</a>
            ))}
          </nav>
          <div className="masthead-actions">
            <Button className="desktop-search" variant="ghost" onClick={onSearch} aria-keyshortcuts="Control+K Meta+K">
              <Icon icon={Search} size={18} /><span>搜索</span><kbd aria-hidden="true">{mac ? "⌘ K" : "Ctrl K"}</kbd>
            </Button>
            <IconButton className="mobile-search" icon={Search} label="搜索文章" onClick={onSearch} />
            <IconButton className="menu-trigger" icon={Menu} iconSize={20} label="打开菜单"
              aria-haspopup="dialog" onClick={onMenu} />
          </div>
        </div>
      </header>
    </div>
  );
}

export function MobileMenu({ path, close }: { path: string; close: () => void }) {
  return (
    <Modal title="菜单" onClose={close} sheet>
      <nav className="mobile-nav" aria-label="主导航">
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

export function SectionPage({ path, onBack }: {
  path: string;
  onBack: (event: MouseEvent<HTMLAnchorElement>) => void;
}) {
  const section = empty[path as keyof typeof empty];
  return (
    <>
      {path === "/review" && <header className="focus-bar">
        <div className="shell-width"><BackLink onBack={onBack} label="退出复习" /><span>复习</span></div>
      </header>}
      <main id="main-content" className="library-content page-content" tabIndex={-1}>
        <div className="page-heading"><h1 className="page-title" tabIndex={-1}>{section?.title ?? "找不到页面"}</h1></div>
        <div className="section-empty">
          {section && <Icon icon={section.icon} size={24} />}
          {section && <p>{section.heading}。</p>}
          <ActionLink href="/">去发现文章</ActionLink>
        </div>
      </main>
    </>
  );
}

export function LibraryShell({ path, onSearch, onMenu, children }: PropsWithChildren<{
  path: string;
  onSearch: () => void;
  onMenu: () => void;
}>) {
  return (
    <div className="site-shell">
      <a className="skip-link" href="#main-content">跳到主要内容</a>
      <Masthead path={path} onSearch={onSearch} onMenu={onMenu} />
      {children}
      <Footer />
    </div>
  );
}
