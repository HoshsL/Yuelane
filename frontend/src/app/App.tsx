import { useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { flushSync } from "react-dom";
import { Button } from "../components/Controls";
import { useToast } from "../components/Toast";
import { AdminPage } from "../features/account/AdminPage";
import { LoginPage } from "../features/account/LoginPage";
import { Discovery } from "../features/library/Discovery";
import { useLibrary } from "../features/library/useDiscovery";
import { useReport } from "../features/learning/useReport";
import { Reports } from "../features/learning/Reports";
import { Review, ReviewSession } from "../features/learning/Review";
import { Vocabulary } from "../features/learning/Vocabulary";
import { ImportDialog } from "../features/library/LibraryDialogs";
import { Reader, ReaderState } from "../features/reader/Reader";
import { Practice } from "../features/practice/Practice";
import { TrainingPage } from "../features/training/TrainingPage";
import { readPreferences, savePreferences } from "../features/reader/ReaderSettings";
import type { Preferences } from "../features/reader/ReaderSettings";
import { ApiError, articleHref, loadArticle, setBookmark } from "../lib/articles";
import type { Article, ArticleSummary } from "../lib/articles";
import { prefersReducedMotion, waitForExit } from "../lib/motion";
import { LibraryShell, MobileMenu, SectionPage } from "./Shell";
import { useAppearance } from "./appearance";
import { readerId, sections, useNavigation } from "./navigation";
import { UserPage } from "../features/user/UserPage";
import { Welcome } from "../features/user/Welcome";
import { listProfiles } from "../lib/users";
import type { Profile } from "../lib/users";
import { currentUserId, setCurrentUserId } from "../lib/currentUser";
import { loadDeployment } from "../lib/accounts";
import type { Deployment } from "../lib/accounts";
import { SESSION_EXPIRED } from "../lib/api";

function plainClick(event: MouseEvent) {
  return !event.defaultPrevented && event.button === 0 && !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey);
}

function articleError(reason: unknown): "missing" | "server" | "network" {
  if (!(reason instanceof ApiError)) return "network";
  if (reason.status === 404) return "missing";
  if (reason.status >= 500) return "server";
  return "network";
}

type LocalEntry = { profile: Profile; deployment: Deployment };

export function App() {
  const notify = useToast();
  const [entry, setEntry] = useState<LocalEntry>();
  const [arriving, setArriving] = useState(false);
  const surface = useRef<HTMLDivElement>(null);
  const switching = useRef(false);

  async function depart(animate: boolean) {
    const node = surface.current;
    if (node && animate) {
      node.inert = true;
      node.dataset.departing = "";
      const motion = node.getAnimations().find((animation) =>
        "animationName" in animation && animation.animationName === "profile-departure");
      await motion?.finished.catch(() => {});
    }
  }

  async function settle(animate: boolean) {
    const node = surface.current;
    if (node?.isConnected && animate) {
      const motion = node.getAnimations({ subtree: true }).find((animation) =>
        "animationName" in animation && animation.animationName === "profile-arrival");
      await motion?.finished.catch(() => {});
    }
    if (surface.current?.isConnected) setArriving(false);
  }

  async function switchProfile(next: LocalEntry) {
    if (switching.current || next.profile.id === currentUserId()) return;
    switching.current = true;
    notify(null);
    const animate = !prefersReducedMotion();
    try {
      await depart(animate);
      flushSync(() => {
        setArriving(animate);
        setCurrentUserId(next.profile.id);
        setEntry(next);
      });
      window.scrollTo(0, 0);
    } finally {
      const node = surface.current;
      if (node) {
        node.inert = false;
        delete node.dataset.departing;
      }
      switching.current = false;
      node?.querySelector<HTMLElement>("#main-content h1")?.focus({ preventScroll: true });
    }
    void settle(animate);
  }

  async function exhaustProfiles() {
    if (switching.current) return;
    switching.current = true;
    notify(null);
    const animate = !prefersReducedMotion();
    try {
      await depart(animate);
      // Keep the arrival flag: the welcome screen mounts asynchronously after
      // the bootstrap reload, so the arrival animation must still be armed.
      flushSync(() => {
        setArriving(animate);
        setEntry(undefined);
      });
      window.scrollTo(0, 0);
    } finally {
      const node = surface.current;
      if (node) {
        node.inert = false;
        delete node.dataset.departing;
      }
      switching.current = false;
    }
  }

  return <div className="profile-surface"
    data-arrival={arriving || entry && !entry.profile.onboarded_at || undefined} ref={surface}>
    <ProfileApp key={entry?.profile.id ?? "initial"} entry={entry} onSwitch={(next) => void switchProfile(next)}
      onExhausted={() => void exhaustProfiles()} />
  </div>;
}

function ProfileApp({ entry, onSwitch, onExhausted }: {
  entry?: LocalEntry;
  onSwitch: (next: LocalEntry) => void;
  onExhausted: () => void;
}) {
  const notify = useToast();
  const appearance = useAppearance();
  const [dialog, setDialog] = useState<"menu" | "import" | null>(null);
  const [settings, setSettings] = useState(readPreferences);
  const [revision, setRevision] = useState(0);
  const [retry, setRetry] = useState(0);
  const [readError, setReadError] = useState<{ id: number; kind: "missing" | "network" | "server" }>();
  const [isBookmarking, setIsBookmarking] = useState(false);
  const [welcome, setWelcome] = useState<Profile | "first" | null>(
    entry && !entry.profile.onboarded_at ? entry.profile : null,
  );
  const [ready, setReady] = useState(Boolean(entry));
  const [deployment, setDeployment] = useState<Deployment | null>(entry?.deployment ?? null);
  const [bootstrapError, setBootstrapError] = useState(false);
  const [bootstrapAttempt, setBootstrapAttempt] = useState(0);
  const bookmarking = useRef(false);
  const opened = useRef(new Map<number, Article>());
  const pending = useRef<AbortController | null>(null);
  const closingDialog = useRef<Promise<void> | undefined>(undefined);
  const currentDialog = useRef(dialog);
  currentDialog.current = dialog;

  function cancelPending() {
    pending.current?.abort();
    pending.current = null;
  }

  function dismissDialog() {
    if (closingDialog.current || !currentDialog.current) return closingDialog.current;
    const exit = waitForExit(document.querySelector<HTMLDialogElement>("#route-view .modal[open]"));
    const finish = () => {
      closingDialog.current = undefined;
      flushSync(() => setDialog(null));
    };
    if (!exit) {
      finish();
      return;
    }
    closingDialog.current = exit.then(finish);
    return closingDialog.current;
  }

  function closeDialog() {
    cancelPending();
    void dismissDialog();
  }

  useEffect(() => {
    if (entry) return;
    let live = true;
    loadDeployment()
      .then(async (mode) => {
        if (!live) return;
        setDeployment(mode);
        if (mode.authentication_required) {
          setReady(mode.authenticated);
          return;
        }
        const people = await listProfiles();
        if (!live) return;
        if (!people.length) {
          setWelcome("first");
          setReady(true);
          return;
        }
        const chosen = people.find((profile) => profile.id === currentUserId()) ?? people[0];
        if (chosen.id !== currentUserId()) setCurrentUserId(chosen.id);
        if (!chosen.onboarded_at) setWelcome(chosen);
        setReady(true);
      })
      .catch(() => { if (live) setBootstrapError(true); });
    return () => { live = false; };
  }, [bootstrapAttempt, entry]);

  useEffect(() => {
    function onSessionExpired() {
      opened.current.clear();
      pending.current?.abort();
      setDialog(null);
      setReady(false);
      setDeployment((mode) => mode?.authentication_required
        ? { ...mode, authenticated: false, can_administer: false, account: null }
        : mode);
    }
    window.addEventListener(SESSION_EXPIRED, onSessionExpired);
    return () => window.removeEventListener(SESSION_EXPIRED, onSessionExpired);
  }, []);

  const navigation = useNavigation({
    onLeave: () => {
      cancelPending();
      return dismissDialog();
    },
    canAnimate: (path) => {
      const id = readerId(path);
      return !id || opened.current.has(id);
    },
  });
  useEffect(() => () => pending.current?.abort(), []);

  const id = readerId(navigation.path);
  const canLoad = ready && !welcome;
  const report = useReport(canLoad && navigation.path === "/reports");
  const library = useLibrary(canLoad && (navigation.path === "/" || navigation.path === "/user"), revision);
  const article = id ? opened.current.get(id) : undefined;
  const readingError = readError?.id === id ? readError?.kind : undefined;

  useEffect(() => {
    if (!canLoad || !id || article || readingError) return;
    const controller = new AbortController();
    loadArticle(id, controller.signal).then((loaded) => {
      if (controller.signal.aborted) return;
      const focusedHeading = document.activeElement === document.querySelector("#main-content h1");
      opened.current.set(id, loaded);
      flushSync(() => setRetry((count) => count + 1));
      if (focusedHeading) document.querySelector<HTMLElement>("#main-content h1")?.focus({ preventScroll: true });
    }).catch((error) => {
      if (!controller.signal.aborted) setReadError({ id, kind: articleError(error) });
    });
    return () => controller.abort();
  }, [canLoad, id, article, readingError, retry]);

  useEffect(() => {
    const extraTitles: Record<string, string> = { "/practice": "阅读练习", "/training": "训练", "/admin": "账户管理" };
    const title = extraTitles[navigation.path]
      ? extraTitles[navigation.path]
      : article?.title ?? (id ? "阅读" : navigation.path === "/review/session" ? "复习会话"
        : navigation.path.startsWith("/training/session") ? "训练会话"
          : sections.find(({ href }) => href === navigation.path)?.label);
    document.title = welcome ? "初始调查 · 阅澜"
      : navigation.path === "/" ? "阅澜 Yuelane" : (title ?? "找不到页面") + " · 阅澜";
    const reader = document.querySelector(".reader-shell[data-reading-theme]");
    const color = getComputedStyle(reader ?? document.documentElement)
      .getPropertyValue(reader ? "--yl-reader-bg" : "--yl-surface-canvas").trim();
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", color);
  }, [article, id, navigation.path, settings.theme, appearance.resolved, welcome]);

  function updateSettings(next: Preferences) {
    setSettings(next);
    savePreferences(next);
  }

  async function openArticle(articleId: number) {
    cancelPending();
    setReadError(undefined);
    if (opened.current.has(articleId)) {
      navigation.navigate(articleHref(articleId));
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    const timeout = window.setTimeout(() => {
      if (!controller.signal.aborted) navigation.navigate(articleHref(articleId));
    }, 320);
    try {
      const loaded = await loadArticle(articleId, controller.signal);
      if (controller.signal.aborted) return;
      opened.current.set(articleId, loaded);
      navigation.navigate(articleHref(articleId));
    } catch (error) {
      if (controller.signal.aborted) return;
      setReadError({ id: articleId, kind: articleError(error) });
      navigation.navigate(articleHref(articleId));
    } finally {
      window.clearTimeout(timeout);
      if (pending.current === controller) pending.current = null;
    }
  }

  function follow(event: MouseEvent<HTMLDivElement>) {
    if (!plainClick(event) || !(event.target instanceof Element)) return;
    const anchor = event.target.closest("a[href]");
    if (!(anchor instanceof HTMLAnchorElement) || anchor.origin !== location.origin
        || anchor.hash || anchor.search || anchor.target || anchor.hasAttribute("download")) return;
    event.preventDefault();
    if (anchor.pathname === navigation.path) {
      closeDialog();
      navigation.navigate(anchor.pathname);
      return;
    }
    const to = readerId(anchor.pathname);
    if (to) void openArticle(to);
    else navigation.navigate(anchor.pathname);
  }

  function back(event: MouseEvent<HTMLAnchorElement>) {
    if (!plainClick(event)) return;
    event.preventDefault();
    navigation.back();
  }

  async function bookmark(chosen: ArticleSummary) {
    if (bookmarking.current) return;
    bookmarking.current = true;
    setIsBookmarking(true);
    try {
      const reading = await setBookmark(chosen.id, !chosen.reading.bookmarked);
      const cached = opened.current.get(chosen.id);
      if (cached) opened.current.set(chosen.id, { ...cached, reading });
      setRevision((count) => count + 1);
      notify(reading.bookmarked ? "已加入收藏。" : "已取消收藏。", "success");
    } catch {
      notify("收藏状态未保存，请再试一次。", "error");
    } finally {
      bookmarking.current = false;
      setIsBookmarking(false);
    }
  }

  function afterImport(imported: Article) {
    opened.current.set(imported.id, imported);
    setRevision((count) => count + 1);
    navigation.navigate(articleHref(imported.id));
  }

  function afterWelcome() {
    setWelcome(null);
    if (navigation.path !== "/") navigation.navigate("/");
    setReady(true);
  }

  const pages = {
    "/": <Discovery library={library} onImport={() => setDialog("import")} onBookmark={bookmark}
      isBookmarking={isBookmarking} />,
    "/vocabulary": <Vocabulary active={navigation.path === "/vocabulary"} />,
    "/review": <Review active={navigation.path === "/review"} />,
    "/training": <TrainingPage />,
    "/practice": <Practice />,
    "/reports": <Reports data={report.data} loading={report.loading} theme={appearance.resolved} />,
    "/user": <UserPage deployment={deployment} library={library} onImport={() => setDialog("import")}
      onSwitch={(profile) => {
        if (deployment && !deployment.authentication_required) onSwitch({ profile, deployment });
      }} onExhausted={onExhausted} />,
    "/admin": deployment?.administration_enabled && deployment.can_administer && deployment.account
      ? <AdminPage currentId={deployment.account.user_id} />
      : <SectionPage />,
  };
  const section = pages[navigation.path as keyof typeof pages] ?? <SectionPage />;

  if (bootstrapError) return <main id="main-content" className="account-entry">
    <h1 className="page-title">阅澜暂时无法打开</h1>
    <p role="alert">应用状态未能载入。确认服务已启动后再试。</p>
    <Button variant="primary" onClick={() => {
      setBootstrapError(false);
      setBootstrapAttempt((value) => value + 1);
    }}>重新载入</Button>
  </main>;
  if (deployment?.authentication_required && !deployment.authenticated) return <LoginPage />;
  if (welcome) return <Welcome profile={welcome === "first" ? undefined : welcome} onDone={afterWelcome} />;
  if (!ready) return <div className="app-boot" role="status"><span className="sr-only">正在打开阅澜…</span></div>;

  return (
    <div onClick={follow} id="route-view">
      {id ? article
        ? <Reader key={id} article={article} settings={settings} setSettings={updateSettings} onBack={back}
            onBookmark={() => void bookmark(article)} isBookmarking={isBookmarking} />
        : <ReaderState onBack={back} error={readingError} onRetry={() => { setReadError(undefined); setRetry((count) => count + 1); }} />
        : /^\/training\/session\/(reading|transfer|retention)$/.test(navigation.path)
          ? <Practice key={navigation.path} sessionKind={navigation.path.split("/").at(-1) as "reading" | "transfer" | "retention"} />
        : (navigation.path === "/review/session" || navigation.path === "/training/session")
          ? <ReviewSession active />
          : <LibraryShell path={navigation.path} appearance={appearance} onMenu={() => setDialog("menu")}>{section}</LibraryShell>}
      {dialog === "menu" && <MobileMenu path={navigation.path} close={closeDialog} />}
      {dialog === "import" && <ImportDialog onClose={closeDialog} onImport={afterImport} />}
    </div>
  );
}
