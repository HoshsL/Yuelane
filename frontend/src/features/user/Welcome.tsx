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

const VALUES = [
  { n: "01", en: "beyond the word", zh: "词在语境里的真实含义" },
  { n: "02", en: "beyond the sentence", zh: "长句的结构与逻辑" },
  { n: "03", en: "beyond the page", zh: "读见更广阔的世界" },
];

/**
 * Shown only when the machine has no profile at all.
 *
 * The visual language borrows the calm of contemporary AI product launch
 * screens — generous space, one display line, thin-rule choices, restrained
 * entry motion — while staying inside Yuelane's constitution: no full-bleed
 * gradients, no card wall, sans for interface, serif only for the brand line.
 */
export function Welcome({ onDone }: { onDone: (id: number) => void }) {
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const primary = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    primary.current?.focus({ preventScroll: true });
  }, [step]);

  const question = QUESTIONS[step - 1];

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
          setStep((value) => value + 1);
        }
      }}>
      <div className="welcome-wash" aria-hidden="true" />
      <header className="welcome-brand">
        <span className="welcome-wordmark">阅澜</span>
        <span className="welcome-latin">YUELANE</span>
      </header>

      <div className="welcome-stage" key={step} style={{ animationDelay: "40ms" }}>
        <div className="welcome-progress" aria-label={`第 ${step + 1} 步，共 3 步`}>
          {[0, 1, 2].map((index) => <i key={index} data-active={index <= step || undefined} />)}
        </div>

        {step === 0 && <>
          <p className="welcome-eyebrow">在开始之前</p>
          <h1 className="welcome-display">在文字之间，<br />读见更广阔的世界。</h1>
          <p className="welcome-tagline" lang="en">Read beyond the words.</p>
          <ul className="welcome-values">
            {VALUES.map((value, index) => <li key={value.n} style={{ animationDelay: `${120 + index * 70}ms` }}>
              <span className="welcome-index">{value.n}</span>
              <span className="welcome-value"><strong lang="en">{value.en}</strong><small>{value.zh}</small></span>
            </li>)}
          </ul>
          <p className="welcome-note">先花一分钟告诉我们你的阅读习惯。答案只用来调整提示与推荐，不存在正确答案。</p>
        </>}

        {step > 0 && step < 2 && question && <>
          <p className="welcome-eyebrow">一个简单的了解</p>
          <h1 className="welcome-question">{question.title}</h1>
          <div className="welcome-options" role="group" aria-label={question.title}>
            {question.options.map((option, index) => {
              const chosen = answers[question.key] === option;
              return <button key={option} type="button" aria-pressed={chosen}
                style={{ animationDelay: `${100 + index * 60}ms` }}
                onClick={() => {
                  setAnswers((current) => ({ ...current, [question.key]: option }));
                  window.setTimeout(() => setStep((value) => value + 1), 140);
                }}>
                <span>{option}</span>
                <span className="welcome-option-mark" aria-hidden="true">{chosen ? "·" : ""}</span>
              </button>;
            })}
          </div>
        </>}

        {step === 2 && <>
          <p className="welcome-eyebrow">最后一个问题</p>
          <h1 className="welcome-question">怎么称呼你？</h1>
          <p className="welcome-note">这个名字只留在这台设备上，之后可以在用户页修改。</p>
          <input ref={input} className="welcome-name" value={name} maxLength={60}
            autoComplete="nickname" placeholder="输入一个昵称"
            aria-label="昵称"
            onChange={(event) => setName(event.target.value)} />
          <p className="welcome-counter">{name.length} / 60</p>
        </>}

        {error && <p className="error-text" role="alert">{error}</p>}

        <footer className="welcome-actions">
          {step > 0 && <Button variant="ghost" ref={primary}
            onClick={() => setStep((value) => value - 1)}>
            <Icon icon={ArrowLeft} size={16} />上一步</Button>}
          {step === 0
            ? <Button variant="primary" ref={primary} onClick={() => setStep(1)}>
              开始<Icon icon={ArrowRight} size={16} /></Button>
            : step === 2
              ? <Button variant="primary" ref={primary} busy={busy} disabled={!name.trim()}
                  onClick={() => void finish()}>
                进入阅澜<Icon icon={ArrowRight} size={16} /></Button>
              : null}
        </footer>
      </div>
    </main>
  );
}
