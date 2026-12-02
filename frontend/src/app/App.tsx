import { useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { flushSync } from "react-dom";
import { Discovery } from "../features/library/Discovery";
import { useLibrary } from "../features/library/useDiscovery";
import { useReport } from "../features/learning/useReport";
import { Reports } from "../features/learning/Reports";
import { Review, ReviewSession } from "../features/learning/Review";
import { Vocabulary } from "../features/learning/Vocabulary";
import { ImportDialog } from "../features/library/LibraryDialogs";
import { LabsWorkspace } from "../features/labs/LabsWorkspace";
import { Reader, ReaderState } from "../features/reader/Reader";
import { readPreferences, savePreferences } from "../features/reader/ReaderSettings";
import type { Preferences } from "../features/reader/ReaderSettings";
import { ApiError, articleHref, loadArticle, setBookmark } from "../lib/articles";
import type { Article, ArticleSummary } from "../lib/articles";
import { waitForExit } from "../lib/motion";
import { LibraryShell, MobileMenu, SectionPage } from "./Shell";
import { useAppearance } from "./appearance";
import { readerId, sections, useNavigation } from "./navigation";
import { UserPage } from "../features/user/UserPage";
import { Onboarding } from "../features/user/Onboarding";
import { Welcome } from "../features/user/Welcome";
import { listProfiles, readMe } from "../lib/users";
import type { Me } from "../lib/users";

function plainClick(event: MouseEvent) {
  return !event.defaultPrevented && event.button === 0 && !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey);
}

const articleError = (reason: unknown) => reason instanceof ApiError && reason.status === 404 ? "missing" : "network";

export function App() {
  const appearance = useAppearance();
  const [dialog, setDialog] = useState<"menu" | "import" | null>(null);
  const [settings, setSettings] = useState(readPreferences);
  const [revision, setRevision] = useState(0);
  const [retry, setRetry] = useState(0);
  const [readError, setReadError] = useState<{ id: number; kind: "missing" | "network" }>();
  const [isBookmarking, setIsBookmarking] = useState(false);
  const [bookmarkError, setBookmarkError] = useState("");
  const [me, setMe] = useState<Me | null>(null);
  const [meLoaded, setMeLoaded] = useState(false);
  const [needsWelcome, setNeedsWelcome] = useState(false);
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
    let live = true;
    // A fresh install has no profiles at all. Do not call readMe in that case:
    // the welcome page owns the first write, and every other endpoint needs a
    // profile before it can answer.
    listProfiles()
      .then((people) => {
        if (!live) return;
        if (!people.length) {
          setNeedsWelcome(true);
          setMeLoaded(true);
          return;
        }
        return readMe()
          .then((value) => { if (live) setMe(value); })
          .finally(() => { if (live) setMeLoaded(true); });
      })
      .catch(() => { if (live) { setMe(null); setMeLoaded(true); } });
    return () => { live = false; };
  }, []);

  const navigation = useNavigation({
    onLeave: () => {
      cancelPending();
      setBookmarkError("");
      return dismissDialog();
    },
    canAnimate: (path) => {
      const id = readerId(path);
      return !id || opened.current.has(id);
    },
  });
  const id = readerId(navigation.path);
  const report = useReport(navigation.path === "/reports");
  const library = useLibrary(navigation.path === "/", revision);
  const article = id ? opened.current.get(id) : undefined;
  const readingError = readError?.id === id ? readError?.kind : undefined;

  useEffect(() => {
    if (!id || article || readingError) return;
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
  }, [id, article, readingError, retry]);

  useEffect(() => {
    const title = navigation.path === "/labs"
      ? "学习实验室"
      : article?.title ?? (id ? "阅读" : navigation.path === "/review/session" ? "复习会话"
        : sections.find(({ href }) => href === navigation.path)?.label);
    document.title = navigation.path === "/" ? "阅澜 Yuelane" : (title ?? "找不到页面") + " · 阅澜";
    const reader = document.querySelector(".reader-shell[data-reading-theme]");
    const color = getComputedStyle(reader ?? document.documentElement)
      .getPropertyValue(reader ? "--yl-reader-bg" : "--yl-surface-canvas").trim();
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", color);
  }, [article, id, navigation.path, settings.theme, appearance.resolved]);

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
    setBookmarkError("");
    try {
      const reading = await setBookmark(chosen.id, !chosen.reading.bookmarked);
      const cached = opened.current.get(chosen.id);
      if (cached) opened.current.set(chosen.id, { ...cached, reading });
      setRevision((count) => count + 1);
    } catch {
      setBookmarkError("收藏状态未保存，请再试一次。");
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
    setNeedsWelcome(false);
    setMeLoaded(false);
    readMe()
      .then(setMe)
      .catch(() => setMe(null))
      .finally(() => setMeLoaded(true));
  }

  const pages = {
    "/": <Discovery library={library} onImport={() => setDialog("import")} onBookmark={bookmark}
      isBookmarking={isBookmarking} bookmarkError={bookmarkError} />,
    "/vocabulary": <Vocabulary active={navigation.path === "/vocabulary"} />,
    "/review": <Review active={navigation.path === "/review"} />,
    "/reports": <Reports data={report.data} loading={report.loading} theme={appearance.resolved} />,
    "/user": <UserPage />,
  };
  const section = pages[navigation.path as keyof typeof pages] ?? <SectionPage />;

  if (needsWelcome) return <Welcome onDone={afterWelcome} />;

  return (<>
    {meLoaded && me && !me.profile.onboarded_at && <Onboarding me={me} onDone={setMe} />}
    <div onClick={follow} id="route-view">
      {navigation.path === "/labs" ? <LabsWorkspace /> : id ? article
        ? <Reader key={id} article={article} settings={settings} setSettings={updateSettings} onBack={back}
            onBookmark={() => void bookmark(article)} isBookmarking={isBookmarking} bookmarkError={bookmarkError} />
        : <ReaderState onBack={back} error={readingError} onRetry={() => { setReadError(undefined); setRetry((count) => count + 1); }} />
        : navigation.path === "/review/session" ? <ReviewSession active={navigation.path === "/review/session"} />
          : <LibraryShell path={navigation.path} appearance={appearance} onMenu={() => setDialog("menu")}>{section}</LibraryShell>}
      {dialog === "menu" && <MobileMenu path={navigation.path} close={closeDialog} />}
      {dialog === "import" && <ImportDialog onClose={closeDialog} onImport={afterImport} />}
    </div>
  </>);
}