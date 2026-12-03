import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ComponentProps, MouseEvent } from "react";
import { ArrowLeft, Bookmark, List, Pause, Play, Settings2, Volume2, X } from "lucide-react";
import { ActionLink, Button, Icon, IconButton } from "../../components/Controls";
import { SkipLink } from "../../components/SkipLink";
import { TOPICS } from "../../lib/articles";
import type { Article } from "../../lib/articles";
import { titleLanguage } from "../../lib/articleTitle";
import { prefersReducedMotion, waitForExit } from "../../lib/motion";
import { useReadingPosition } from "./readingPosition";
import { useReaderSpeech } from "./readerSpeech";
import { preferenceStyle, RateSelect, ReaderSettings } from "./ReaderSettings";
import type { Preferences } from "./ReaderSettings";
import { useArticleMarks } from "./useArticleMarks";
import { useParagraphSignals } from "./useParagraphSignals";
import { SenseText } from "./SenseText";
import { useWordLookup, WordPopover } from "./WordLookup";
import { useReadingTime } from "./useReadingTime";

type Panel = "contents" | "settings";

export function BackLink({ onBack, label = "返回发现" }: {
  onBack: (event: MouseEvent<HTMLAnchorElement>) => void;
  label?: string;
}) {
  return <a className="icon-button" href="/" aria-label={label} title={label} onClick={onBack}><Icon icon={ArrowLeft} size={18} /></a>;
}

export function ReaderState({ error, onBack, onRetry }: {
  error?: "missing" | "network";
  onBack: (event: MouseEvent<HTMLAnchorElement>) => void;
  onRetry: () => void;
}) {
  return (
    <div className="reader-shell">
      <header className="reader-bar"><div className="reader-bar-inner"><BackLink onBack={onBack} /></div></header>
      <main id="main-content" className="reader-message" aria-busy={!error || undefined} tabIndex={-1}>
        <h1 className="page-title" tabIndex={-1}>
          {error === "missing" ? "找不到这篇文章" : error ? "无法载入文章" : "正在载入文章…"}
        </h1>
        {error === "network" && <><p className="muted">请确认本地服务已运行。</p><Button onClick={onRetry}>重试</Button></>}
        {error === "missing" && <ActionLink href="/">去发现文章</ActionLink>}
      </main>
    </div>
  );
}

function ReaderControl({ text, icon, ...props }: ComponentProps<typeof IconButton> & { text: string }) {
  return (
    <IconButton className="reader-control" icon={icon} label={props.label} id={props.id}
      data-reader-popover-trigger={props["aria-expanded"] !== undefined ? "" : undefined}
      onClick={props.onClick} disabled={props.disabled} aria-disabled={props["aria-disabled"]}
      aria-pressed={props["aria-pressed"]} aria-controls={props["aria-controls"]} aria-expanded={props["aria-expanded"]}>
      <span>{text}</span>
    </IconButton>
  );
}

export function Reader({ article, settings, setSettings, onBack, onBookmark, isBookmarking, bookmarkError }: {
  article: Article;
  settings: Preferences;
  setSettings: (settings: Preferences) => void;
  onBack: (event: MouseEvent<HTMLAnchorElement>) => void;
  onBookmark: () => void;
  isBookmarking: boolean;
  bookmarkError: string;
}) {
  const body = useRef<HTMLDivElement>(null);
  const panelNode = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [panelClosing, setPanelClosing] = useState(false);
  const activePanel = panelClosing ? null : panel;
  const [mobile, setMobile] = useState(() => window.matchMedia("(max-width: 767px)").matches);
  const progress = useReadingPosition(article.id, article.reading, body);
  const speech = useReaderSpeech(article.paragraphs, settings.ttsRate);
  const sense = useArticleMarks(article.id);
  const signals = useParagraphSignals(article.uid, body);
  const lookup = useWordLookup(article, { onMarksChanged: sense.refresh, onLookup: signals.reportLookup });
  const signalByParagraph = new Map(signals.signals.map((signal) => [signal.paragraph_index, signal]));
  const hardest = [...signals.signals].filter((signal) => signal.difficulty_signal > 0.15)
    .sort((a, b) => b.difficulty_signal - a.difficulty_signal).slice(0, 3);
  useReadingTime(article);
  const playing = !!speech.current;

  useEffect(() => {
    const media = window.matchMedia("(max-width: 767px)");
    const update = () => setMobile(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);

  useLayoutEffect(() => {
    if (activePanel) panelNode.current?.querySelector<HTMLElement>("button:not([disabled]), select")?.focus({ preventScroll: true });
  }, [activePanel]);

  function closePanel(restore = true) {
    if (restore && opener.current?.isConnected) opener.current.focus({ preventScroll: true });
    const node = panelNode.current;
    const exit = waitForExit(node);
    if (!exit) {
      setPanel(null);
      return;
    }
    setPanelClosing(true);
    void exit.then(() => {
      if (panelNode.current !== node || !node?.hasAttribute("data-exiting")) return;
      setPanel(null);
      setPanelClosing(false);
    });
  }

  function openPanel(next: Panel, target: HTMLElement | null) {
    panelNode.current?.removeAttribute("data-exiting");
    setPanelClosing(false);
    opener.current = target;
    setPanel(next);
  }

  useEffect(() => {
    if (!activePanel) return;
    const outside = (event: PointerEvent) => {
      const target = event.target;
      if (target instanceof Element && !panelNode.current?.contains(target) && !target.closest("[data-reader-popover-trigger]")) {
        closePanel(false);
      }
    };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [activePanel]);

  function scrollToParagraph(index: number) {
    const paragraph = body.current?.querySelectorAll<HTMLParagraphElement>("[data-paragraph]")[index];
    if (!paragraph) return;
    paragraph.scrollIntoView({ block: "start", behavior: prefersReducedMotion() ? "instant" : "smooth" });
    paragraph.focus({ preventScroll: true });
  }

  useEffect(() => {
    function keydown(event: KeyboardEvent) {
      if (event.isComposing || event.defaultPrevented) return;
      if (event.key === "Escape" && activePanel) {
        event.preventDefault();
        closePanel();
        return;
      }
      if (event.key === "," && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        openPanel("settings", document.getElementById("reader-settings-trigger"));
        return;
      }
      const target = event.target;
      if (activePanel || event.altKey || event.ctrlKey || event.metaKey
          || (target instanceof HTMLElement && target.closest("input, textarea, select, [contenteditable]"))) return;
      const key = event.key.toLowerCase();
      if (key !== "j" && key !== "k") return;
      event.preventDefault();
      const focused = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.paragraph : undefined;
      const index = focused === undefined ? progress.position.current.paragraph_index : Number(focused);
      const active = index + (key === "j" ? 1 : -1);
      scrollToParagraph(Math.max(0, Math.min(article.paragraphs.length - 1, active)));
    }
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [activePanel, article.paragraphs.length, progress.position]);

  function togglePanel(next: Panel, target: HTMLElement) {
    if (activePanel === next) {
      closePanel();
      return;
    }
    openPanel(next, target);
  }

  return (
    <div className="reader-shell" data-reading-theme={settings.theme} data-theme={settings.theme === "system" ? undefined : "light"}
      data-playing={playing || undefined}>
      <SkipLink target="article-body" label="跳到正文" />
      <header className="reader-bar">
        <progress className="reading-progress" aria-label="阅读进度" max={1} value={progress.fraction} />
        <div className="reader-bar-inner">
          <BackLink onBack={onBack} />
          <span className="reader-source">{article.source ?? "我的文章"}</span>
          <div className="reader-actions" role="group" aria-label="阅读工具">
            <ReaderControl icon={List} label="目录" text="目录"
              aria-expanded={activePanel === "contents"} aria-controls={activePanel === "contents" ? "reader-panel" : undefined}
              onClick={(event) => togglePanel("contents", event.currentTarget)} />
            <ReaderControl icon={Volume2} label={playing ? "停止朗读" : "朗读"} text="朗读"
              id="reader-speech-trigger"
              aria-pressed={playing} disabled={!speech.supported}
              onClick={() => playing ? speech.stop() : speech.play(progress.position.current.paragraph_index)} />
            <ReaderControl icon={Settings2} label="阅读设置" text="设置"
              id="reader-settings-trigger" aria-expanded={activePanel === "settings"}
              aria-controls={activePanel === "settings" ? "reader-panel" : undefined}
              onClick={(event) => togglePanel("settings", event.currentTarget)} />
            <ReaderControl icon={Bookmark} label={article.reading.bookmarked ? "取消收藏" : "收藏"} text="收藏"
              aria-pressed={article.reading.bookmarked} aria-disabled={isBookmarking || undefined}
              onClick={onBookmark} />
          </div>
        </div>
        {panel && (
          <div className="reader-panel" id="reader-panel" role="dialog"
            aria-label={panel === "settings" ? "阅读设置" : "目录"} inert={panelClosing} ref={panelNode} key={panel}>
            <div className="reader-panel-header">
              <span>{panel === "settings" ? "阅读设置" : "目录"}</span>
              <IconButton icon={X} label="关闭" onClick={() => closePanel()} />
            </div>
            {panel === "settings" ? <ReaderSettings settings={settings} mobile={mobile} onChange={setSettings} />
              : (
                <ol className="toc-list">
                  {article.paragraphs.map(({ position, text }) => {
                    const signal = signalByParagraph.get(position);
                    return (
                      <li key={position}>
                        <button type="button" onClick={() => { closePanel(false); scrollToParagraph(position); }}>
                          <span>第 {position + 1} 段</span>
                          <span className="toc-text" lang="en">{text}</span>
                          {signal && signal.difficulty_signal > 0 && (
                            <span className="toc-signal" aria-label={`困难度 ${Math.round(signal.difficulty_signal * 100)}`}
                              data-level={Math.round(signal.difficulty_signal * 100) > 55 ? "high" : Math.round(signal.difficulty_signal * 100) > 25 ? "mid" : "low"}>
                              <i style={{ width: `${Math.round(signal.difficulty_signal * 100)}%` }} />
                            </span>
                          )}
                        </button>
                      </li>
                    );
                  })}
                </ol>
              )}
          </div>
        )}
      </header>
      {(speech.error || bookmarkError || progress.saveFailed) && (
        <div className="reader-status" role="status">
          <span>{speech.error || bookmarkError || "阅读进度未保存。"}</span>
          {speech.error && <IconButton icon={X} label="关闭朗读提示" onClick={speech.clearError} />}
          {!speech.error && !bookmarkError && <Button variant="ghost" onClick={progress.retry}>重试</Button>}
        </div>
      )}

      <main id="main-content" className="reader-main" tabIndex={-1}>
        <article className="reading-article" style={preferenceStyle(settings)}>
          <header className="article-heading">
            <p className="editorial-kicker">{TOPICS[article.topic]}</p>
            <h1 className="reader-title" lang={titleLanguage(article.title)} tabIndex={-1}>{article.title}</h1>
            {article.intro && <p className="reader-intro" lang="en">{article.intro}</p>}
            <p className="article-meta">
              {article.author && <><span>{article.author}</span><span aria-hidden="true">·</span></>}
              {article.source && <><span>{article.source}</span><span aria-hidden="true">·</span></>}
              <span>约 {article.reading_minutes} 分钟</span>
            </p>
          </header>
          <div id="article-body" ref={body} className="article-body" lang="en" tabIndex={-1}
            onClick={lookup.onClick} data-lookup-active={lookup.target ? "" : undefined}>
            {article.paragraphs.map(({ position, text }) => (
              <p key={position} tabIndex={-1} data-paragraph={position}>
                {speech.current?.paragraph === position
                  ? speech.text[position].map((sentence, index) => index === speech.current?.sentence
                    ? <span key={index} className="spoken-sentence">{sentence}</span>
                    : sentence)
                  : <SenseText text={text} marks={sense.byParagraph.get(position) ?? []} />}
              </p>
            ))}
          </div>
          <div className="article-end" aria-hidden="true" />
          {hardest.length > 0 && (
            <section className="tide-summary" aria-labelledby="tide-heading">
              <h2 className="section-title" id="tide-heading">阅读潮汐</h2>
              <p className="tide-note">按停留时长与查词次数估算的段落困难度，不是理解成绩。</p>
              <ol className="tide-list">
                {hardest.map((signal) => (
                  <li key={signal.paragraph_index}>
                    <span className="tide-index">第 {signal.paragraph_index + 1} 段</span>
                    <span className="tide-bar" aria-hidden="true"><i data-level={signal.difficulty_signal > 0.55 ? "high" : "mid"}
                      style={{ width: `${Math.round(signal.difficulty_signal * 100)}%` }} /></span>
                    <span className="tide-evidence">
                      查词 {signal.lookups} 次 · 停留 {Math.round(signal.dwell_seconds)} 秒
                      {signal.top_senses.length > 0 && <> · {signal.top_senses.slice(0, 2).map((sense) => sense.lemma).join("、")}</>}
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          )}
        </article>

        {progress.timeHint && !playing && !panel && (
          <p className="reading-time-hint">剩余约 {Math.max(1, Math.ceil(article.reading_minutes * (1 - progress.fraction)))} 分钟</p>
        )}
        <div className="speech-bar" role="group" aria-label="朗读控制" data-open={playing || undefined} inert={!playing}>
          <IconButton icon={speech.paused ? Play : Pause} label={speech.paused ? "继续朗读" : "暂停朗读"}
            aria-pressed={speech.paused} onClick={speech.togglePause} />
          <p lang="en" title={speech.latestText}>{speech.latestText}</p>
          <RateSelect rate={settings.ttsRate} setRate={(ttsRate) => setSettings({ ...settings, ttsRate })} />
          <IconButton icon={X} label="停止朗读" onClick={() => {
            document.getElementById("reader-speech-trigger")?.focus({ preventScroll: true });
            speech.stop();
          }} />
        </div>
      </main>
      <WordPopover lookup={lookup} onClose={lookup.close} marks={sense.bySense}
        onMarksChanged={sense.refresh} onExplain={signals.reportExplanation} />
    </div>
  );
}
