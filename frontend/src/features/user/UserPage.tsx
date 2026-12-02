import { useEffect, useMemo, useState } from "react";
import { Check, Plus, Trash2, UserRound } from "lucide-react";
import { FeedPicker } from "./FeedPicker";
import { ActiveIndicator } from "../../components/ActiveIndicator";
import { Button, Icon, IconButton } from "../../components/Controls";
import { ApiError } from "../../lib/api";
import { currentUserId, setCurrentUserId, USER_CHANGED } from "../../lib/currentUser";
import { loadReport } from "../../lib/learning";
import type { StudyReport } from "../../lib/learning";
import {
  createProfile,
  listPresetFeeds,
  listProfiles,
  readMe,
  removeProfile,
  updateMe,
} from "../../lib/users";
import type { FeedSetting, Me, Profile } from "../../lib/users";
import { StudyPage } from "../learning/StudyPage";

type Tab = "profile" | "feeds" | "ai" | "history";
const TABS: { id: Tab; label: string }[] = [
  { id: "profile", label: "档案" },
  { id: "feeds", label: "订阅源" },
  { id: "ai", label: "AI 接口" },
  { id: "history", label: "阅读历史" },
];

export function UserPage() {
  const [tab, setTab] = useState<Tab>("profile");
  const [me, setMe] = useState<Me | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [presets, setPresets] = useState<FeedSetting[]>([]);
  const [report, setReport] = useState<StudyReport | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [ai, setAi] = useState({ base_url: "", api_key: "", model: "" });
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  function refresh() {
    setError("");
    setNotice("");
    void Promise.all([readMe(), listProfiles(), listPresetFeeds(), loadReport()])
      .then(([identity, people, sources, history]) => {
        setMe(identity);
        setProfiles(people);
        setPresets(sources);
        setReport(history);
        setSelected(identity.feeds.map((feed) => feed.url));
        const saved = (identity.settings.ai ?? {}) as Record<string, string>;
        setAi({
          base_url: saved.base_url ?? "",
          api_key: saved.api_key ?? "",
          model: saved.model ?? "",
        });
      })
      .catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : "用户数据未能载入。"));
  }

  useEffect(() => {
    refresh();
    window.addEventListener(USER_CHANGED, refresh);
    return () => window.removeEventListener(USER_CHANGED, refresh);
  }, []);

  const active = useMemo(() => profiles.find((item) => item.id === currentUserId()), [profiles]);

  async function create() {
    if (!name.trim()) return;
    setError("");
    try {
      await createProfile(name.trim());
      setName("");
      refresh();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "创建失败。");
    }
  }

  function switchTo(id: number) {
    if (id === currentUserId()) return;
    // Remember where we were: reloading is what clears every cached hook's
    // private data, but it must not throw the reader back to the first page.
    sessionStorage.setItem("yuelane:return-path", window.location.pathname);
    setCurrentUserId(id);
    window.location.reload();
  }

  async function remove(id: number) {
    setError("");
    try {
      await removeProfile(id);
      if (id === currentUserId()) setCurrentUserId(1);
      refresh();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "删除失败。");
    }
  }

  async function saveFeeds() {
    setError("");
    setNotice("");
    try {
      const chosen = presets.filter((feed) => selected.includes(feed.url));
      await updateMe({ feeds: chosen });
      setNotice("订阅源已保存，到发现页点「更新外刊」即可抓取。");
      refresh();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "保存失败。");
    }
  }

  async function saveAi() {
    setError("");
    setNotice("");
    try {
      await updateMe({ ai });
      setNotice("AI 配置已保存到当前档案，密钥只留在本机。");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "保存失败。");
    }
  }

  return <StudyPage title="用户">
    <div className="user-page">
      <div className="theme-tabs" role="tablist" aria-label="用户设置"
        onKeyDown={(event) => {
          const index = TABS.findIndex((item) => item.id === tab);
          let next = index;
          if (event.key === "ArrowRight") next = (index + 1) % TABS.length;
          else if (event.key === "ArrowLeft") next = (index - 1 + TABS.length) % TABS.length;
          else if (event.key === "Home") next = 0;
          else if (event.key === "End") next = TABS.length - 1;
          else return;
          event.preventDefault();
          setTab(TABS[next].id);
          (event.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]')[next])?.focus();
        }}>
        {TABS.map((item) => <button key={item.id} type="button" role="tab"
          aria-selected={tab === item.id} tabIndex={tab === item.id ? 0 : -1}
          onClick={() => setTab(item.id)}>
          <span data-indicator-label>{item.label}</span></button>)}
        <ActiveIndicator selection={tab} activeSelector='[aria-selected="true"]' />
      </div>
      {error && <p className="error-text" role="alert">{error}</p>}
      {notice && <p className="user-notice" role="status">{notice}</p>}

      {tab === "profile" && <section className="user-panel">
        <h2 className="section-title">本机档案</h2>
        <p className="muted">每个人的生词本、阅读进度与复习记录彼此独立，文章库共用。</p>
        <ul className="profile-list">
          {profiles.map((profile) => <li key={profile.id} data-current={profile.id === currentUserId() || undefined}>
            <span className="profile-avatar"><Icon icon={UserRound} size={18} /></span>
            <span className="profile-name"><strong>{profile.name}</strong>
              <small>本机档案 · {profile.created_at.slice(0, 10)}</small></span>
            {profile.id === currentUserId()
              ? <span className="profile-current"><Icon icon={Check} size={15} />当前</span>
              : <Button variant="ghost" onClick={() => switchTo(profile.id)}>切换</Button>}
            {profile.id !== 1 && <IconButton icon={Trash2} label={`删除 ${profile.name}`}
              onClick={() => void remove(profile.id)} />}
          </li>)}
        </ul>
        <form className="profile-create" onSubmit={(event) => { event.preventDefault(); void create(); }}>
          <input className="input" value={name} maxLength={60} placeholder="新档案的名字"
            onChange={(event) => setName(event.target.value)} />
          <Button variant="primary" type="submit" disabled={!name.trim()}><Icon icon={Plus} size={16} />新建档案</Button>
        </form>
      </section>}

      {tab === "feeds" && <section className="user-panel">
        <h2 className="section-title">外刊订阅源</h2>
        <p className="muted">只有订阅自带全文的来源才会被导入；摘要型订阅会被跳过。</p>
        <FeedPicker feeds={presets} selected={selected}
          onToggle={(url) => setSelected((current) => current.includes(url)
            ? current.filter((item) => item !== url)
            : [...current, url])} />
        <Button variant="primary" onClick={() => void saveFeeds()}>保存订阅源</Button>
      </section>}

      {tab === "ai" && <section className="user-panel">
        <h2 className="section-title">AI 接口</h2>
        <p className="muted">可选。密钥保存在本机当前档案里，不会写进浏览器之外的任何地方；查词与复习不依赖它。</p>
        <div className="ai-form">
          <label className="field">接口地址<input className="input" value={ai.base_url}
            placeholder="https://api.example.com/v1" onChange={(event) => setAi({ ...ai, base_url: event.target.value })} /></label>
          <label className="field">模型<input className="input" value={ai.model}
            placeholder="model-name" onChange={(event) => setAi({ ...ai, model: event.target.value })} /></label>
          <label className="field">密钥<input className="input" type="password" value={ai.api_key}
            placeholder="仅保存在本机" onChange={(event) => setAi({ ...ai, api_key: event.target.value })} /></label>
        </div>
        <Button variant="primary" onClick={() => void saveAi()}>保存配置</Button>
      </section>}

      {tab === "history" && <section className="user-panel">
        <h2 className="section-title">阅读历史</h2>
        {!report?.articles.length
          ? <p className="muted">还没有阅读记录。</p>
          : <ul className="history-list">{report.articles.map((article) => <li key={article.id}>
            <a href={`/read/${article.id}`}><strong lang="en">{article.title}</strong>
              <small>{article.source ?? ""} · {article.date.slice(5)} · {article.progress}%</small></a>
          </li>)}</ul>}
      </section>}
    </div>
  </StudyPage>;
}
