import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import logo from "../../../../design-system/logo.svg";
import { IndependenceIndex } from "../independence/IndependenceIndex";
import { MirrorRead } from "../mirror/MirrorRead";
import { Perspective } from "../perspective/Perspective";
import { SyntaxLab } from "../syntax/SyntaxLab";

const TABS = [
  {
    id: "syntax",
    label: "SyntaxLab",
    sublabel: "长难句",
    title: "长难句解构 · 阅澜",
  },
  {
    id: "mirror",
    label: "MirrorRead",
    sublabel: "双层文章",
    title: "双层文章 · 阅澜",
  },
  {
    id: "perspective",
    label: "Perspective",
    sublabel: "多视角",
    title: "多视角阅读 · 阅澜",
  },
  {
    id: "independence",
    label: "Independence",
    sublabel: "独立指数",
    title: "独立阅读指数 · 阅澜",
  },
] as const;

type TabId = (typeof TABS)[number]["id"];

function tabFromHash(): TabId {
  const candidate = window.location.hash.replace("#", "") as TabId;
  return TABS.some((tab) => tab.id === candidate) ? candidate : "syntax";
}

export function LabsWorkspace() {
  const [active, setActive] = useState<TabId>(tabFromHash);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const onHashChange = () => setActive(tabFromHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    const tab = TABS.find((item) => item.id === active) ?? TABS[0];
    document.title = tab.title;
    window.location.hash = active;
    headingRef.current?.focus();
  }, [active]);

  const handleTabKeyDown = (
    event: KeyboardEvent<HTMLButtonElement>,
    index: number,
  ) => {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") {
      nextIndex = (index + 1) % TABS.length;
    } else if (event.key === "ArrowLeft") {
      nextIndex = (index - 1 + TABS.length) % TABS.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = TABS.length - 1;
    }
    if (nextIndex === null) {
      return;
    }
    event.preventDefault();
    setActive(TABS[nextIndex].id);
    const buttons = event.currentTarget.parentElement?.querySelectorAll("button");
    buttons?.[nextIndex]?.focus();
  };

  return (
    <div className="labs-workspace">
      <div className="workspace-shell">
      <a className="skip-link" href="#main-content">跳到功能内容</a>
      <header className="workspace-header">
        <a className="brand-link" href="/" aria-label="返回阅澜阅读">
          <img src={logo} alt="" />
          <span>阅澜</span>
        </a>
        <nav aria-label="学习功能">
          <div className="tab-list" role="tablist" aria-label="四个阅读学习工具">
            {TABS.map((tab, index) => (
              <button
                key={tab.id}
                id={`tab-${tab.id}`}
                type="button"
                role="tab"
                aria-selected={active === tab.id}
                aria-controls="lab-content"
                tabIndex={active === tab.id ? 0 : -1}
                className={active === tab.id ? "is-active" : ""}
                onClick={() => setActive(tab.id)}
                onKeyDown={(event) => handleTabKeyDown(event, index)}
              >
                <span>{tab.label}</span>
                <small>{tab.sublabel}</small>
              </button>
            ))}
          </div>
        </nav>
        <span className="local-status">
          <i aria-hidden="true" />
          本地优先
        </span>
      </header>

      <main
        id="main-content"
        role="tabpanel"
        aria-labelledby={`tab-${active}`}
        tabIndex={-1}
      >
        <h1 ref={headingRef} tabIndex={-1} className="sr-only">
          {TABS.find((tab) => tab.id === active)?.title}
        </h1>
        {active === "syntax" ? <SyntaxLab /> : null}
        {active === "mirror" ? <MirrorRead /> : null}
        {active === "perspective" ? <Perspective /> : null}
        {active === "independence" ? <IndependenceIndex /> : null}
      </main>

      <footer className="workspace-footer">
        <span>阅澜 Yuelane</span>
        <span lang="en">Read beyond the words.</span>
        <span>学习数据默认留在本地 SQLite</span>
      </footer>
      </div>
    </div>
  );
}
