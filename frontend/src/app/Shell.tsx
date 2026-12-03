import type { PropsWithChildren } from "react";
import { FlaskConical, Menu, Monitor, Moon, Sun } from "lucide-react";
import { ActiveIndicator } from "../components/ActiveIndicator";
import { Brand } from "../components/Brand";
import { SiteFooter } from "../components/SiteFooter";
import { SkipLink } from "../components/SkipLink";
import { IconLink } from "../components/Controls";
import { ActionLink, IconButton, Modal } from "../components/Controls";
import { MastheadSearch } from "../features/library/MastheadSearch";
import { sections } from "./navigation";
import type { AppearanceControls } from "./appearance";

const appearances = {
  light: { icon: Sun, label: "浅色" },
  dark: { icon: Moon, label: "深色" },
  system: { icon: Monitor, label: "跟随系统" },
};

export function Masthead({ path, onMenu, appearance }: { path: string; onMenu: () => void; appearance: AppearanceControls }) {
  return (
    <header className="masthead">
      <div className="masthead-inner shell-width">
        <Brand href="/" label="阅澜 Yuelane · 发现" />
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
          <IconLink icon={FlaskConical} label="学习实验室" href="/labs" />
          <IconButton className="theme-trigger" icon={appearances[appearance.mode].icon} iconSize={20}
            label={"当前：" + appearances[appearance.mode].label + "，切换到" + appearances[appearance.next].label}
            onClick={appearance.cycle} />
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

export function SectionPage() {
  return (
    <main id="main-content" className="library-content page-content" tabIndex={-1}>
      <div className="page-heading"><h1 className="page-title" tabIndex={-1}>找不到页面</h1></div>
      <div className="section-empty">
        <ActionLink href="/">去发现文章</ActionLink>
      </div>
    </main>
  );
}

export function LibraryShell({ path, onMenu, appearance, children }: PropsWithChildren<{
  path: string;
  onMenu: () => void;
  appearance: AppearanceControls;
}>) {
  return (
    <div className="site-shell">
      <SkipLink />
      <Masthead path={path} onMenu={onMenu} appearance={appearance} />
      {children}
      <SiteFooter />
    </div>
  );
}
