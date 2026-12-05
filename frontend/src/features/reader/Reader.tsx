import { memo, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ComponentProps, MouseEvent } from "react";
import { ArrowLeft, Bookmark, BookOpen, BookOpenText, Highlighter, Pause, Play, Settings2, Volume2, X } from "lucide-react";
import { ActionLink, Button, Icon, IconButton, Modal } from "../../components/Controls";
import { AnchoredPopover } from "../../components/AnchoredPopover";
import { ApiError } from "../../lib/api";
import { SimplifyDialog, SimplifiedParagraph } from "./SimplifiedReading";
import type { MirrorAnalysis } from "../../types/readingAnalysis";
import { AnnotatedText } from "../../components/AnnotatedText";
import type { HighlightRange } from "../../components/AnnotatedText";
import { SkipLink } from "../../components/SkipLink";
import { useToast } from "../../components/Toast";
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
import { useWordLookup, WordPopover } from "./WordLookup";
import { useReadingTime } from "./useReadingTime";
import { sentenceSpans } from "../../lib/text";
import {
  loadAnnotations, loadDictionaryWords, loadFavorites, removeFavorite,
  saveAnnotation, saveFavorite, translateSentence,
} from "../../lib/learning";
import type { Annotation, ArticleMark, FavoriteSentence } from "../../lib/learning";

type Panel = "settings" | "favorites";

type SelectionCard = {
  text: string;
  paragraphIndex: number;
  sentenceIndex: number;
  start: number;
  end: number;
  anchor: HTMLElement;
  range: Range;
  canSave: boolean;
};

export function BackLink({ onBack, label = "返回发现" }: {
  onBack: (event: MouseEvent<HTMLAnchorElement>) => void;
  label?: string;
}) {
  return <a className="icon-button" href="/" aria-label={label} title={label} onClick={onBack}><Icon icon={ArrowLeft} size={18} /></a>;
}

export function ReaderState({ error, onBack, onRetry }: {
  error?: "missing" | "network" | "server";
  onBack: (event: MouseEvent<HTMLAnchorElement>) => void;
  onRetry: () => void;
}) {
  return (
    <div className="reader-shell">
      <header className="reader-bar"><div className="reader-bar-inner"><BackLink onBack={onBack} /></div></header>
      <main id="main-content" className="reader-message" aria-busy={!error || undefined} tabIndex={-1}>
        <h1 className="page-title" tabIndex={-1}>
          {error === "missing" ? "找不到这篇文章"
            : error === "server" ? "文章暂时无法载入"
              : error ? "无法载入文章" : "正在载入文章…"}
        </h1>
        {error === "network" && <><p className="muted">请确认本地服务已运行。</p><Button onClick={onRetry}>重试</Button></>}
        {error === "server" && <><p className="muted">服务处理请求时出错，请稍后重试。</p><Button onClick={onRetry}>重试</Button></>}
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

const ReaderParagraphs = memo(function ReaderParagraphs({
  paragraphs, annotations, marks, dictionaryWords, spoken, sentences, simplified,
}: {
  paragraphs: Article["paragraphs"];
  annotations: Annotation[];
  marks: Map<number, ArticleMark[]>;
  dictionaryWords: Set<string>;
  spoken: { paragraph: number; sentence: number } | undefined;
  sentences: string[][];
  simplified: MirrorAnalysis | null;
}) {
  return paragraphs.flatMap(({ position, text }, paragraphIndex) => {
    const ranges: HighlightRange[] = annotations
      .filter((item) => item.paragraph_index === position && item.note)
      .map((item) => {
        const start = text.indexOf(item.note ?? "");
        return { start: Math.max(0, start), end: Math.max(0, start) + (item.note?.length ?? 0), kind: item.kind };
      })
      .filter((item) => item.end > item.start);
    const original = <p key={`original-${position}`} tabIndex={-1} data-paragraph={position} data-speaking={spoken?.paragraph === position || undefined}>
        {spoken?.paragraph === position
          ? sentences[position].map((sentence, index) => index === spoken.sentence
            ? <span key={index} className="spoken-sentence">{sentence}</span>
            : sentence)
          : <AnnotatedText text={text} marks={marks.get(position) ?? []}
              dictionaryWords={dictionaryWords} highlights={ranges} />}
      </p>;
    return simplified ? [original, <SimplifiedParagraph key={`simplified-${position}`} analysis={simplified} index={paragraphIndex} />] : [original];
  });
});

export function Reader({ article, settings, setSettings, onBack, onBookmark, isBookmarking }: {
  article: Article;
  settings: Preferences;
  setSettings: (settings: Preferences) => void;
  onBack: (event: MouseEvent<HTMLAnchorElement>) => void;
  onBookmark: () => void;
  isBookmarking: boolean;
}) {
  const notify = useToast();
  const body = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLElement>(null);
  const progressIndicator = useRef<HTMLProgressElement>(null);
  const panelNode = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [showSimplified, setShowSimplified] = useState(false);
  const [simplified, setSimplified] = useState<MirrorAnalysis | null>(null);
  const [comparisonClosing, setComparisonClosing] = useState(false);
  const comparisonTimer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(comparisonTimer.current), []);
  function hideComparison() {
    if (comparisonClosing) return;
    if (prefersReducedMotion()) { setSimplified(null); return; }
    setComparisonClosing(true);
    comparisonTimer.current = window.setTimeout(() => { setSimplified(null); setComparisonClosing(false); }, 240);
  }
  const [panelClosing, setPanelClosing] = useState(false);
  const activePanel = panelClosing ? null : panel;
  const [mobile, setMobile] = useState(() => window.matchMedia("(max-width: 767px)").matches);
  const progress = useReadingPosition(article.id, article.reading, body, bar, progressIndicator, article.reading_minutes);
  const speech = useReaderSpeech(article.paragraphs, settings.ttsRate, settings.voiceURI);
  const sense = useArticleMarks(article.id);
  const signals = useParagraphSignals(article.uid, body);
  const lookup = useWordLookup(article, { onMarksChanged: sense.refresh, onLookup: signals.reportLookup });
  useReadingTime(article);
  const playing = !!speech.current;

  useEffect(() => {
    if (!speech.current || activePanel) return;
    // "nearest" leaves the page alone while the spoken sentence is visible and
    // only scrolls once reading moves past the viewport. It is skipped while a
    // panel is open so the text does not move behind the controls.
    body.current?.querySelector<HTMLElement>(".spoken-sentence")?.scrollIntoView({
      block: "nearest",
      behavior: prefersReducedMotion() ? "auto" : "smooth",
    });
  }, [speech.current, activePanel]);
  const [dictionaryWords, setDictionaryWords] = useState<Set<string>>(new Set());
  const [annotations, setAnnotations] = useState<Annotation[]>([]);
  const [favorites, setFavorites] = useState<FavoriteSentence[]>([]);
  const [selectMode, setSelectMode] = useState(false);
  const [selection, setSelection] = useState<SelectionCard | null>(null);
  const [translation, setTranslation] = useState<{ text: string; note: string } | null>(null);
  const [translating, setTranslating] = useState(false);
  const translationRequest = useRef(0);

  function closeSelection() {
    translationRequest.current++;
    setSelection(null);
    setTranslation(null);
    setTranslating(false);
  }

  function refreshAnnotations() {
    void loadAnnotations(article.id).then((body) => setAnnotations(body.items)).catch(() => setAnnotations([]));
  }

  function refreshFavorites() {
    void loadFavorites(article.id).then((body) => setFavorites(body.items)).catch(() => setFavorites([]));
  }

  useEffect(() => {
    translationRequest.current++;
    setSelection(null);
    setTranslation(null);
    setTranslating(false);
    void loadDictionaryWords(article.id)
      .then((words) => setDictionaryWords(new Set(words.map((word) => word.toLowerCase()))))
      .catch(() => setDictionaryWords(new Set()));
    refreshAnnotations();
    refreshFavorites();
  }, [article.id, article.uid]);

  function captureSelection() {
    if (!selectMode) return;
    const chosen = window.getSelection();
    const text = chosen?.toString().trim();
    if (!chosen || chosen.rangeCount === 0 || !text) return;
    const range = chosen.getRangeAt(0);
    const paragraph = range.startContainer.parentElement?.closest<HTMLElement>("p[data-paragraph]");
    if (!paragraph || !paragraph.contains(range.endContainer)) return;
    const full = paragraph.textContent ?? "";
    const before = document.createRange();
    before.selectNodeContents(paragraph);
    before.setEnd(range.startContainer, range.startOffset);
    const endRange = document.createRange();
    endRange.selectNodeContents(paragraph);
    endRange.setEnd(range.endContainer, range.endOffset);
    const offset = before.toString().length;
    const endOffset = endRange.toString().length;
    const spans = sentenceSpans(full);
    const sentenceIndex = Math.max(0, spans.findIndex((span) => offset >= span.start && offset < span.end));
    const span = spans[sentenceIndex] ?? { start: 0, end: full.length, text: full };
    translationRequest.current++;
    setTranslating(false);
    lookup.close();
    setTranslation(null);
    setSelection({
      text, paragraphIndex: Number(paragraph.dataset.paragraph), sentenceIndex,
      start: Math.max(0, offset - span.start), end: Math.max(1, endOffset - span.start),
      anchor: paragraph, range: range.cloneRange(), canSave: endOffset <= span.end && text.length <= 1200,
    });
  }

  async function translateSelectionCard() {
    if (!selection || translating) return;
    const request = ++translationRequest.current;
    setTranslating(true);
    try {
      const result = await translateSentence(selection.text);
      if (request === translationRequest.current) setTranslation({ text: result.translation, note: result.note });
    } catch (error) {
      if (request === translationRequest.current) notify(error instanceof ApiError ? error.message : "AI 翻译暂时不可用。", "error");
    } finally {
      if (request === translationRequest.current) setTranslating(false);
    }
  }

  async function saveSelectionCard() {
    if (!selection) return;
    try {
      await saveAnnotation(article.id, {
        paragraph_index: selection.paragraphIndex,
        sentence_index: selection.sentenceIndex,
        start_offset: selection.start,
        end_offset: selection.end,
        kind: "underline",
        note: selection.text,
      });
      await saveFavorite(article.id, {
        paragraph_index: selection.paragraphIndex,
        sentence_index: selection.sentenceIndex,
        text: selection.text,
        translation: translation?.text ?? null,
      });
      refreshAnnotations();
      refreshFavorites();
      closeSelection();
      window.getSelection()?.removeAllRanges();
      notify("已加入收藏句。", "success");
    } catch {
      notify("收藏句未保存，请再试一次。", "error");
    }
  }

  async function dropFavorite(id: number) {
    try {
      await removeFavorite(id);
      refreshFavorites();
      notify("已移出收藏句。", "success");
    } catch {
      notify("移除失败，请再试一次。", "error");
    }
  }

  useEffect(() => {
    if (!speech.error) return;
    notify(speech.error, "error");
    speech.clearError();
  }, [speech.error, notify]);

  useEffect(() => {
    if (progress.saveFailed) notify("阅读进度未保存。", "error", { label: "重试", run: progress.retry });
  }, [progress.saveFailed, notify]);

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
      <header className="reader-bar" ref={bar}>
        <progress className="reading-progress" aria-label="阅读进度" max={1} ref={progressIndicator} />
        <div className="reader-bar-inner">
          <BackLink onBack={onBack} />
          <span className="reader-source">{article.source ?? "我的文章"}</span>
          <div className="reader-actions" role="group" aria-label="阅读工具">
            <ReaderControl icon={Highlighter} label="划词模式" text="划词"
              aria-pressed={selectMode}
              onClick={() => { setSelectMode((value) => !value); closeSelection(); }} />
            <ReaderControl icon={BookOpen} label="收藏句" text="收藏句"
              aria-expanded={activePanel === "favorites"}
              aria-controls={activePanel === "favorites" ? "reader-panel" : undefined}
              onClick={(event) => togglePanel("favorites", event.currentTarget)} />
            <ReaderControl icon={BookOpenText} label="简化阅读" text="简化阅读"
              onClick={() => setShowSimplified(true)} />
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
            aria-label={panel === "settings" ? "阅读设置" : "收藏句"}
            inert={panelClosing} ref={panelNode} key={panel}>
            <div className="reader-panel-header">
              <span>{panel === "settings" ? "阅读设置" : "收藏句"}</span>
              <IconButton icon={X} label="关闭" onClick={() => closePanel()} />
            </div>
            {panel === "settings" ? <ReaderSettings settings={settings} mobile={mobile} onChange={setSettings}
          voiceOptions={speech.voices.map((voice) => ({
            value: voice.voiceURI,
            label: `${voice.name}（${voice.lang}${voice.localService ? "，本地" : "，在线"}）`,
          }))} />
              : favorites.length
                ? <ul className="favorite-list">
                  {favorites.map((item) => <li key={item.id}>
                    <blockquote lang="en">{item.text}</blockquote>
                    {item.translation && <p>{item.translation}</p>}
                    <Button variant="ghost" onClick={() => void dropFavorite(item.id)}>移除</Button>
                  </li>)}
                </ul>
                : <p className="reader-panel-empty">还没有收藏句。打开划词模式，选中一句后加入。</p>}
          </div>
        )}
      </header>

      <main id="main-content" className="reader-main" tabIndex={-1}>
        <article className="reading-article" data-comparison={!!simplified || undefined} style={preferenceStyle(settings)}>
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
          {simplified && <div className="simplified-columns" data-closing={comparisonClosing || undefined}>
            <span>原文</span><div><span>简化英文 <small>AI 生成 · {simplified.target_level}</small></span>
              <Button variant="ghost" onClick={hideComparison} disabled={comparisonClosing}>隐藏对照</Button></div>
          </div>}
          <div id="article-body" ref={body} className="article-body" lang="en" tabIndex={-1}
            onClick={lookup.onClick} onMouseUp={captureSelection}
            data-lookup-active={lookup.target ? "" : undefined} data-select-mode={selectMode || undefined}
            data-comparison={!!simplified || undefined} data-closing={comparisonClosing || undefined}>
            <ReaderParagraphs paragraphs={article.paragraphs} annotations={annotations} marks={sense.byParagraph}
              dictionaryWords={dictionaryWords} spoken={speech.current} sentences={speech.text} simplified={simplified} />
          </div>
          <div className="article-end" aria-hidden="true" />
        </article>

        {progress.timeHint !== null && !playing && !panel && (
          <p className="reading-time-hint">剩余约 {progress.timeHint} 分钟</p>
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
      {selection && <AnchoredPopover anchor={selection.anchor} range={selection.range} dismissOnAnchorClick
        topBoundary={bar} layoutRoot={body} id="selection-card" title="选中文本" onClose={closeSelection}>
        <blockquote lang="en">{selection.text}</blockquote>
        {translation && <><p>{translation.text}</p><small>{translation.note}</small></>}
        <div className="selection-actions">
          <Button variant="ghost" busy={translating} disabled={translating} onClick={() => void translateSelectionCard()}>AI 翻译</Button>
          <Button variant="primary" disabled={!selection.canSave} onClick={() => void saveSelectionCard()}>加入收藏句</Button>
        </div>
        {!selection.canSave && <small>收藏时请选择同一句内、不超过 1200 字的文字。</small>}
      </AnchoredPopover>}
      <WordPopover lookup={lookup} onClose={lookup.close} marks={sense.bySense} topBoundary={bar} layoutRoot={body}
        onMarksChanged={sense.refresh} onExplain={signals.reportExplanation} />
      {showSimplified && <Modal title="简化阅读" compact onClose={() => setShowSimplified(false)}>
          <SimplifyDialog title={article.title} text={article.paragraphs.map((paragraph) => paragraph.text).join("\n\n")}
            onResult={(result) => { setSimplified(result); setShowSimplified(false); }} />
      </Modal>}
    </div>
  );
}
