import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Check, Compass, Sparkles } from "lucide-react";
import { Button, Icon } from "../../components/Controls";
import { FeedPicker } from "./FeedPicker";
import { ApiError } from "../../lib/api";
import { listDictionaryEntries, seedBaseline, updateMe } from "../../lib/users";
import type { DictionaryEntry, FeedSetting, Me } from "../../lib/users";

const CHOICES = [
  { level: 3, label: "认识", hint: "不用提示也能读懂" },
  { level: 2, label: "有一点印象", hint: "需要一点提示" },
  { level: 0, label: "不认识", hint: "想看到完整释义" },
] as const;

function pickWords(entries: DictionaryEntry[], level: number): DictionaryEntry[] {
  // Entries arrive frequency-ranked. A higher self-assessed level samples
  // further down the list, so the self-check starts near the reader's ceiling.
  const usable = entries.filter(
    (entry) => /^[A-Za-z]+$/.test(entry.lemma) && entry.definition_zh.length <= 40,
  );
  const bands = [0, 40, 85, 140];
  const band = usable.slice(bands[Math.min(level, bands.length - 1)]);
  const pool = band.length >= 12 ? band : usable;
  const step = Math.max(1, Math.floor(pool.length / 12));
  const picked: DictionaryEntry[] = [];
  for (let index = 0; index < pool.length && picked.length < 12; index += step) {
    picked.push(pool[index]);
  }
  return picked;
}

export function Onboarding({ me, onDone }: { me: Me; onDone: (me: Me) => void }) {
  const [step, setStep] = useState(0);
  const [entries, setEntries] = useState<DictionaryEntry[]>([]);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [feeds, setFeeds] = useState<FeedSetting[]>(me.feeds);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const firstAction = useRef<HTMLButtonElement>(null);
  const survey = (me.settings.survey ?? {}) as Record<string, string>;
  const selfLevel = Number(survey.level_index ?? survey.level ?? 1);
  const hasFeeds = me.feeds_from_profile;
  const lastStep = hasFeeds ? 2 : 3;
  const titles = hasFeeds
    ? ["让阅读从你开始", "这些词，你认识吗？", "准备好了"]
    : ["让阅读从你开始", "这些词，你认识吗？", "想读哪些外刊？", "准备好了"];
  const words = useMemo(() => pickWords(entries, selfLevel), [entries, selfLevel]);

  useEffect(() => {
    firstAction.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    let live = true;
    listDictionaryEntries()
      .then((items) => { if (live) setEntries(items); })
      .catch(() => { if (live) setError("词典没能载入，稍后仍能继续。"); });
    return () => { live = false; };
  }, []);

  const summary = useMemo(() => {
    const counts = { known: 0, partial: 0, unknown: 0 };
    for (const level of Object.values(answers)) {
      if (level === 3) counts.known += 1;
      else if (level === 2) counts.partial += 1;
      else counts.unknown += 1;
    }
    return counts;
  }, [answers]);

  async function finish() {
    setBusy(true);
    setError("");
    try {
      const assessments = Object.entries(answers).map(([sense_key, level]) => ({ sense_key, level }));
      await seedBaseline({ assessments, summary });
      const updated = await updateMe({ feeds: hasFeeds ? undefined : feeds, onboarded: true });
      onDone(updated);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "设置没能保存，请再试一次。");
      setBusy(false);
    }
  }

  return (
    <div className="onboarding-backdrop" role="dialog" aria-modal="true" aria-labelledby="onboarding-title">
      <div className="onboarding-card" data-step={step}>
        <header className="onboarding-head">
          <span className="onboarding-mark" aria-hidden="true"><Icon icon={Compass} size={20} /></span>
          <div>
            <p className="editorial-kicker">阅澜 · 初次见面</p>
            <h1 className="onboarding-title" id="onboarding-title">
              {titles[step]}
            </h1>
          </div>
          <div className="onboarding-progress" aria-label={`第 ${step + 1} 步，共 ${titles.length} 步`}>
            {titles.map((_title, index) => <i key={index} data-active={index <= step || undefined} />)}
          </div>
        </header>

        <div className="onboarding-body" key={step}>
          {step === 0 && <>
            <p className="onboarding-lede">刚才你说了自己的起点，这里再用几个词校准一次。你的选择会决定正文里给出多少提示，也会决定潮汐图从哪里开始。</p>
            <p className="onboarding-muted">词表按你选的水平（{["入门", "基础", "进阶", "熟练"][Math.min(selfLevel, 3)]}）取样，答不上来很正常。</p>
            <div className="onboarding-points">
              <span><Icon icon={Sparkles} size={16} />词义级判断，不按拼写一刀切</span>
              <span><Icon icon={Compass} size={16} />选好订阅源，打开就有文章读</span>
            </div>
          </>}

          {step === 1 && <>
            <p className="onboarding-lede">只看词形，不用紧张。答不上来正是我们想知道的。</p>
            {words.length === 0
              ? <p className="onboarding-muted">正在取词…</p>
              : <ol className="onboarding-words">
                {words.map((entry, index) => (
                  <li key={entry.sense_key} data-answered={answers[entry.sense_key] !== undefined || undefined}>
                    <span className="onboarding-word"><small>{String(index + 1).padStart(2, "0")}</small><strong lang="en">{entry.lemma}</strong></span>
                    <span className="onboarding-choices">
                      {CHOICES.map((choice) => (
                        <button key={choice.level} type="button" title={choice.hint}
                          aria-pressed={answers[entry.sense_key] === choice.level}
                          onClick={() => setAnswers((current) => ({ ...current, [entry.sense_key]: choice.level }))}>
                          {choice.label}
                        </button>
                      ))}
                    </span>
                  </li>
                ))}
              </ol>}
            <p className="onboarding-muted">已选 {Object.keys(answers).length} / {words.length}</p>
          </>}

          {!hasFeeds && step === 2 && <>
            <p className="onboarding-lede">这些来源的订阅都带全文，可以随时在用户页改。</p>
            <FeedPicker feeds={me.feeds} selected={feeds.map((feed) => feed.url)}
              onToggle={(url) => setFeeds((current) => current.some((item) => item.url === url)
                ? current.filter((item) => item.url !== url)
                : [...current, ...me.feeds.filter((feed) => feed.url === url)])} />
          </>}

          {step === lastStep && <>
            <div className="onboarding-summary">
              <div><strong>{summary.known}</strong><span>认识</span></div>
              <div><strong>{summary.partial}</strong><span>有一点印象</span></div>
              <div><strong>{summary.unknown}</strong><span>不认识</span></div>
              <div><strong>{(hasFeeds ? me.feeds : feeds).length}</strong><span>个订阅源</span></div>
            </div>
            <p className="onboarding-lede">认识的词会直接进入「无辅助」，不认识的词保留完整释义。以后每次复习，提示都会顺着你的表现慢慢退下去。</p>
          </>}

          {error && <p className="error-text" role="alert">{error}</p>}
        </div>

        <footer className="onboarding-foot">
          {step > 0 && <Button variant="ghost" onClick={() => setStep((value) => value - 1)}>
            <Icon icon={ArrowLeft} size={16} />上一步</Button>}
          {step < lastStep
            ? <Button variant="primary" ref={firstAction} onClick={() => setStep((value) => value + 1)}
                disabled={step === 1 && words.length > 0 && Object.keys(answers).length === 0}>
              下一步<Icon icon={ArrowRight} size={16} /></Button>
            : <Button variant="primary" ref={firstAction} busy={busy} onClick={() => void finish()}>
              开始阅读<Icon icon={ArrowRight} size={16} /></Button>}
        </footer>
      </div>
    </div>
  );
}
