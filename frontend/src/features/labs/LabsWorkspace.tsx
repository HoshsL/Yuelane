import { useEffect, useState } from "react";
import { Brand } from "../../components/Brand";
import { SiteFooter } from "../../components/SiteFooter";
import { SkipLink } from "../../components/SkipLink";
import { Tabs } from "../../components/Tabs";
import { IndependenceIndex } from "./IndependenceIndex";
import { MirrorRead } from "./MirrorRead";
import { Perspective } from "./Perspective";
import { SyntaxLab } from "./SyntaxLab";

const TABS = [
  {
    id: "syntax",
    label: "SyntaxLab",
    hint: "长难句",
    title: "长难句解构 · 阅澜",
    Content: SyntaxLab,
  },
  {
    id: "mirror",
    label: "MirrorRead",
    hint: "双层文章",
    title: "双层文章 · 阅澜",
    Content: MirrorRead,
  },
  {
    id: "perspective",
    label: "Perspective",
    hint: "多视角",
    title: "多视角阅读 · 阅澜",
    Content: Perspective,
  },
  {
    id: "independence",
    label: "Independence",
    hint: "独立指数",
    title: "独立阅读指数 · 阅澜",
    Content: IndependenceIndex,
  },
] as const;

type TabId = (typeof TABS)[number]["id"];

function tabFromHash(): TabId | undefined {
  return TABS.find((tab) => "#" + tab.id === window.location.hash)?.id;
}

export function LabsWorkspace({ embedded = false }: { embedded?: boolean }) {
  const [active, setActive] = useState<TabId>(() => tabFromHash() ?? "syntax");
  const { Content, title } = TABS.find((tab) => tab.id === active) ?? TABS[0];

  useEffect(() => {
    function onHashChange() {
      const tab = tabFromHash();
      if (tab || !window.location.hash) setActive(tab ?? "syntax");
    }
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    if (!embedded) document.title = title;
  }, [title, embedded]);

  const panel = <div id="lab-content" role="tabpanel" aria-labelledby={`lab-tab-${active}`} tabIndex={0}>
    <Content />
  </div>;

  return (
    <div className="labs-workspace" data-embedded={embedded || undefined}>
      <div className="workspace-shell">
        {!embedded && <SkipLink />}
        <header className="workspace-header">
          {!embedded && <Brand href="/" label="返回阅澜阅读" />}
          <Tabs className="lab-tool-tabs" items={TABS} value={active} label="学习工具"
            role="tablist" idPrefix="lab-tab" ariaControls="lab-content" onChange={(tab) => {
              setActive(tab);
              if (tabFromHash() !== tab) window.location.hash = tab;
            }} />
        </header>
        {embedded ? panel : <main id="main-content" tabIndex={-1}>
          <h1 tabIndex={-1} className="sr-only">学习实验室</h1>
          {panel}
        </main>}
        {!embedded && <SiteFooter />}
      </div>
    </div>
  );
}
