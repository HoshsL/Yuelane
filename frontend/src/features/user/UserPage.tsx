import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Check, Plus, Trash2, UserRound } from "lucide-react";
import { FeedPicker } from "./FeedPicker";
import { ReadingArchive } from "./ReadingArchive";
import { CustomSourceForm } from "./CustomSourceForm";
import { Tabs } from "../../components/Tabs";
import { ActionLink, Button, Icon, IconButton, Input } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { signOut } from "../../lib/accounts";
import type { Deployment } from "../../lib/accounts";
import { ApiError } from "../../lib/api";
import { currentUserId, userHeaders } from "../../lib/currentUser";
import { loadReport } from "../../lib/learning";
import type { StudyReport } from "../../lib/learning";
import type { DiscoveryLibrary } from "../library/useDiscovery";
import {
  createProfile,
  listPresetFeeds,
  listProfiles,
  readMe,
  removeProfile,
  updateMe,
} from "../../lib/users";
import type { FeedSetting, Profile } from "../../lib/users";
import { StudyPage } from "../../components/StudyPage";

type Tab = "profile" | "feeds" | "ai" | "archive";
const TABS: { id: Tab; label: string }[] = [
  { id: "profile", label: "档案" },
  { id: "feeds", label: "订阅源" },
  { id: "ai", label: "AI 接口" },
  { id: "archive", label: "阅读档案" },
];

export function UserPage({ deployment, library, onImport, onSwitch, onExhausted }: {
  deployment: Deployment | null;
  library: DiscoveryLibrary;
  onImport: () => void;
  onSwitch: (profile: Profile) => void;
  onExhausted: () => void;
}) {
  const notify = useToast();
  const hosted = deployment?.authentication_required ?? false;
  const [tab, setTab] = useState<Tab>("profile");
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [presets, setPresets] = useState<FeedSetting[]>([]);
  const [report, setReport] = useState<StudyReport | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [ai, setAi] = useState({ base_url: "", api_key: "", model: "" });
  const [loadFailed, setLoadFailed] = useState(false);
  const [creating, setCreating] = useState(false);
  const [confirming, setConfirming] = useState<number | null>(null);
  const [removing, setRemoving] = useState(false);
  const [backingUp, setBackingUp] = useState(false);
  const [exporting, setExporting] = useState(false);
  const focusAfterRemoval = useRef(false);
  const nameInput = useRef<HTMLInputElement>(null);
  const profileList = useRef<HTMLUListElement>(null);

  async function downloadBackup() {
    setBackingUp(true);
    try {
      const response = await fetch("/api/v1/backups/local", { method: "POST", headers: userHeaders() });
      if (!response.ok) throw new Error("备份失败，请确认本地数据库已完成迁移。");
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "yuelane-backup.db";
      link.click();
      URL.revokeObjectURL(url);
      notify("备份已下载。", "success");
    } catch (error) {
      notify(error instanceof Error ? error.message : "备份失败，请重试。", "error");
    } finally {
      setBackingUp(false);
    }
  }

  async function downloadPersonalData() {
    setExporting(true);
    try {
      const response = await fetch("/api/v1/backups/personal", { headers: userHeaders() });
      if (!response.ok) throw new Error("导出失败，请重新登录后重试。");
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "yuelane-personal-data.json";
      link.click();
      URL.revokeObjectURL(url);
      notify("个人数据已下载。", "success");
    } catch (error) {
      notify(error instanceof Error ? error.message : "导出失败，请重试。", "error");
    } finally {
      setExporting(false);
    }
  }

  function refresh() {
    setLoadFailed(false);
    void Promise.all([
      readMe(),
      hosted ? Promise.resolve([]) : listProfiles(),
      hosted ? Promise.resolve([]) : listPresetFeeds(),
      loadReport(),
    ])
      .then(([identity, people, sources, history]) => {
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
      .catch((reason: unknown) => {
        setLoadFailed(true);
        notify(reason instanceof ApiError ? reason.message : "用户数据未能载入。", "error");
      });
  }

  useEffect(() => {
    refresh();
  }, [hosted]);

  useLayoutEffect(() => {
    if (confirming) {
      profileList.current?.querySelector<HTMLElement>("li[data-confirming] .profile-confirm .button")?.focus();
      return;
    }
    if (focusAfterRemoval.current) {
      focusAfterRemoval.current = false;
      nameInput.current?.focus();
    }
  }, [confirming]);

  function cancelConfirm(id: number) {
    setConfirming(null);
    profileList.current?.querySelector<HTMLElement>(`[data-profile-delete="${id}"]`)?.focus();
  }

  async function create() {
    if (!name.trim() || creating) return;
    setCreating(true);
    try {
      await createProfile(name.trim());
      setName("");
      refresh();
      notify("档案已创建。切换到新档案即可完成初始调查。", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "创建失败。", "error");
    } finally {
      setCreating(false);
    }
  }

  async function remove(id: number) {
    setRemoving(true);
    try {
      await removeProfile(id);
      setConfirming(null);
      if (id === currentUserId()) {
        const fallback = profiles.find((profile) => profile.id !== id);
        if (fallback) {
          onSwitch(fallback);
          return;
        }
        onExhausted();
        return;
      }
      focusAfterRemoval.current = true;
      setProfiles((current) => current.filter((profile) => profile.id !== id));
      refresh();
      notify("档案已删除。", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "删除失败。", "error");
    } finally {
      setRemoving(false);
    }
  }

  async function saveFeeds() {
    try {
      const chosen = presets.filter((feed) => selected.includes(feed.url));
      const updated = await updateMe({ feeds: chosen });
      setSelected(updated.feeds.map((feed) => feed.url));
      notify("订阅源已保存。可在发现页更新外刊。", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "保存失败。", "error");
    }
  }

  async function saveAi() {
    try {
      await updateMe({ ai });
      notify("AI 配置已保存到当前档案。", "success");
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "保存失败。", "error");
    }
  }

  async function leave() {
    try {
      await signOut();
      window.location.reload();
    } catch (reason) {
      notify(reason instanceof ApiError ? reason.message : "未能退出账户，请重试。", "error");
    }
  }

  return <StudyPage title="用户" eyebrow="USER PROFILES">
    <div className="user-page">
      <Tabs role="tablist" label="用户设置" value={tab} idPrefix="user-tab" ariaControls="user-settings-panel"
        items={hosted ? TABS.filter((item) => item.id === "profile" || item.id === "archive") : TABS}
        onChange={setTab} />
      {loadFailed && <Button onClick={refresh}>重新载入用户资料</Button>}

      <div id="user-settings-panel" role="tabpanel" aria-labelledby={`user-tab-${tab}`} tabIndex={0}>
        {tab === "profile" && hosted && <section className="user-panel">
          <h2 className="section-title">我的账户</h2>
          <p>{deployment?.account?.handle}</p>
          <p className="muted">导出个人档案、文章和学习记录为 JSON；此文件用于查阅，不支持导入恢复。</p>
          <div className="hero-actions">
            <Button busy={exporting} disabled={exporting} onClick={() => void downloadPersonalData()}>导出个人数据</Button>
            {deployment?.administration_enabled && deployment.can_administer && <ActionLink href="/admin">账户管理</ActionLink>}
            <Button onClick={() => void leave()}>退出登录</Button>
          </div>
        </section>}

        {tab === "profile" && !hosted && <section className="user-panel">
          <h2 className="section-title">本机档案</h2>
          <p className="muted">每个人的生词本、阅读进度与复习记录彼此独立，文章库共用。</p>
          <ul className="profile-list" ref={profileList}>
            {profiles.map((profile) => {
              const confirmingRow = confirming === profile.id;
              return <li key={profile.id} data-current={profile.id === currentUserId() || undefined}
                data-confirming={confirmingRow || undefined}
                onKeyDown={(event) => {
                  if (confirmingRow && event.key === "Escape" && !event.nativeEvent.isComposing) cancelConfirm(profile.id);
                }}>
                <div className="profile-line">
                  <span className="profile-avatar"><Icon icon={UserRound} size={18} /></span>
                  <span className="profile-name"><strong>{profile.name}</strong>
                    <small>{profile.onboarded_at ? `建立于 ${profile.created_at.slice(0, 10)}` : "待完成初始调查"}</small></span>
                  {profile.id === currentUserId()
                    ? <span className="profile-current"><Icon icon={Check} size={15} />当前</span>
                    : <Button variant="secondary" onClick={() => onSwitch(profile)} aria-label={`切换到 ${profile.name}`}>切换</Button>}
                  <IconButton icon={Trash2} label={`删除 ${profile.name}`} data-profile-delete={profile.id}
                    aria-expanded={confirmingRow || undefined}
                    onClick={() => setConfirming(confirmingRow ? null : profile.id)} />
                </div>
                <div className="profile-confirm" inert={!confirmingRow || undefined}>
                  <Button variant="danger" busy={removing} disabled={removing}
                    onClick={() => void remove(profile.id)}>确认删除</Button>
                  <Button variant="ghost" disabled={removing} onClick={() => cancelConfirm(profile.id)}>取消</Button>
                </div>
              </li>;
            })}
          </ul>
          <form className="profile-create" onSubmit={(event) => { event.preventDefault(); void create(); }}>
            <Input value={name} maxLength={60} placeholder="新档案的名字" aria-label="新档案名称" ref={nameInput}
              onChange={(event) => setName(event.target.value)} />
            <Button variant="primary" type="submit" busy={creating} disabled={!name.trim()}><Icon icon={Plus} size={16} />新建档案</Button>
          </form>
          <div className="user-panel">
            <h3 className="section-title">本机数据备份</h3>
            <p className="muted">下载整个本机数据库，包含所有档案、文章和设置，可能含 AI 密钥。恢复前请停止服务，并按部署说明操作。</p>
            <Button busy={backingUp} disabled={backingUp} onClick={() => void downloadBackup()}>下载备份</Button>
          </div>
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
          <p className="muted">可选。此处填写的密钥会保存在本机当前档案数据库中；查词与复习不依赖 AI。</p>
          <p className="muted">配置 AI 服务后，可在阅读器中请求语境解释。密钥由服务端使用。</p>
          <div className="ai-form">
            <label className="field">接口地址<Input value={ai.base_url}
              placeholder="https://api.example.com/v1" onChange={(event) => setAi({ ...ai, base_url: event.target.value })} /></label>
            <label className="field">模型<Input value={ai.model}
              placeholder="model-name" onChange={(event) => setAi({ ...ai, model: event.target.value })} /></label>
            <label className="field">密钥<Input type="password" value={ai.api_key}
              placeholder="仅保存在本机" onChange={(event) => setAi({ ...ai, api_key: event.target.value })} /></label>
          </div>
          <Button variant="primary" onClick={() => void saveAi()}>保存配置</Button>
        </section>}

        {tab === "archive" && <ReadingArchive library={library} report={report} onImport={onImport} />}
      </div>
    </div>
  </StudyPage>;
}
