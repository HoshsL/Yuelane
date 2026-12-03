import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Button, Icon, Input, SurfaceButton } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { ApiError } from "../../lib/api";
import { setCurrentUserId } from "../../lib/currentUser";
import { createFirstUser, listDictionaryEntries, listPresetFeeds, readMe, seedBaseline, updateMe } from "../../lib/users";
import type { FeedSetting, Profile } from "../../lib/users";
import { FeedPicker } from "./FeedPicker";

const QUESTIONS = [
  {
    key: "goal",
    title: "你读外刊，主要为了什么？",
    options: ["读懂专业资料", "保持语感", "准备考试", "纯粹兴趣"],
  },
  {
    key: "level",
    title: "你的英文阅读大概在什么水平？",
    options: ["刚开始，读得很慢", "能读简易短文", "能读一般新闻", "能读专业文章"],
  },
  {
    key: "focus",
    title: "最想改善哪一件事？",
    options: ["词汇记不牢", "长句读不懂", "读得太慢", "难以坚持"],
  },
] as const;

const SUGGESTIONS: Record<string, string[]> = {
  "读懂专业资料": ["MIT News", "ProPublica", "The Markup"],
  "保持语感": ["Open Culture", "MIT News", "ProPublica"],
  "准备考试": ["MIT News", "KFF Health News", "ProPublica"],
  "纯粹兴趣": ["Open Culture", "The Markup", "MIT News"],
};

const REASONS: Record<string, string> = {
  "MIT News": "科研报道，句子规整，适合稳定读感",
  "ProPublica": "长篇调查，论证完整，适合练长句",
  "The Markup": "技术与公共议题，术语集中",
  "KFF Health News": "健康政策，叙述清楚",
  "Open Culture": "文化短篇，篇幅轻，容易读完",
};

/**
 * Seed TideFade from the stated level, without a second questionnaire.
 * The bundled dictionary is frequency-ranked, so a higher level samples
 * further down the list and starts with less assistance.
 */
async function seedLevel(levelIndex: number) {
  const entries = await listDictionaryEntries();
  const usable = entries.filter(
    (entry) => /^[A-Za-z]+$/.test(entry.lemma) && entry.definition_zh.length <= 40,
  );
  const bands = [0, 40, 85, 140];
  const pool = usable.slice(bands[Math.min(levelIndex, bands.length - 1)]);
  const source = pool.length >= 12 ? pool : usable;
  const step = Math.max(1, Math.floor(source.length / 12));
  const chosen: typeof entries = [];
  for (let index = 0; index < source.length && chosen.length < 12; index += step) {
    chosen.push(source[index]);
  }
  if (!chosen.length) return;
  const level = Math.min(3, Math.max(0, levelIndex));
  const summary = {
    known: level === 3 ? chosen.length : 0,
    partial: level === 1 || level === 2 ? chosen.length : 0,
    unknown: level === 0 ? chosen.length : 0,
  };
  await seedBaseline({
    assessments: chosen.map((entry) => ({ sense_key: entry.sense_key, level })),
    summary: { ...summary, self_level: level },
  });
}

/** The opening spread: an editorial poster and a short, skippable interview. */
export function Welcome({ profile, onDone }: { profile?: Profile; onDone: () => void }) {
  const notify = useToast();
  const finalStep = profile ? 4 : 5;
  const [step, setStep] = useState(0);
  const [direction, setDirection] = useState<"forward" | "back">("forward");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [presets, setPresets] = useState<FeedSetting[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [selectionEdited, setSelectionEdited] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const primary = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let live = true;
    Promise.all([listPresetFeeds(), profile ? readMe() : null])
      .then(([feeds, identity]) => {
        if (!live) return;
        const saved = identity?.feeds_from_profile ? identity.feeds : [];
        setPresets([...new Map([...feeds, ...saved].map((item) => [item.url, item])).values()]);
        setSelected(saved.map((item) => item.url));
      })
      .catch(() => { if (live) notify("订阅源没能载入，稍后可以在用户页添加。", "error"); });
    return () => { live = false; };
  }, [profile, notify]);

  useEffect(() => {
    primary.current?.focus({ preventScroll: true });
  }, [step]);

  const question = QUESTIONS[step - 1];
  const goal = answers.goal;
  const recommended = goal
    ? presets.filter((feed) => SUGGESTIONS[goal]?.includes(feed.source) || selected.includes(feed.url))
    : presets;

  function go(delta: number) {
    setDirection(delta > 0 ? "forward" : "back");
    setStep((value) => value + delta);
  }

  function choose(key: string, option: string, index: number) {
    setAnswers((current) => ({
      ...current,
      [key]: option,
      ...(key === "level" ? { level_index: String(index) } : {}),
    }));
    go(1);
  }

  function skipSurvey() {
    setAnswers((current) => ({ ...current, skipped: "true" }));
    go(4 - step);
  }

  function toggle(url: string) {
    setSelectionEdited(true);
    setSelected((current) => current.includes(url) ? current.filter((item) => item !== url) : [...current, url]);
  }

  async function finish() {
    if (busy || (!profile && !name.trim())) return;
    setBusy(true);
    try {
      const feeds = presets.filter((feed) => selected.includes(feed.url));
      if (profile) {
        await updateMe({ survey: answers, feeds: selectionEdited ? feeds : undefined, onboarded: true });
      } else {
        const created = await createFirstUser({ name: name.trim(), survey: answers, feeds });
        setCurrentUserId(created.id);
      }
      const levelIndex = Number(answers.level_index);
      if (Number.isInteger(levelIndex) && levelIndex >= 0 && levelIndex <= 3) {
        try {
          await seedLevel(levelIndex);
        } catch {
          // The profile is usable without a calibrated baseline.
        }
      }
      onDone();
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "初始调查没能保存，请再试一次。", "error");
      setBusy(false);
    }
  }

  return (
    <main className="welcome" id="main-content" tabIndex={-1}
      onKeyDown={(event) => {
        if (event.key !== "Enter" || busy) return;
        if ((step === 0 || step === finalStep) && !(event.target instanceof HTMLButtonElement) &&
          !(event.target instanceof HTMLInputElement && event.target.type === "checkbox")) {
          event.preventDefault();
          if (step === 0) go(1); else void finish();
        }
      }}>
      <section className="welcome-poster">
        <div className="poster-art" aria-hidden="true">
          <svg viewBox="0 0 420 300" className="poster-emblem" role="presentation">
            <path className="emblem-page" d="M210 178 C168 146 112 142 62 158 L62 214 C120 200 172 206 210 236 Z" />
            <path className="emblem-page" d="M210 178 C252 146 308 142 358 158 L358 214 C300 200 248 206 210 236 Z" />
            <path className="emblem-spine" d="M210 178 L210 236" />
            <path className="emblem-ray" d="M128 140 C148 116 170 104 194 100" />
            <path className="emblem-ray" d="M292 140 C272 116 250 104 226 100" />
            <path className="emblem-ray" d="M210 96 L210 72" />
            <path className="emblem-wave" d="M28 256 C96 238 128 274 196 258 C264 242 300 276 392 250" />
            <path className="emblem-star" d="M210 52 L214 64 L226 68 L214 72 L210 84 L206 72 L194 68 L206 64 Z" />
          </svg>
        </div>
        <div className="poster-copy">
          <p className="poster-kicker">YUELANE · 阅读之外</p>
          <p className="poster-wordmark">阅澜</p>
          <span className="poster-rule" />
          <p className="poster-line" lang="en">Read beyond<br />the words.</p>
          <p className="poster-sub">在文字之间，读见更广阔的世界</p>
        </div>
      </section>

      <section className="welcome-panel">
        <div className="welcome-stage" key={`${step}-${direction}`} data-direction={direction}>
          <div className="welcome-progress" role="progressbar" aria-label="初始调查进度"
            aria-valuemin={1} aria-valuenow={step + 1} aria-valuemax={finalStep + 1}
            aria-valuetext={`第 ${step + 1} 步，共 ${finalStep + 1} 步`}>
            {Array.from({ length: finalStep + 1 }, (_, index) => <i key={index} data-active={index <= step || undefined} />)}
          </div>

          {step === 0 && <>
            <p className="welcome-eyebrow">初始调查</p>
            <h1 className="welcome-statement" tabIndex={-1}>{profile ? `${profile.name}，选定你的阅读起点。` : <>在文字之间，<br />读见更广阔的世界。</>}</h1>
            <p className="welcome-manifest">用真实的英文文章练阅读。遇到生词时按需查阅，随着掌握程度提高，提示会逐步淡出。</p>
            <div className="welcome-dimensions" aria-label="三层价值">
              <span>词义</span><i aria-hidden="true" /><span>句法</span><i aria-hidden="true" /><span>视野</span>
            </div>
            <p className="welcome-note">接下来是三个小问题，用来判断你的起点并挑选文章。可以跳过，之后都能改。</p>
          </>}

          {step > 0 && step < 4 && question && <>
            <p className="welcome-eyebrow">{step === 2 ? "关于你的起点" : "三个小问题"}</p>
            <h1 className="welcome-question">{question.title}</h1>
            <div className="welcome-options" role="group" aria-label={question.title}>
              {question.options.map((option, index) => (
                <SurfaceButton key={option} className="choice-control" aria-pressed={answers[question.key] === option}
                  style={{ animationDelay: `${80 + index * 50}ms` }}
                  onClick={() => choose(question.key, option, index)}>
                  <span className="choice-indicator" data-shape="radio" aria-hidden="true" /><span>{option}</span>
                </SurfaceButton>
              ))}
            </div>
            <Button variant="ghost" className="welcome-secondary" onClick={skipSurvey}>跳过调查</Button>
          </>}

          {step === 4 && <>
            <p className="welcome-eyebrow">为你挑的几本</p>
            <h1 className="welcome-question">{goal ? "按你的目的，先从这些读起。" : "先从这些读起。"}</h1>
            <p className="welcome-note">
              {goal ? `因为你想「${goal}」，下面几本的订阅源带全文，难度各有侧重。` : "你没有选目的，这里先列出全部预置来源。"}
              之后可以在用户页调整。
            </p>
            <FeedPicker feeds={recommended} selected={selected} onToggle={toggle}
              describe={(feed) => REASONS[feed.source] ?? "全文订阅源"} />
            <Button variant="ghost" className="welcome-secondary"
              disabled={!recommended.length}
              onClick={() => {
                setSelectionEdited(true);
                setSelected((current) => [...new Set([...current, ...recommended.map((feed) => feed.url)])]);
              }}>
              一键添加全部
            </Button>
          </>}

          {step === 5 && !profile && <>
            <p className="welcome-eyebrow">最后一个问题</p>
            <h1 className="welcome-question">怎么称呼你？</h1>
            <p className="welcome-note">昵称用于区分这台设备上的阅读档案。</p>
            <Input className="welcome-name" value={name} maxLength={60}
              autoComplete="nickname" placeholder="输入一个昵称"
              aria-label="昵称" onChange={(event) => setName(event.target.value)} />
            <p className="welcome-counter">{name.length} / 60</p>
          </>}

          <footer className="welcome-actions">
            {step > 0 && <Button variant="ghost" ref={primary} disabled={busy} onClick={() => go(-1)}>
              <Icon icon={ArrowLeft} size={16} />上一步</Button>}
            {step === 0
              ? <Button variant="primary" ref={primary} onClick={() => go(1)}>
                开始<Icon icon={ArrowRight} size={16} /></Button>
              : step === 4 && !profile
                ? <Button variant="primary" ref={primary} onClick={() => go(1)}>
                  下一步<Icon icon={ArrowRight} size={16} /></Button>
                : step === finalStep
                  ? <Button variant="primary" ref={primary} busy={busy} disabled={!profile && !name.trim()}
                      onClick={() => void finish()}>
                    进入阅澜<Icon icon={ArrowRight} size={16} /></Button>
                  : null}
          </footer>
        </div>
      </section>
    </main>
  );
}
