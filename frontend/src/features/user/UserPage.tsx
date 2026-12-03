import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Check, Plus, Trash2, UserRound } from "lucide-react";
import { FeedPicker } from "./FeedPicker";
import { CustomSourceForm } from "./CustomSourceForm";
import { Tabs } from "../../components/Tabs";
import { ActionLink, Button, Icon, IconButton, Modal } from "../../components/Controls";
import { signOut } from "../../lib/accounts";
import type { Deployment } from "../../lib/accounts";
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
import { StudyPage } from "../../components/StudyPage";

type Tab = "profile" | "feeds" | "ai" | "history";
const TABS: { id: Tab; label: string }[] = [
  { id: "profile", label: "档案" },
  { id: "feeds", label: "订阅源" },
  { id: "ai", label: "AI 接口" },
  { id: "history", label: "阅读历史" },
];

export function UserPage({ deployment }: { deployment: Deployment | null }) {
  const hosted = deployment?.authentication_required ?? false;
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
  const [removeTarget, setRemoveTarget] = useState<Profile | null>(null);
  const [removeError, setRemoveError] = useState("");
  const [removing, setRemoving] = useState(false);
  const focusAfterRemoval = useRef(false);
  const nameInput = useRef<HTMLInputElement>(null);

  function refresh() {
    setError("");
    setNotice("");
    void Promise.all([
      readMe(),
      hosted ? Promise.resolve([]) : listProfiles(),
      hosted ? Promise.resolve([]) : listPresetFeeds(),
      loadReport(),
    ])
      .then(([identity, people, sources, history]) => {
        setMe(identity);
        setProfiles(people);
        setPresets([...new Map([...sources, ...identity.feeds].map((feed) => [feed.url, feed])).values()]);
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
  }, [hosted]);

  useLayoutEffect(() => {
    if (!removeTarget && focusAfterRemoval.current) {
      focusAfterRemoval.current = false;
      nameInput.current?.focus();
    }
  }, [removeTarget]);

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
    setRemoveError("");
    setRemoving(true);
    try {
      await removeProfile(id);
      if (id === currentUserId()) setCurrentUserId(1);
      focusAfterRemoval.current = true;
      setProfiles((current) => current.filter((profile) => profile.id !== id));
      setRemoveTarget(null);
      refresh();
    } catch (reason) {
      setRemoveError(reason instanceof ApiError ? reason.message : "删除失败。");
    } finally {
      setRemoving(false);
    }
  }

  async function saveFeeds() {
    setError("");
    setNotice("");
    try {
      const chosen = presets.filter((feed) => selected.includes(feed.url));
      const updated = await updateMe({ feeds: chosen });
      setSelected(updated.feeds.map((feed) => feed.url));
      setNotice("订阅源已保存，到发现页点「更新外刊」即可抓取。");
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

  async function leave() {
    setError("");
    try {
      await signOut();
      window.location.reload();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "未能退出账户，请重试。");
    }
  }

  return <StudyPage title="用户">
    <div className="user-page">
      <Tabs role="tablist" label="用户设置" value={tab} idPrefix="user-tab" ariaControls="user-settings-panel"
        items={hosted ? TABS.filter((item) => item.id === "profile" || item.id === "history") : TABS}
        onChange={setTab} />
      {error && <p className="error-text" role="alert">{error}</p>}
      {notice && <p className="user-notice" role="status">{notice}</p>}

      <div id="user-settings-panel" role="tabpanel" aria-labelledby={`user-tab-${tab}`} tabIndex={0}>
        {tab === "profile" && hosted && <section className="user-panel">
          <h2 className="section-title">我的账户</h2>
          <p>{deployment?.account?.handle}</p>
          <div className="hero-actions">
            {deployment?.administration_enabled && deployment.can_administer && <ActionLink href="/admin">账户管理</ActionLink>}
            <Button onClick={() => void leave()}>退出登录</Button>
          </div>
        </section>}

        {tab === "profile" && !hosted && <section className="user-panel">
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
                onClick={() => { setRemoveError(""); setRemoveTarget(profile); }} />}
            </li>)}
          </ul>
          <form className="profile-create" onSubmit={(event) => { event.preventDefault(); void create(); }}>
            <input className="input" value={name} maxLength={60} placeholder="新档案的名字" aria-label="新档案名称" ref={nameInput}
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
          <CustomSourceForm onPreview={(source) => {
            setPresets((current) => current.some((feed) => feed.url === source.url) ? current : [...current, source]);
            setSelected((current) => current.includes(source.url) ? current : [...current, source.url]);
          }} />
        </section>}

        {tab === "ai" && <section className="user-panel">
          <h2 className="section-title">AI 接口</h2>
          <p className="muted">可选。密钥保存在本机当前档案里，不会写进浏览器之外的任何地方；查词与复习不依赖它。</p>
          <p className="muted">阅读器的 AI 语境解释将通过单独的接口接入。目前可以使用本地句子结构和词典释义。</p>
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
    </div>
    {removeTarget && <Modal title="删除本机档案" busy={removing} onClose={() => setRemoveTarget(null)}>
      <p>将永久删除「{removeTarget.name}」的档案及其个人学习记录。</p>
      {removeError && <p className="error-text" role="alert">{removeError}</p>}
      <div className="hero-actions">
        <Button variant="ghost" data-initial-focus disabled={removing} onClick={() => setRemoveTarget(null)}>取消</Button>
        <Button variant="danger" busy={removing} disabled={removing}
          onClick={() => void remove(removeTarget.id)}>删除档案</Button>
      </div>
    </Modal>}
  </StudyPage>;
}
