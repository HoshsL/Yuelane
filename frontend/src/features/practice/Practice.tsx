import { useToast } from "../../components/Toast";
import { useEffect, useRef, useState } from "react";
import { BookOpen, Check, CircleHelp, FileCheck2, ListChecks } from "lucide-react";
import { ActionLink, Button, Icon, Radio } from "../../components/Controls";
import { Tabs } from "../../components/Tabs";
import { ApiError } from "../../lib/api";
import { practiceLabels, startPractice, submitPractice } from "../../lib/practice";
import type { PracticeExercise, PracticeKind, PracticeSubmission } from "../../lib/practice";
import { StudyPage } from "../../components/StudyPage";
import { TrainingSessionFrame } from "../training/TrainingSessionFrame";
import { clearPracticeReturn, markPracticeReturn, practiceOrigin, rememberPracticeOrigin, returnedPractice } from "./practiceReturn";

const items = (Object.entries(practiceLabels) as [PracticeKind, string][])
  .map(([id, label]) => ({ id, label }));

const description: Record<PracticeKind, string> = {
  reading: "先读一篇英文原文，再凭记忆回答文中的细节。答完可以核对原句。",
  transfer: "在没读过的文章里，辨认已收词汇在句中的意思。",
  retention: "首次陌生语境练习后的第 1、7、30 天，用另一条新句子复测同一义项。",
};

const stages = [BookOpen, ListChecks, FileCheck2] as const;
const steps: Record<PracticeKind, [string, string, string]> = {
  reading: ["读完英文原文", "凭记忆回答文中细节", "对照原句核对答案"],
  transfer: ["读一条未读文章中的句子", "选择这个词在句中的义项", "查看答案和句子来源"],
  retention: ["打开已到期的复测", "在另一条句子里判断同一义项", "对照结果查看记忆是否保持"],
};

const empty: Record<PracticeKind, string> = {
  reading: "目前没有适合出题的未读短文。尝试添加一篇包含明确事实或原因的英文文章。",
  transfer: "暂时找不到符合条件的新句子。收进更多词义，或增加语料后再试。",
  retention: "当前没有可用的复测题。请先完成陌生语境练习，并等到复测日。",
};

export function Practice({ embedded = false, sessionKind }: { embedded?: boolean; sessionKind?: PracticeKind }) {
  const notify = useToast();
  const [kind, setKind] = useState<PracticeKind>(() => sessionKind ?? (returnedPractice()?.path === location.pathname ? returnedPractice()?.kind : undefined) ?? "reading");
  const [origin] = useState(() => sessionKind ? practiceOrigin(sessionKind) : null);
  const [exercise, setExercise] = useState<PracticeExercise | null>(null);
  const [reading, setReading] = useState(false);
  const [selections, setSelections] = useState<number[]>([]);
  const [result, setResult] = useState<PracticeSubmission | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const title = useRef<HTMLHeadingElement>(null);
  const started = useRef(false);

  useEffect(() => { if (!sessionKind) clearPracticeReturn(); }, [sessionKind]);

  useEffect(() => {
    if (sessionKind && !started.current) { started.current = true; void begin(); }
  }, [sessionKind]);

  useEffect(() => {
    if (exercise) title.current?.focus();
  }, [exercise, reading, result]);

  function changeKind(value: string) {
    if (busy || value === kind) return;
    setKind(value as PracticeKind);
    setExercise(null);
    setMessage("");
    setResult(null);
  }

  async function begin() {
    setBusy(true);
    setMessage("");
    try {
      const next = await startPractice(kind);
      setExercise(next);
      setReading(Boolean(next?.reading));
      setSelections(next?.questions.map(() => -1) ?? []);
      setResult(null);
      if (!next) setMessage(empty[kind]);
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "练习暂时无法载入，请重试。", "error");
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!exercise || busy || selections.includes(-1)) return;
    setBusy(true);
    try {
      setResult(await submitPractice(exercise.id, selections));
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "答案未能保存，请重试。", "error");
    } finally {
      setBusy(false);
    }
  }

  const content = <>
    {embedded && !sessionKind && <Tabs label="练习方式" value={kind} items={items} onChange={changeKind} />}
    <section className="practice-sheet" data-stage={exercise ? (result ? "result" : "exercise") : "intro"}>
      {result && exercise ? <>
        <div className="practice-result-heading">
          <p className="muted">{practiceLabels[result.kind]}</p>
          <h2 className="page-title" tabIndex={-1} ref={title}>答对 {result.correct} / {result.total} 题</h2>
          <progress className="study-progress" value={result.correct} max={result.total} aria-label="本次练习答对题数" />
        </div>
        <ol className="practice-feedback">
          {result.feedback.map((item, index) => <li key={index}>
            <p className="practice-feedback-label" data-correct={item.selected === item.answer || undefined}>
              <Icon icon={item.selected === item.answer ? Check : CircleHelp} />
              <span>{item.selected === item.answer ? "正确" : "需要复看"} · 答案 {exercise.questions[index].options[item.answer]}</span>
            </p>
            <blockquote lang="en">{item.evidence}</blockquote>
          </li>)}
        </ol>
        <div className="hero-actions">
          <Button variant="primary" onClick={() => void begin()} busy={busy} disabled={busy}>继续练习</Button>
          <ActionLink href="/reports" variant="secondary">查看学习报告</ActionLink>
        </div>
      </> : exercise && reading && exercise.reading ? <>
        <h2 className="page-title" lang="en" tabIndex={-1} ref={title}>{exercise.reading.title}</h2>
        {exercise.reading.source && <p className="muted">{exercise.reading.source}</p>}
        <article className="practice-reading" lang="en">
          {exercise.reading.paragraphs.map((paragraph, index) => <p key={index}>{paragraph}</p>)}
        </article>
        <Button variant="primary" onClick={() => setReading(false)}>读完，开始答题</Button>
      </> : exercise ? <>
        <h2 className="page-title" tabIndex={-1} ref={title}>
          {exercise.interval_days ? `第 ${exercise.interval_days} 天复测` : practiceLabels[exercise.kind]}
        </h2>
        <form onSubmit={(event) => void submit(event)}>
          {exercise.questions.map((question, questionIndex) => <fieldset className="practice-question" key={questionIndex}>
            <legend>{exercise.questions.length > 1 ? `${questionIndex + 1}. ` : ""}{question.prompt}</legend>
            <blockquote lang="en">{question.context}</blockquote>
            <div className="practice-options">
              {question.options.map((option, index) => <Radio className="practice-option" key={option} name={`question-${questionIndex}`} value={index}
                  checked={selections[questionIndex] === index}
                  onChange={() => setSelections((answers) => answers.map((answer, i) => i === questionIndex ? index : answer))}
                  required>
                <span>{option}</span>
              </Radio>)}
            </div>
          </fieldset>)}
          <Button type="submit" variant="primary" busy={busy} disabled={busy || selections.includes(-1)}>提交答案</Button>
        </form>
      </> : sessionKind ? <div className="practice-session-empty">
        {busy ? <p role="status">正在准备练习…</p> : <><h2 className="section-title">暂时没有可用的练习</h2>
          <p className="muted">{message || "练习暂时无法载入，请重试。"}</p>
          <div className="hero-actions"><Button variant="primary" onClick={() => void begin()}>再试一次</Button>
            <ActionLink href={origin?.path ?? "/training"} onClick={() => origin && markPracticeReturn(origin)} variant="secondary">返回练习</ActionLink></div></>}
      </div> : <div className="practice-intro">
        <div>
          <h2 className="page-title">{practiceLabels[kind]}</h2>
          <p className="practice-description">{description[kind]}</p>
          {message && <p role="status" className="practice-description muted">{message}</p>}
          <div className="hero-actions">
            <ActionLink href={`/training/session/${kind}`} onClick={() => rememberPracticeOrigin(kind)}>开始练习</ActionLink>
            {message && kind !== "retention" && <ActionLink href={kind === "reading" ? "/" : "/vocabulary"} variant="secondary">
              {kind === "reading" ? "去发现文章" : "查看生词本"}
            </ActionLink>}
          </div>
        </div>
        <ol className="practice-steps" aria-label="练习步骤" role="list">
          {steps[kind].map((step, index) => <li key={step}>
            <span className="practice-step-icon"><Icon icon={stages[index]} size={19} /></span>
            <span>{step}</span>
          </li>)}
        </ol>
      </div>}

    </section>
  </>;

  if (sessionKind) {
    const total = exercise?.questions.length ?? 0;
    const completed = result ? total : reading ? 0 : selections.filter((answer) => answer !== -1).length;
    return <TrainingSessionFrame title={practiceLabels[kind]} progress={completed} total={total} progressLabel="已作答题数"
      exitHref={origin?.path} onExit={() => origin && markPracticeReturn(origin)}>{content}</TrainingSessionFrame>;
  }
  return embedded
    ? <div className="study-page-embedded">{content}</div>
    : <StudyPage title="阅读练习"
      aside={<Tabs label="练习方式" value={kind} items={items} onChange={changeKind} />}>
      {content}
    </StudyPage>;
}
