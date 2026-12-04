import { useToast } from "../../components/Toast";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowRight, X } from "lucide-react";
import { ActionLink, Button, Icon, IconLink, SurfaceButton } from "../../components/Controls";
import { ApiError } from "../../lib/api";
import { gradeCard, loadForecast, loadReviewQueue } from "../../lib/learning";
import type { GradeResult, ReviewCard } from "../../lib/learning";
import { prefersReducedMotion } from "../../lib/motion";
import { StudyEmpty, StudyLoading, StudyPage } from "../../components/StudyPage";
import { Pronounce, WordContext } from "./WordText";
import { ReviewForecast } from "./ReviewForecast";

const ratings = ["忘记", "困难", "记得", "简单"] as const;
const RATING_OFFSET = 1;

type Queue = {
  cards: ReviewCard[];
  due: number;
  total: number;
  forecast: number[];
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
      .then(([cards, forecast]) => {
        if (!live) return;
        setQueue({
          cards: cards.items,
          due: cards.due_total,
          total: cards.total_cards,
          forecast: forecast.days,
        });
        setError("");
      })
      .catch((reason: unknown) => {
        if (!live) return;
        setError(reason instanceof ApiError ? reason.message : "训练数据未能载入。");
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => { live = false; };
  }, [active]);

  return { queue, loading, error };
}

export function Review({ active, embedded = false }: { active: boolean; embedded?: boolean }) {
  const { queue, loading, error } = useReviewQueue(active);

  const content = !active || (loading && !queue) ? <StudyLoading />
    : error ? <StudyEmpty href="/">训练数据暂时不可用。请确认本地服务已启动。</StudyEmpty>
      : <>
        <section className="review-entry" aria-labelledby="review-plan">
          <h2 className="review-entry-label" id="review-plan">今日待训练</h2>
          {queue ? <>
            <p className="review-entry-count"><strong>{queue.due}</strong><span>个词<br />{queue.due ? "等你回顾" : "今天已完成"}</span></p>
            {queue.due > 0 ? <ActionLink href="/training/session">开始训练<Icon icon={ArrowRight} /></ActionLink>
              : <ActionLink href="/vocabulary" variant="secondary">查看生词本</ActionLink>}
          </> : <><p className="review-entry-unavailable">暂无可用的训练数据。</p>
            <ActionLink href="/vocabulary" variant="secondary">查看生词本</ActionLink></>}
        </section>
        <ReviewForecast forecast={queue?.forecast} due={queue?.due ?? 0} />
        {!embedded && <section className="report-band" aria-labelledby="review-practice">
          <div className="section-heading">
            <h2 className="section-title" id="review-practice">语境重逢与复测</h2>
            <ActionLink href="/training" variant="secondary">去练习<Icon icon={ArrowRight} /></ActionLink>
          </div>
        </section>}
      </>;

  return embedded
    ? <div className="study-page-embedded">{content}</div>
    : <StudyPage title="训练" eyebrow="TRAINING">{content}</StudyPage>;
}

export function ReviewSession({ active }: { active: boolean }) {
  const { queue, loading, error } = useReviewQueue(active);

  if (!active || (loading && !queue)) return <StudyPage title="训练会话" eyebrow="REVIEW SESSION"><StudyLoading /></StudyPage>;
  if (error) return <StudyPage title="训练会话" eyebrow="REVIEW SESSION">
    <StudyEmpty href="/training" action="返回训练">训练数据暂时不可用。</StudyEmpty>
  </StudyPage>;
  if (!queue?.cards.length) return <StudyPage title="训练会话" eyebrow="REVIEW SESSION">
    <StudyEmpty href="/training" action="返回训练">今天没有待训练的词。</StudyEmpty>
  </StudyPage>;

  return <ReviewDeck cards={queue.cards} />;
}

function ReviewDeck({ cards }: { cards: ReviewCard[] }) {
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [ready, setReady] = useState(false);
  const [departing, setDeparting] = useState(false);
  const [remembered, setRemembered] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [gradeResult, setGradeResult] = useState<GradeResult | null>(null);
  const notify = useToast();
  const startedAt = useRef(Date.now());
  const advance = useRef<number | undefined>(undefined);
  const grading = useRef(false);
  const touchStart = useRef<number | undefined>(undefined);
  const close = useRef<HTMLAnchorElement>(null);
  const firstRating = useRef<HTMLButtonElement>(null);
  const face = useRef<HTMLButtonElement>(null);
  const word = cards[index];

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
    try {
      const result = await gradeCard(word.card_id, value + RATING_OFFSET);
      setGradeResult(result);
      if (value >= 2) setRemembered((count) => count + 1);
      setDeparting(true);
      advance.current = window.setTimeout(() => {
        setFlipped(false); setReady(false); setDeparting(false); setIndex((count) => count + 1);
        setGradeResult(null);
        grading.current = false;
        if (index + 1 === cards.length) setElapsed(Math.max(1, Math.round((Date.now() - startedAt.current) / 1000)));
      }, prefersReducedMotion() ? 0 : 900);
    } catch (reason) {
      grading.current = false;
      notify(reason instanceof ApiError ? reason.message : "这次评分没有保存，请再试一次。", "error");
    }
  }, [cards.length, index, notify, ready, word]);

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
        <IconLink href="/training" icon={X} label="退出训练" ref={close} />
        <div className="review-progress">
          <progress className="study-progress" value={index} max={cards.length || 1} aria-label="已完成训练" />
          <span aria-live="polite">{index} / {cards.length}</span>
        </div>
      </div>
    </header>
    <main id="main-content" className="review-session-main" tabIndex={-1}>
      <h1 className="sr-only" tabIndex={-1}>训练会话</h1>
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
                <SurfaceButton type="button" className="review-reveal" ref={face} onClick={() => setFlipped(true)}>
                  <strong lang="en">{word.term}</strong><span>{word.phonetic ?? ""}</span>
                  <em><WordContext word={word} masked /></em>
                  <small>点击或按空格查看释义</small>
                </SurfaceButton>
                <Pronounce term={word.term} />
              </div>
              <div className="review-face review-back" inert={!flipped} aria-hidden={!flipped || undefined}>
                <div className="review-word-head"><strong lang="en">{word.term}</strong>
                  <span>{word.phonetic ?? ""}</span><Pronounce term={word.term} /></div>
                <p className="review-definition">{word.pos && <span className="muted">{word.pos} </span>}{word.definition}</p>
                {word.context && <blockquote><WordContext word={word} /></blockquote>}
                {word.source && <small className="muted">{word.source}</small>}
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

        {gradeResult && <p className="review-reason" role="status">
          {gradeResult.reason}{gradeResult.level_changed ? `；${gradeResult.level_reason}` : ""}
        </p>}
        <p className="review-keyboard muted">空格翻面 · 1–4 评价 · Esc 退出</p>
      </> : <section className="review-summary content-change">
        <h2 className="page-title">{cards.length ? "今日训练完成" : "今天没有待训练的词"}</h2>
        {cards.length > 0 && <dl className="review-summary-metrics">
          <div><dt>本组词汇</dt><dd>{cards.length}<small> 个</small></dd></div>
          <div><dt>记得</dt><dd>{remembered}<small> 个</small></dd></div>
          <div><dt>用时</dt><dd>{elapsed >= 60 && <>{Math.floor(elapsed / 60)}<small> 分 </small></>}{elapsed % 60}<small> 秒</small></dd></div>
        </dl>}
        <div className="hero-actions"><ActionLink href="/training">练习新语境</ActionLink><ActionLink href="/training" variant="secondary">返回训练</ActionLink></div>
      </section>}
    </main>
  </div>;
}
