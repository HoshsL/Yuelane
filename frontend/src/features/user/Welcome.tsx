import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Button, Icon } from "../../components/Controls";
import { ApiError } from "../../lib/api";
import { setCurrentUserId } from "../../lib/currentUser";
import { createFirstUser } from "../../lib/users";
import type { Profile } from "../../lib/users";

const QUESTIONS = [
  {
    key: "goal",
    title: "你读英文，主要为了什么？",
    options: ["读懂专业资料", "保持语感", "准备考试", "纯粹兴趣"],
  },
  {
    key: "frequency",
    title: "大概多久读一次英文？",
    options: ["几乎每天", "每周几次", "偶尔读读"],
  },
  {
    key: "focus",
    title: "最想改善哪一件事？",
    options: ["词汇记不牢", "长句读不懂", "读得太慢", "难以坚持"],
  },
] as const;

/** The opening spread: an editorial poster on the left, the conversation on the right. */
export function Welcome({ onDone }: { onDone: (id: number) => void }) {
  const [step, setStep] = useState(0);
  const [direction, setDirection] = useState<"forward" | "back">("forward");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const primary = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    primary.current?.focus({ preventScroll: true });
  }, [step]);

  const question = QUESTIONS[step - 1];

  function go(delta: number) {
    setDirection(delta > 0 ? "forward" : "back");
    setStep((value) => value + delta);
  }

  async function finish() {
    if (!name.trim()) return;
    setBusy(true);
    setError("");
    try {
      const profile: Profile = await createFirstUser({ name: name.trim(), survey: answers });
      setCurrentUserId(profile.id);
      onDone(profile.id);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "档案没能建立，请再试一次。");
      setBusy(false);
    }
  }

  return (
    <main className="welcome" id="main-content" tabIndex={-1}
      onKeyDown={(event) => {
        if (event.key !== "Enter" || busy) return;
        if (step < 2 && !(event.target instanceof HTMLButtonElement)) {
          event.preventDefault();
          go(1);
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
        <p className="poster-foot">01 / 03 &nbsp;·&nbsp; 为阅读而设计</p>
      </section>

      <section className="welcome-panel">
        <div className="welcome-stage" key={`${step}-${direction}`} data-direction={direction}>
          <div className="welcome-progress" aria-label={`第 ${step + 1} 步，共 3 步`}>
            {[0, 1, 2].map((index) => <i key={index} data-active={index <= step || undefined} />)}
          </div>

          {step === 0 && <>
            <p className="welcome-eyebrow">读前小记</p>
            <h1 className="welcome-statement">在文字之间，<br /><em>读见</em>更广阔的世界。</h1>
            <p className="welcome-manifest">阅澜不是背单词软件，也不是资讯流。它只做一件事：让人读完一篇文章，并在这篇文章里，遇见真正认识的词。</p>
            <div className="welcome-dimensions" aria-label="三层价值">
              <span>词义</span><i aria-hidden="true" /><span>句法</span><i aria-hidden="true" /><span>视野</span>
            </div>
            <p className="welcome-note">接下来是三个小问题，用来调整提示与推荐。没有正确答案。</p>
          </>}

          {step > 0 && step < 2 && question && <>
            <p className="welcome-eyebrow">三个小问题</p>
            <h1 className="welcome-question">{question.title}</h1>
            <div className="welcome-options" role="group" aria-label={question.title}>
              {question.options.map((option, index) => {
                const chosen = answers[question.key] === option;
                return <button key={option} type="button" aria-pressed={chosen}
                  style={{ animationDelay: `${80 + index * 50}ms` }}
                  onClick={() => {
                    setAnswers((current) => ({ ...current, [question.key]: option }));
                    window.setTimeout(() => go(1), 140);
                  }}>
                  <span>{option}</span>
                  <span className="welcome-option-mark" aria-hidden="true" />
                </button>;
              })}
            </div>
          </>}

          {step === 2 && <>
            <p className="welcome-eyebrow">最后一个问题</p>
            <h1 className="welcome-question">怎么称呼你？</h1>
            <p className="welcome-note">这个名字只留在这台设备上，之后可以在用户页修改。</p>
            <input className="welcome-name" value={name} maxLength={60}
              autoComplete="nickname" placeholder="输入一个昵称"
              aria-label="昵称" onChange={(event) => setName(event.target.value)} />
            <p className="welcome-counter">{name.length} / 60</p>
          </>}

          {error && <p className="error-text" role="alert">{error}</p>}

          <footer className="welcome-actions">
            {step > 0 && <Button variant="ghost" ref={primary} onClick={() => go(-1)}>
              <Icon icon={ArrowLeft} size={16} />上一步</Button>}
            {step === 0
              ? <Button variant="primary" ref={primary} onClick={() => go(1)}>
                开始<Icon icon={ArrowRight} size={16} /></Button>
              : step === 2
                ? <Button variant="primary" ref={primary} busy={busy} disabled={!name.trim()}
                    onClick={() => void finish()}>
                  进入阅澜<Icon icon={ArrowRight} size={16} /></Button>
                : null}
          </footer>
        </div>
      </section>
    </main>
  );
}
