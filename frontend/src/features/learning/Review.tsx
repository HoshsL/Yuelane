import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowRight, X } from "lucide-react";
import { ActionLink, Button, Icon } from "../../components/Controls";
import { ApiError } from "../../lib/api";
import { gradeCard, loadEchoCandidates, loadForecast, loadReviewQueue, recordEchoAttempt } from "../../lib/learning";
import type { EchoCandidate, ReviewCard } from "../../lib/learning";
import { prefersReducedMotion } from "../../lib/motion";
import { StudyEmpty, StudyLoading, StudyPage } from "./StudyPage";
import { Pronounce, WordContext } from "./WordText";
import { ReviewForecast } from "./ReviewForecast";

const ratings = ["忘记", "困难", "记得", "简单"] as const;
const RATING_OFFSET = 1;

type Queue = {
  cards: ReviewCard[];
  due: number;
  total: number;
  forecast: number[];
  echo: Map<number, EchoCandidate>;
};

function useReviewQueue(active: boolean) {
  const [queue, setQueue] = useState<Queue | null>(null);
  const [loading, setLoading] = useState(active);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!active) return;
    let live = true;
    setLoading(true);
    Promise.all([loadReviewQueue(), loadForecast()])
      .then(async ([cards, forecast]) => {
        const echo = await findEchoes(cards.items);
        if (!live) return;
        setQueue({
          cards: cards.items,
          due: cards.due_total,
          total: cards.total_cards,
          forecast: forecast.days,
          echo,
        });
        setError("");
      })
      .catch((reason: unknown) => {
        if (!live) return;
        setError(reason instanceof ApiError ? reason.message : "复习数据未能载入。");
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => { live = false; };
  }, [active]);

  return { queue, loading, error };
}

/**
 * Ask for one unfamiliar sentence per due sense.
 *
 * The index cannot tell which sentence the word was learned from — the card
 * only keeps the sentence as text — so the sentence that matches the card's own
 * context is dropped here. A word with no genuinely new sentence keeps its
 * original context and is simply not treated as a re-encounter.
 *
 * The whole thing is an enhancement: if the corpus has nothing, or the request
 * fails, the card still works.
 */
async function findEchoes(cards: ReviewCard[]): Promise<Map<number, EchoCandidate>> {
  const ids = [...new Set(cards.map((card) => card.word_sense_id))];
  if (!ids.length) return new Map();
  const origin = new Map(cards.map((card) => [card.word_sense_id, (card.context ?? "").trim()]));
  try {
    const batch = await loadEchoCandidates(ids, 3);
    const found: (readonly [number, EchoCandidate])[] = [];
    for (const item of batch.items) {
      const fresh = item.candidates.find((candidate) => candidate.text.trim() !== origin.get(item.word_sense_id));
      if (fresh) found.push([item.word_sense_id, fresh] as const);
    }
    return new Map(found);
  } catch {
    return new Map();
  }
}

export function Review({ active }: { active: boolean }) {
  const { queue, loading, error } = useReviewQueue(active);

  if (!active || (loading && !queue)) return <StudyPage title="复习"><StudyLoading /></StudyPage>;
  if (error) return <StudyPage title="复习">
    <StudyEmpty href="/">复习数据暂时不可用。请确认本地服务已启动。</StudyEmpty>
  </StudyPage>;

  const due = queue?.due ?? 0;
  return <StudyPage title="复习">
    <section className="review-entry" aria-labelledby="review-plan">
      <h2 className="review-entry-label" id="review-plan">今日待复习</h2>
      {queue ? <>
        <p className="review-entry-count"><strong>{due}</strong><span>个词<br />{due ? "等你回顾" : "今天已完成"}</span></p>
        {due > 0 ? <ActionLink href="/review/session">开始复习<Icon icon={ArrowRight} /></ActionLink>
          : <ActionLink href="/vocabulary" variant="secondary">查看生词本</ActionLink>}
      </> : <><p className="review-entry-unavailable">暂无可用的复习数据。</p>
        <ActionLink href="/vocabulary" variant="secondary">查看生词本</ActionLink></>}
    </section>
    <ReviewForecast forecast={queue?.forecast} due={due} />
  </StudyPage>;
}

export function ReviewSession({ active }: { active: boolean }) {
  const { queue, loading, error } = useReviewQueue(active);

  if (!active || (loading && !queue)) return <StudyPage title="复习会话"><StudyLoading /></StudyPage>;
  if (error) return <StudyPage title="复习会话">
    <StudyEmpty href="/review" action="返回复习">复习数据暂时不可用。</StudyEmpty>
  </StudyPage>;
  if (!queue?.cards.length) return <StudyPage title="复习会话">
    <StudyEmpty href="/review" action="返回复习">今天没有待复习的词。</StudyEmpty>
  </StudyPage>;

  return <ReviewDeck cards={queue.cards} echo={queue.echo} />;
}

function ReviewDeck({ cards, echo }: { cards: ReviewCard[]; echo: Map<number, EchoCandidate> }) {
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [ready, setReady] = useState(false);
  const [departing, setDeparting] = useState(false);
  const [remembered, setRemembered] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [failure, setFailure] = useState("");
  const startedAt = useRef(Date.now());
  const advance = useRef<number | undefined>(undefined);
  const grading = useRef(false);
  const touchStart = useRef<number | undefined>(undefined);
  const close = useRef<HTMLAnchorElement>(null);
  const firstRating = useRef<HTMLButtonElement>(null);
  const face = useRef<HTMLButtonElement>(null);
  const word = cards[index];
  const encounter = word ? echo.get(word.word_sense_id) : undefined;
  const context = encounter?.text ?? word?.context ?? null;

  useEffect(() => {
    if (!flipped) return;
    const timer = window.setTimeout(() => setReady(true), prefersReducedMotion() ? 280 : 380);
    return () => window.clearTimeout(timer);
  }, [flipped]);

  useEffect(() => () => window.clearTimeout(advance.current), []);
  useEffect(() => { if (word) face.current?.focus({ preventScroll: true }); }, [word]);
  useEffect(() => { if (ready) firstRating.current?.focus({ preventScroll: true }); }, [ready]);

  const grade = useCallback(async (value: number) => {
    if (!word || !ready || grading.current) return;
    grading.current = true;
    setFailure("");
    try {
      await gradeCard(word.card_id, value + RATING_OFFSET);
      if (encounter) {
        void recordEchoAttempt({
          sentence_ref: encounter.sentence_ref,
          word_sense_id: word.word_sense_id,
          correct: value >= 2,
        }).catch(() => {});
      }
      if (value >= 2) setRemembered((count) => count + 1);
      setDeparting(true);
      advance.current = window.setTimeout(() => {
        setFlipped(false); setReady(false); setDeparting(false); setIndex((count) => count + 1);
        grading.current = false;
        if (index + 1 === cards.length) setElapsed(Math.max(1, Math.round((Date.now() - startedAt.current) / 1000)));
      }, prefersReducedMotion() ? 0 : 160);
    } catch (reason) {
      grading.current = false;
      setFailure(reason instanceof ApiError ? reason.message : "这次评分没有保存，请再试一次。");
    }
  }, [cards.length, index, ready, word]);

  function onKey(event: React.KeyboardEvent) {
    if (event.metaKey || event.ctrlKey || event.altKey || event.nativeEvent.isComposing) return;
    if (event.key === "Escape") { event.preventDefault(); close.current?.click(); }
    if (/^[1-4]$/.test(event.key) && ready) { event.preventDefault(); void grade(Number(event.key) - 1); }
    if (event.key === " " && word && !flipped && !(event.target instanceof Element && event.target.closest("button,a"))) {
      event.preventDefault(); setFlipped(true);
    }
  }

  return <div className="review-session" onKeyDown={onKey}>
    <header className="review-session-bar">
      <div className="shell-width">
        <a href="/review" className="icon-button" aria-label="退出复习" ref={close}><Icon icon={X} size={20} /></a>
        <div className="review-progress">
          <progress className="study-progress" value={index} max={cards.length || 1} aria-label="已完成复习" />
          <span aria-live="polite">{index} / {cards.length}</span>
        </div>
      </div>
    </header>
    <main id="main-content" className="review-session-main" tabIndex={-1}>
      <h1 className="sr-only" tabIndex={-1}>复习会话</h1>
      {word ? <>
        <div className="review-card-enter" data-departing={departing || undefined} key={word.card_id}>
          <div className="review-card" data-flipped={flipped || undefined}
            onTouchStart={(event) => { touchStart.current = event.touches[0]?.clientY; }}
            onTouchEnd={(event) => {
              if (!flipped && touchStart.current !== undefined && touchStart.current - (event.changedTouches[0]?.clientY ?? touchStart.current) > 48) setFlipped(true);
              touchStart.current = undefined;
            }}>
            <div className="review-card-inner">
              <div className="review-face review-front" inert={flipped} aria-hidden={flipped || undefined}>
                <button type="button" className="review-reveal" ref={face} onClick={() => setFlipped(true)}>
                  {encounter && <span className="review-echo-badge">新语境</span>}
                  <strong lang="en">{word.term}</strong><span>{word.phonetic ?? ""}</span>
                  <em><WordContext word={{ term: word.term, context }} masked /></em>
                  <small>点击或按空格查看释义</small>
                </button>
                <Pronounce term={word.term} />
              </div>
              <div className="review-face review-back" inert={!flipped} aria-hidden={!flipped || undefined}>
                <div className="review-word-head"><strong lang="en">{word.term}</strong>
                  <span>{word.phonetic ?? ""}</span><Pronounce term={word.term} /></div>
                <p className="review-definition">{word.pos && <span className="muted">{word.pos} </span>}{word.definition}</p>
                {context && <blockquote><WordContext word={{ term: word.term, context }} /></blockquote>}
                {encounter && word.context && (
                  <p className="review-origin"><span className="muted">原文</span> <WordContext word={word} /></p>
                )}
                {encounter
                  ? <small className="muted">{encounter.reason}</small>
                  : word.source && <small className="muted">{word.source}</small>}
              </div>
            </div>
          </div>
        </div>
        <div className="review-rating" data-ready={ready || undefined} data-departing={departing || undefined}
          inert={!ready || departing}>
          {ratings.map((label, value) => <Button key={label} variant={value === 3 ? "primary" : "secondary"}
            ref={value === 0 ? firstRating : undefined} data-rating={value} onClick={() => void grade(value)}
            aria-keyshortcuts={String(value + 1)}><span>{label}</span><small>{word.intervals[value]}</small></Button>)}
        </div>
        {failure && <p className="review-keyboard error-text" role="alert">{failure}</p>}
        <p className="review-keyboard muted">空格翻面 · 1–4 评价 · Esc 退出</p>
      </> : <section className="review-summary content-change">
        <h2 className="page-title">{cards.length ? "今日复习完成" : "今天没有待复习的词"}</h2>
        {cards.length > 0 && <dl className="review-summary-metrics">
          <div><dt>本组词汇</dt><dd>{cards.length}<small> 个</small></dd></div>
          <div><dt>记得</dt><dd>{remembered}<small> 个</small></dd></div>
          <div><dt>用时</dt><dd>{elapsed >= 60 && <>{Math.floor(elapsed / 60)}<small> 分 </small></>}{elapsed % 60}<small> 秒</small></dd></div>
        </dl>}
        <div className="hero-actions"><ActionLink href="/">回到阅读</ActionLink><ActionLink href="/review" variant="secondary">返回复习</ActionLink></div>
      </section>}
    </main>
  </div>;
}
