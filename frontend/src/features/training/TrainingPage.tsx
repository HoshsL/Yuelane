import { useEffect, useState } from "react";
import { CalendarClock, Pause, Play, RotateCcw, Trash2 } from "lucide-react";
import { Tabs } from "../../components/Tabs";
import { Button, IconButton, SelectControl } from "../../components/Controls";
import { StudyPage } from "../../components/StudyPage";
import { useToast } from "../../components/Toast";
import { ApiError } from "../../lib/api";
import {
  createCard, deferCard, deleteCard, loadCards, resetCard, resumeCard, suspendCard,
} from "../../lib/learning";
import type { ReviewCard } from "../../lib/learning";
import { listDictionaryEntries } from "../../lib/users";
import type { DictionaryEntry } from "../../lib/users";
import { Review } from "../learning/Review";
import { Practice } from "../practice/Practice";
import { LabsWorkspace } from "../labs/LabsWorkspace";

type Tab = "cards" | "context" | "labs";

function CardManager() {
  const notify = useToast();
  const [cards, setCards] = useState<ReviewCard[]>([]);
  const [entries, setEntries] = useState<DictionaryEntry[]>([]);
  const [senseKey, setSenseKey] = useState("");
  const [busy, setBusy] = useState(false);

  function reload() {
    void loadCards().then(setCards).catch(() => setCards([]));
  }

  useEffect(() => {
    reload();
    void listDictionaryEntries().then(setEntries).catch(() => setEntries([]));
  }, []);

  async function act(run: () => Promise<unknown>, message: string) {
    if (busy) return;
    setBusy(true);
    try {
      await run();
      reload();
      notify(message, "success");
    } catch (error) {
      notify(error instanceof ApiError ? error.message : "操作未保存，请再试一次。", "error");
    } finally {
      setBusy(false);
    }
  }

  return <section className="training-manager report-band content-change" aria-labelledby="manager-heading">
    <div className="section-heading">
      <h2 className="section-title" id="manager-heading">卡片管理</h2>
      <small className="muted">共 {cards.length} 张 · 已暂停 {cards.filter((card) => card.suspended).length} 张</small>
    </div>
    <div className="training-create">
      <SelectControl variant="toolbar" value={senseKey} aria-label="选择要建卡的词义"
        onChange={(event) => setSenseKey(event.target.value)}>
        <option value="">从本地词典选择词义…</option>
        {entries.slice(0, 40).map((entry) =>
          <option key={entry.sense_key} value={entry.sense_key}>{entry.lemma} · {entry.definition_zh}</option>)}
      </SelectControl>
      <Button variant="primary" disabled={!senseKey || busy}
        onClick={() => void act(() => createCard({ sense_key: senseKey }), "已建立训练卡。")}>手动建卡</Button>
    </div>
    {cards.length === 0
      ? <p className="list-message">还没有训练卡。阅读时收词，或从本地词典手动建卡。</p>
      : <ul className="training-card-list">
        {cards.map((card) => <li key={card.card_id} className="training-tile" data-suspended={card.suspended || undefined}>
          <div>
            <strong lang="en">{card.term}</strong>
            <span>{card.definition}</span>
            <small>{card.suspended ? "已暂停" : card.state} · {card.due_at.slice(0, 10)}</small>
          </div>
          <div className="training-card-actions" role="group" aria-label={"管理 " + card.term}>
            {card.suspended
              ? <IconButton icon={Play} label="恢复卡片" disabled={busy} onClick={() => void act(() => resumeCard(card.card_id), "卡片已恢复。")} />
              : <IconButton icon={Pause} label="暂停卡片" disabled={busy} onClick={() => void act(() => suspendCard(card.card_id), "卡片已暂停。")} />}
            <IconButton icon={CalendarClock} label="延后七天" disabled={busy} onClick={() => void act(() => deferCard(card.card_id, 7), "卡片已延后七天。")} />
            <IconButton icon={RotateCcw} label="重置进度" disabled={busy} onClick={() => void act(() => resetCard(card.card_id), "卡片进度已重置。")} />
            <IconButton icon={Trash2} label="删除卡片" disabled={busy} onClick={() => void act(() => deleteCard(card.card_id), "卡片已删除。")} />
          </div>
        </li>)}
      </ul>}
  </section>;
}

export function TrainingPage() {
  const [tab, setTab] = useState<Tab>("cards");
  return <StudyPage title="训练" eyebrow="TRAINING" aside={<Tabs
    label="训练类型" value={tab} idPrefix="training"
    items={[
      { id: "cards", label: "词汇训练" },
      { id: "context", label: "语境练习" },
      { id: "labs", label: "学习实验室" },
    ]}
    onChange={(value) => setTab(value as Tab)}
  />}>
    <div className="training-panel" key={tab}>
      {tab === "cards" ? <><Review active embedded /><CardManager /></>
        : tab === "context" ? <Practice embedded />
          : <LabsWorkspace embedded />}
    </div>
  </StudyPage>;
}
