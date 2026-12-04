import { useToast } from "../../components/Toast";
import { Tabs } from "../../components/Tabs";
import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { ArrowUpRight, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { ActionLink, Button, Icon, Modal, SearchInput, SelectControl, Input, TextArea, SurfaceButton } from "../../components/Controls";
import { ResultsMotion } from "../../components/ResultsMotion";
import { articleHref } from "../../lib/articles";
import { ApiError } from "../../lib/api";
import { localDay, dropWord, keepWord, setMasteryLevel, setVocabularyNote } from "../../lib/learning";
import type { VocabularyWord } from "../../lib/learning";
import { waitForExit } from "../../lib/motion";
import { StudyEmpty, StudyLoading, StudyPage } from "../../components/StudyPage";
import { useNotebook } from "./useNotebook";
import { Pronounce, WordContext } from "./WordText";

const filters = ["全部", "学习中", "已掌握", "待复习"] as const;
const scopes: Record<(typeof filters)[number], string> = {
  全部: "all",
  学习中: "learning",
  已掌握: "mastered",
  待复习: "due",
};
const levels = ["完整释义", "简短提示", "轻量标记", "无辅助"] as const;
const manualValues = [0, 0.35, 0.65, 0.92];
const PAGE_SIZE = 20;

export type Entry = {
  id: number;
  term: string;
  pronunciation: string;
  part: string;
  definition: string;
  context?: string;
  note?: string;
  source?: string;
  articleId?: number;
  level: number;
  levelLabel: string;
  due: boolean;
  added: string;
};

function toEntry(word: VocabularyWord): Entry {
  return {
    id: word.word_sense_id,
    term: word.term,
    pronunciation: word.phonetic ?? "",
    part: word.pos ?? "",
    definition: word.definition,
    context: word.context ?? undefined,
    note: word.note ?? undefined,
    source: word.source ?? undefined,
    articleId: word.article_ref ?? undefined,
    level: word.level,
    levelLabel: word.level_label,
    due: word.due,
    added: localDay(new Date(word.added_at)),
  };
}

function Mastery({ level, label }: { level: number; label: string }) {
  return <span className="word-mastery" data-level={level}>
    <span className="mastery-meter" aria-hidden="true">{Array.from({ length: 4 }, (_, index) =>
      <i data-filled={index < level || undefined} key={index} />)}</span>
    <small>{label}</small>
  </span>;
}

export function Vocabulary({ active }: { active: boolean }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<(typeof filters)[number]>("全部");
  const [sort, setSort] = useState("recent");
  const [source, setSource] = useState("");
  const [pageIndex, setPageIndex] = useState(0);
  const [overlay, setOverlay] = useState<"add" | "details" | "remove">();
  const [selected, setSelected] = useState<number>();
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const search = useRef<HTMLInputElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const closing = useRef(false);
  const id = useId();

  const notebook = useNotebook(active, {
    scope: scopes[filter], query, sort, source,
    limit: PAGE_SIZE, offset: pageIndex * PAGE_SIZE,
  });
  const entries = (notebook.page?.items ?? []).map(toEntry);
  const counts = notebook.page?.counts;
  const sources = notebook.page?.sources ?? [];
  const total = notebook.page?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const selectedWord = entries.find((entry) => entry.id === selected);
  const [note, setNote] = useState("");

  useEffect(() => { setNote(selectedWord?.note ?? ""); }, [selectedWord?.id, selectedWord?.note]);

  function resetPage() { setPageIndex(0); }

  useEffect(() => {
    if (!notebook.loading && pageIndex > 0 && notebook.page && !notebook.page.items.length) {
      setPageIndex((index) => index - 1);
    }
  }, [notebook.loading, notebook.page, pageIndex]);

  async function saveNote() {
    if (!selectedWord) return;
    setBusy(true);
    try {
      await setVocabularyNote(selectedWord.id, note);
      notebook.refresh();
      notify("笔记已保存。", "success");
    } catch {
      notify("笔记未保存，请再试一次。", "error");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "k" || document.querySelector("dialog[open]") || !search.current) return;
      event.preventDefault();
      search.current.focus();
    }
    window.addEventListener("keydown", shortcut, true);
    return () => window.removeEventListener("keydown", shortcut, true);
  }, []);

  function close(after?: () => void) {
    if (closing.current) return;
    closing.current = true;
    const finish = () => {
      closing.current = false;
      after?.();
      setOverlay(undefined);
    };
    const motion = waitForExit(heading.current?.closest("dialog") ?? null);
    if (motion) void motion.then(finish);
    else finish();
  }

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = new FormData(event.currentTarget);
    const term = String(body.get("term") ?? "").trim();
    const definition = String(body.get("definition") ?? "").trim();
    if (!term || !definition) { notify("请填写单词和释义。", "error"); return; }
    if (entries.some((entry) => entry.term.toLowerCase() === term.toLowerCase())) {
      notify("这个单词已经在生词本中。", "error");
      return;
    }
    setBusy(true);
    try {
      await keepWord({ term, definition });
      setQuery(""); setFilter("全部"); setSource(""); setSort("recent"); resetPage();
      notebook.refresh();
      close();
      notify("单词已收进生词本。", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "未能添加，请稍后再试。", "error");
    } finally {
      setBusy(false);
    }
  }

  async function remove(entry: Entry) {
    setBusy(true);
    try {
      await dropWord(entry.id);
      setOverlay(undefined);
      notebook.refresh();
      notify("单词已移出。", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "未能移除，请稍后再试。", "error");
    } finally {
      setBusy(false);
    }
  }

  async function changeLevel(entry: Entry, level: number) {
    if (level === entry.level) return;
    try {
      await setMasteryLevel(entry.id, manualValues[level]);
      notebook.refresh();
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "掌握度未保存。", "error");
    }
  }

  const addButton = <Button variant="primary" onClick={() => { setOverlay("add"); }}>
    <Icon icon={Plus} />添加单词</Button>;

  if (!active) return <StudyPage title="生词本" eyebrow="VOCABULARY NOTEBOOK"><StudyLoading /></StudyPage>;
  if (notebook.error) return <StudyPage title="生词本" eyebrow="VOCABULARY NOTEBOOK">
    <StudyEmpty href="/">生词本暂时不可用。请确认本地服务已启动。</StudyEmpty>
  </StudyPage>;

  return <StudyPage title="生词本" eyebrow="VOCABULARY NOTEBOOK" aside={!notebook.loading && !counts?.all && addButton}>
    {notebook.loading && !notebook.page ? <StudyLoading /> : !counts?.all ? <StudyEmpty>生词本还没有词条。阅读时点一个词就能收进来。</StudyEmpty> : <>
      <div className="study-stat-strip">
        <span>全部 <strong>{counts.all}</strong></span>
        <span>学习中 <strong>{counts.learning}</strong></span>
        <span>已掌握 <strong>{counts.mastered}</strong></span>
        <a href="/training">今日待复习 <strong>{counts.due}</strong></a>
      </div>
      <div className="word-controls">
        <Tabs label="掌握状态" value={filter}
          items={filters.map((value) => ({ id: value, label: value }))}
          onChange={(next) => { setFilter(next as typeof filter); resetPage(); }} />
        <div className="word-controls-fields">
          <SearchInput withIcon ref={search} className="word-search" aria-label="搜索生词" placeholder="搜索生词或语境" value={query}
            onChange={(event) => { setQuery(event.target.value); resetPage(); }} />
          <SelectControl variant="toolbar" className="word-source" aria-label="按来源筛选" value={source}
            onChange={(event) => { setSource(event.target.value); resetPage(); }}>
            <option value="">全部来源</option>{sources.map((value) => <option key={value} value={value}>{value}</option>)}
          </SelectControl>
          <SelectControl variant="toolbar" className="word-order" aria-label="生词排序" value={sort}
            onChange={(event) => { setSort(event.target.value); resetPage(); }}>
            <option value="recent">最近添加</option><option value="alphabetical">按字母排序</option>
          </SelectControl>
          {addButton}
        </div>
      </div>
      <ResultsMotion pending={notebook.loading}>
        <div className="word-page" id={id} key={JSON.stringify([filter, source, sort, query, pageIndex])}>
          {entries.length ? <ul className="word-ledger">
            {entries.map((word) => <li key={word.id}>
              <SurfaceButton type="button" className="word-row" onClick={() => { setSelected(word.id); setOverlay("details"); }} aria-haspopup="dialog">
                <span className="word-entry"><strong lang="en">{word.term}</strong><small>{[word.pronunciation, word.part].filter(Boolean).join(" · ")}</small></span>
                <span className="word-definition">{word.definition}</span>
                <span className="word-evidence">{word.context && <em><WordContext word={word} /></em>}
                  <small>{[word.source, word.added.slice(5)].filter(Boolean).join(" · ")}</small></span>
                <Mastery level={word.level} label={word.levelLabel} /><Icon icon={ArrowUpRight} />
              </SurfaceButton>
            </li>)}
          </ul> : <div className="section-empty study-empty"><p>没有匹配的词。</p>
            <Button variant="ghost" onClick={() => { setQuery(""); setSource(""); setFilter("全部"); resetPage(); }}>清除筛选</Button></div>}
        </div>
        {pageCount > 1 && <div className="pagination" data-align="center">
          <Button variant="ghost" aria-controls={id} disabled={pageIndex === 0 || notebook.loading}
            onClick={() => setPageIndex((index) => index - 1)}><Icon icon={ChevronLeft} />上一页</Button>
          <span className="pagination-status" aria-live="polite">第 {Math.min(pageIndex + 1, pageCount)} / {pageCount} 页</span>
          <Button variant="ghost" aria-controls={id} disabled={pageIndex + 1 >= pageCount || notebook.loading}
            onClick={() => setPageIndex((index) => index + 1)}>下一页<Icon icon={ChevronRight} /></Button>
        </div>}
      </ResultsMotion>
    </>}
    {overlay === "add" && <Modal title="添加单词" onClose={() => close()}>
      <form className="import-form" onSubmit={add} ref={(node) => { heading.current = node?.closest("dialog")?.querySelector("h2") ?? null; }}>
        <label className="field">单词<Input name="term" required maxLength={60} data-initial-focus /></label>
        <label className="field">释义<TextArea name="definition" required maxLength={180} rows={3} /></label>

        <Button type="submit" variant="primary" busy={busy}>添加</Button>
      </form>
    </Modal>}
    {overlay === "details" && selectedWord && <Modal title={selectedWord.term} onClose={() => close()} drawer>
      <div className="word-detail" ref={(node) => { heading.current = node?.closest("dialog")?.querySelector("h2") ?? null; }}>
        <div className="word-phonetic" lang="en">{selectedWord.pronunciation} <Pronounce term={selectedWord.term} /></div>
        <label className="word-level-label">辅助等级
          <SelectControl variant="toolbar" className="word-order" value={selectedWord.level}
            onChange={(event) => void changeLevel(selectedWord, Number(event.target.value))}>
            {levels.map((label, value) => <option key={label} value={value}>{label}</option>)}
          </SelectControl>
        </label>
        <section><h3>释义</h3><p>{selectedWord.definition}</p></section>
        <section><h3>我的笔记</h3>
          <TextArea value={note} maxLength={1200} rows={3} placeholder="写下你自己的辨义线索…"
            onChange={(event) => setNote(event.target.value)} />
          <Button variant="ghost" busy={busy} disabled={busy} onClick={() => void saveNote()}>保存笔记</Button>
        </section>
        {selectedWord.context && <section><h3>原文语境</h3><blockquote><WordContext word={selectedWord} /></blockquote>
          <small className="muted">{selectedWord.source}</small>
          {selectedWord.articleId && <ActionLink href={articleHref(selectedWord.articleId)} variant="ghost">打开原文<Icon icon={ArrowUpRight} /></ActionLink>}
        </section>}
        <section className="section-heading"><p>{selectedWord.due ? "今日待复习" : "无需立即复习"}</p>
          {selectedWord.due && <ActionLink href="/training" variant="secondary">前往训练</ActionLink>}</section>
        <Button variant="ghost" className="word-remove" onClick={() => setOverlay("remove")}>移出生词本</Button>
      </div>
    </Modal>}
    {overlay === "remove" && selectedWord && <Modal title="移出生词本" onClose={() => setOverlay("details")}>
      <p>移除 <strong lang="en">{selectedWord.term}</strong>？掌握度记录会保留。</p>
      <div className="form-actions">
        <Button onClick={() => setOverlay("details")}>取消</Button>
        <Button variant="ghost" className="word-remove" busy={busy} onClick={() => void remove(selectedWord)}>确认移除</Button>
      </div>
    </Modal>}
  </StudyPage>;
}
