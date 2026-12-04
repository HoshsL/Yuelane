import { useEffect, useId, useMemo, useState } from "react";
import { CalendarClock, Pause, Play, RotateCcw, Trash2 } from "lucide-react";
import { Tabs } from "../../components/Tabs";
import { Button, IconButton, SearchInput, SelectControl } from "../../components/Controls";
import { Combobox } from "../../components/Combobox";
import { Pagination } from "../../components/Pagination";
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
import { SyntaxLab } from "../labs/SyntaxLab";
import { Perspective } from "../labs/Perspective";

type Tab = "cards" | "context" | "syntax" | "perspective";
type CardFilter = "all" | "due" | "learning" | "suspended";

const PAGE_SIZE = 20;
const CARD_FILTERS: { id: CardFilter; label: string }[] = [
  { id: "all", label: "全部" },
  { id: "due", label: "待复习" },
  { id: "learning", label: "学习中" },
  { id: "suspended", label: "已暂停" },
];
const STATE_LABELS: Record<string, string> = {
  new: "新卡",
  learning: "学习中",
  review: "复习中",
  relearning: "重学中",
};

function isDue(card: ReviewCard, now: number) {
  return !card.suspended && new Date(card.due_at).getTime() <= now;
}

function dueText(dueAt: string) {
  const due = new Date(dueAt).getTime();
  if (Number.isNaN(due)) return dueAt.slice(0, 10);
  const days = Math.ceil((due - Date.now()) / 86_400_000);
  if (days < 0) return "已逾期";
  if (days === 0) return "今天到期";
  if (days === 1) return "明天到期";
  return `${days} 天后`;
}

function CardManager() {
  const notify = useToast();
  const [cards, setCards] = useState<ReviewCard[]>([]);
  const [entries, setEntries] = useState<DictionaryEntry[]>([]);
  const [senseKey, setSenseKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<CardFilter>("all");
  const [sort, setSort] = useState("due");
  const [pageIndex, setPageIndex] = useState(0);
  const listId = useId();

  function resetPage() { setPageIndex(0); }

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

  const now = Date.now();
  const dueCount = cards.filter((card) => isDue(card, now)).length;
  const suspendedCount = cards.filter((card) => card.suspended).length;
  const dictionaryOptions = entries.map((entry) => ({
    value: entry.sense_key,
    label: `${entry.lemma} · ${entry.definition_zh}`,
  }));
  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    return cards.filter((card) => {
      if (filter === "due" && !isDue(card, now)) return false;
      if (filter === "learning" && (card.suspended || !["learning", "relearning"].includes(card.state))) return false;
      if (filter === "suspended" && !card.suspended) return false;
      if (!term) return true;
      return [card.term, card.definition, card.context, card.source]
        .some((value) => value?.toLowerCase().includes(term));
    }).sort((a, b) => {
      if (sort === "term") return a.term.localeCompare(b.term);
      if (sort === "reviews") return b.review_count - a.review_count;
      if (sort === "created") return b.card_id - a.card_id;
      return new Date(a.due_at).getTime() - new Date(b.due_at).getTime();
    });
  }, [cards, filter, query, sort]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  useEffect(() => {
    if (pageIndex + 1 > pageCount) setPageIndex(pageCount - 1);
  }, [pageIndex, pageCount]);
  const visible = filtered.slice(pageIndex * PAGE_SIZE, (pageIndex + 1) * PAGE_SIZE);

  return <section className="training-manager report-band content-change" aria-labelledby="manager-heading">
    <div className="section-heading">
      <h2 className="section-title" id="manager-heading">卡片管理</h2>
      <small className="muted">共 {cards.length} 张 · 待复习 {dueCount} 张 · 已暂停 {suspendedCount} 张</small>
    </div>
    <div className="training-toolbar">
      <Combobox className="training-picker" label="词义" options={dictionaryOptions}
        value={senseKey} onChange={setSenseKey} placeholder="从本地词典选择词义…" />
      <Button variant="primary" disabled={!senseKey || busy}
        onClick={() => void act(() => createCard({ sense_key: senseKey }), "已建立训练卡。")}>手动建卡</Button>
      {cards.length > 0 && <>
        <SearchInput withIcon className="training-search" aria-label="搜索卡片"
          placeholder="搜索词形、释义或来源" value={query}
          onChange={(event) => { setQuery(event.target.value); resetPage(); }} />
        <SelectControl variant="toolbar" className="training-sort" aria-label="卡片排序" value={sort}
          onChange={(event) => { setSort(event.target.value); resetPage(); }}>
          <option value="due">按到期时间</option>
          <option value="term">按词形</option>
          <option value="reviews">按复习次数</option>
          <option value="created">按添加顺序</option>
        </SelectControl>
      </>}
    </div>
    {cards.length > 0 && <div className="training-filters">
      <Tabs label="卡片状态" value={filter} items={CARD_FILTERS}
        onChange={(next) => { setFilter(next as CardFilter); resetPage(); }} />
    </div>}
    {cards.length === 0
      ? <p className="list-message">还没有训练卡。阅读时收词，或从本地词典手动建卡。</p>
      : filtered.length === 0
        ? <div className="section-empty study-empty"><p>没有匹配的卡片。</p>
          <Button variant="ghost" onClick={() => { setQuery(""); setFilter("all"); resetPage(); }}>清除筛选</Button></div>
        : <>
          <ul className="training-card-list" id={listId}>
            {visible.map((card) => <li key={card.card_id} className="training-tile" data-suspended={card.suspended || undefined}>
              <div className="training-card-primary">
                <strong lang="en">{card.term}</strong>
                <small>{[card.phonetic, card.pos].filter(Boolean).join(" · ")}</small>
              </div>
              <div className="training-card-detail">
                <span>{card.definition}</span>
                <small>{card.source ?? card.context ?? ""}</small>
              </div>
              <div className="training-card-status">
                <span data-state={card.suspended ? "suspended" : card.state}>
                  {card.suspended ? "已暂停" : STATE_LABELS[card.state] ?? card.state}
                </span>
                <small>复习 {card.review_count} 次 · 遗忘 {card.lapse_count} 次</small>
              </div>
              <div className="training-card-due">
                <strong>{dueText(card.due_at)}</strong>
                <small title={card.due_at}>{card.due_at.slice(0, 10)}</small>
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
          </ul>
          <Pagination page={pageIndex + 1} pageCount={pageCount} controls={listId}
            disabled={busy} onChange={(next) => setPageIndex(next - 1)} />
        </>}
  </section>;
}

export function TrainingPage() {
  const [tab, setTab] = useState<Tab>("cards");
  return <StudyPage title="训练" eyebrow="TRAINING" aside={<Tabs
    label="训练类型" value={tab} idPrefix="training"
    items={[
      { id: "cards", label: "词汇训练" },
      { id: "context", label: "语境练习" },
      { id: "syntax", label: "句子结构" },
      { id: "perspective", label: "报道比较" },
    ]}
    onChange={(value) => setTab(value as Tab)}
  />}>
    <div className="training-panel" key={tab}>
      {tab === "cards" ? <><Review active embedded /><CardManager /></>
        : tab === "context" ? <Practice embedded />
          : <div className="labs-workspace" data-embedded>{tab === "syntax" ? <SyntaxLab /> : <Perspective />}</div>}
    </div>
  </StudyPage>;
}
