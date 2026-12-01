import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { ArrowUpRight, ChevronDown, Plus } from "lucide-react";
import { ActiveIndicator } from "../../components/ActiveIndicator";
import { ActionLink, Button, Icon, Modal, SearchInput, SelectControl } from "../../components/Controls";
import { articleHref } from "../../lib/articles";
import { waitForExit } from "../../lib/motion";
import { ResultsMotion } from "../../components/ResultsMotion";
import { localDate } from "./learning";
import type { LearningPreview, Word } from "./learning";
import { StudyEmpty, StudyLoading, StudyPage } from "./StudyPage";
import { Pronounce, WordContext } from "./WordText";

const filters = ["全部", "学习中", "已掌握", "待复习"] as const;
const levels = ["新词", "学习中", "学习中", "熟悉", "熟悉", "已掌握"] as const;

function Mastery({ level }: { level: number }) {
  return <span className="word-mastery" data-level={level}>
    <span className="mastery-meter" aria-hidden="true">{Array.from({ length: 5 }, (_, index) =>
      <i data-filled={index < level || undefined} key={index} />)}</span>
    <small>{levels[level]}</small>
  </span>;
}

export function Vocabulary({ preview }: { preview: LearningPreview }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<(typeof filters)[number]>("全部");
  const [sort, setSort] = useState("recent");
  const [source, setSource] = useState("");
  const [limit, setLimit] = useState(6);
  const [overlay, setOverlay] = useState<"add" | "details" | "remove">();
  const [selected, setSelected] = useState<number>();
  const [problem, setProblem] = useState("");
  const search = useRef<HTMLInputElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const closing = useRef(false);
  const id = useId();
  const words = preview.data?.words ?? [];
  const selectedWord = words.find((word) => word.id === selected);
  const pending = words.filter((word) => word.due).length;
  const known = words.filter((word) => word.level === 5).length;
  const sources = [...new Set(words.map((word) => word.source).filter(Boolean))];
  const term = query.trim().toLowerCase();
  const visible = words.filter((word) =>
    (filter === "全部" || (filter === "学习中" && word.level < 5) || (filter === "已掌握" && word.level === 5) || (filter === "待复习" && word.due))
    && (!source || source === word.source)
    && (!term || [word.term, word.definition, word.context, word.source].some((value) => value?.toLowerCase().includes(term))))
    .sort((a, b) => sort === "alphabetical" ? a.term.localeCompare(b.term) : b.added.localeCompare(a.added) || b.id - a.id);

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

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = new FormData(event.currentTarget);
    const value = String(body.get("term") ?? "").trim();
    const definition = String(body.get("definition") ?? "").trim();
    if (!value || !definition) { setProblem("请填写单词和释义。"); return; }
    if (words.some((word) => word.term.toLowerCase() === value.toLowerCase())) {
      setProblem("这个单词已经在生词本中。");
      return;
    }
    close(() => {
      preview.saveWord({ id: Math.max(0, ...words.map((word) => word.id)) + 1, term: value,
        definition, pronunciation: "", part: "", level: 0, due: true, added: localDate() });
      setQuery(""); setFilter("全部"); setSource(""); setSort("recent"); setLimit(6);
    });
  }

  const addButton = <Button variant="primary" onClick={() => { setProblem(""); setOverlay("add"); }}><Icon icon={Plus} />添加单词</Button>;
  return <StudyPage title="生词本" aside={preview.data && !words.length && addButton}>
    {preview.loading ? <StudyLoading /> : !words.length ? <StudyEmpty>生词本还没有词条。</StudyEmpty> : <>
      <div className="study-stat-strip">
        <span>全部 <strong>{words.length}</strong></span>
        <span>学习中 <strong>{words.length - known}</strong></span>
        <span>已掌握 <strong>{known}</strong></span>
        <a href="/review">今日待复习 <strong>{pending}</strong></a>
      </div>
      <div className="word-controls">
        <div className="theme-tabs" role="group" aria-label="掌握状态">
          {filters.map((value) => <button type="button" key={value} aria-pressed={filter === value} onClick={() => { setFilter(value); setLimit(6); }}>
            <span data-indicator-label>{value}</span>
          </button>)}
          <ActiveIndicator selection={filter} activeSelector='[aria-pressed="true"]' />
        </div>
        <div className="word-controls-fields">
          <SearchInput withIcon ref={search} className="word-search" aria-label="搜索生词" placeholder="搜索生词或语境" value={query}
            onChange={(event) => { setQuery(event.target.value); setLimit(6); }} />
          <SelectControl className="word-source" aria-label="按来源筛选" value={source} onChange={(event) => { setSource(event.target.value); setLimit(6); }}>
            <option value="">全部来源</option>{sources.map((value) => <option key={value} value={value}>{value}</option>)}
          </SelectControl>
          <SelectControl className="word-order" aria-label="生词排序" value={sort} onChange={(event) => { setSort(event.target.value); setLimit(6); }}>
            <option value="recent">最近添加</option><option value="alphabetical">按字母排序</option>
          </SelectControl>
          {addButton}
        </div>
      </div>
      <ResultsMotion pending={false}>
        <div className="catalog-page-enter" key={JSON.stringify([filter, source, sort, term])}>
          {visible.length ? <ul className="word-ledger" id={id}>
            {visible.slice(0, limit).map((word) => <li key={word.id}>
              <button type="button" className="word-row" onClick={() => { setSelected(word.id); setOverlay("details"); }} aria-haspopup="dialog">
                <span className="word-entry"><strong lang="en">{word.term}</strong><small>{[word.pronunciation, word.part].filter(Boolean).join(" · ")}</small></span>
                <span className="word-definition">{word.definition}</span>
                <span className="word-evidence">{word.context && <em><WordContext word={word} /></em>}
                  <small>{[word.source, word.added.slice(5)].filter(Boolean).join(" · ")}</small></span>
                <Mastery level={word.level} /><Icon icon={ArrowUpRight} />
              </button>
            </li>)}
          </ul> : <div className="section-empty study-empty"><p>没有匹配的词。</p>
            <Button variant="ghost" onClick={() => { setQuery(""); setSource(""); setFilter("全部"); }}>清除筛选</Button></div>}
        </div>
        {limit < visible.length && <div className="pagination" data-align="center"><Button variant="ghost" aria-controls={id}
          onClick={() => setLimit((count) => count + 6)}>加载更多<Icon icon={ChevronDown} /></Button></div>}
      </ResultsMotion>
    </>}
    {overlay === "add" && <Modal title="添加单词" onClose={() => close()}>
      <form className="import-form" onSubmit={add} ref={(node) => { heading.current = node?.closest("dialog")?.querySelector("h2") ?? null; }}>
        <label className="field">单词<input className="input" name="term" required maxLength={60} data-initial-focus /></label>
        <label className="field">释义<textarea className="input" name="definition" required maxLength={180} rows={3} /></label>
        {problem && <p role="alert" className="error-text">{problem}</p>}
        <Button type="submit" variant="primary">添加</Button>
      </form>
    </Modal>}
    {overlay === "details" && selectedWord && <Modal title={selectedWord.term} onClose={() => close()} drawer>
      <div className="word-detail" ref={(node) => { heading.current = node?.closest("dialog")?.querySelector("h2") ?? null; }}>
        <div className="word-phonetic" lang="en">{selectedWord.pronunciation} <Pronounce term={selectedWord.term} /></div>
        <label className="word-level-label">掌握度
          <SelectControl className="word-order" value={selectedWord.level} onChange={(event) =>
            preview.saveWord({ ...selectedWord, level: Number(event.target.value) })}>
            {[0, 2, 4, 5].concat([selectedWord.level]).filter((value, index, all) => all.indexOf(value) === index).sort((a, b) => a - b)
              .map((value) => <option key={value} value={value}>{levels[value]}</option>)}
          </SelectControl>
        </label>
        <section><h3>释义</h3><p>{selectedWord.definition}</p></section>
        {selectedWord.context && <section><h3>原文语境</h3><blockquote><WordContext word={selectedWord} /></blockquote>
          <small className="muted">{selectedWord.source}</small>
          {selectedWord.articleId && <ActionLink href={articleHref(selectedWord.articleId)} variant="ghost">打开原文<Icon icon={ArrowUpRight} /></ActionLink>}
        </section>}
        <section className="section-heading"><p>{selectedWord.due ? "今日待复习" : "无需立即复习"}</p>
          {selectedWord.due && <ActionLink href="/review" variant="secondary">前往复习</ActionLink>}</section>
        <Button variant="ghost" className="word-remove" onClick={() => setOverlay("remove")}>移出生词本</Button>
      </div>
    </Modal>}
    {overlay === "remove" && selectedWord && <Modal title="移出生词本" onClose={() => setOverlay("details")}>
      <p>移除 <strong lang="en">{selectedWord.term}</strong>？</p>
      <div className="form-actions">
        <Button onClick={() => setOverlay("details")}>取消</Button>
        <Button variant="ghost" className="word-remove" onClick={() => { preview.removeWord(selectedWord.id); setOverlay(undefined); }}>确认移除</Button>
      </div>
    </Modal>}
  </StudyPage>;
}
