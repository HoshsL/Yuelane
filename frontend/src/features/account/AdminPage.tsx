import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Button } from "../../components/Controls";
import { addAccount, listAccounts, setAccountActive } from "../../lib/accounts";
import type { Account } from "../../lib/accounts";
import { ApiError } from "../../lib/api";
import { StudyPage } from "../../components/StudyPage";

export function AdminPage({ currentId }: { currentId: number }) {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function refresh() {
    setError("");
    void listAccounts().then(setAccounts).catch((reason: unknown) => {
      setError(reason instanceof ApiError ? reason.message : "账户列表未能载入。");
    });
  }

  useEffect(refresh, []);

  async function update(action: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setMessage("");
    setError("");
    try {
      await action();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "操作未完成，请重试。");
    } finally {
      setBusy(false);
    }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    void update(async () => {
      const account = await addAccount(String(values.get("handle") ?? ""), String(values.get("password") ?? ""));
      setAccounts((items) => [...(items ?? []), account].sort((a, b) => a.handle.localeCompare(b.handle)));
      form.reset();
      setMessage("账户已创建。");
    });
  }

  return <StudyPage title="账户管理">
    <section className="user-panel">
      <h2 className="section-title">账户列表</h2>
      {error && <p className="error-text" role="alert">{error}</p>}
      {message && <p className="user-notice" role="status">{message}</p>}
      {accounts ? <ul className="profile-list">
        {accounts.map((account) => <li key={account.user_id}>
          <span className="profile-name">
            <strong>{account.handle}</strong><small>{account.admin ? "管理员" : "读者"} · {account.active ? "启用" : "停用"}</small>
          </span>
          {account.user_id === currentId ? <span className="muted">当前账户</span>
            : <Button variant="ghost" disabled={busy} onClick={() => void update(async () => {
              const changed = await setAccountActive(account.user_id, !account.active);
              setAccounts((items) => items?.map((item) => item.user_id === changed.user_id ? changed : item) ?? null);
              setMessage(changed.active ? "账户已启用。" : "账户已停用。");
            })}>{account.active ? "停用" : "启用"}</Button>}
        </li>)}
      </ul> : error ? <Button onClick={refresh}>重新载入</Button> : <p role="status">正在载入账户…</p>}
      <form className="account-form account-create" onSubmit={create}>
        <h3 className="section-title">新建读者账户</h3>
        <label className="field">账户名
          <input className="input" name="handle" autoComplete="off" minLength={3} maxLength={48}
            pattern="[a-zA-Z0-9][a-zA-Z0-9_.\-]{2,47}" required />
        </label>
        <div className="field">
          <label htmlFor="initial-password">初始密码</label>
          <input className="input" id="initial-password" name="password" type="password" autoComplete="new-password"
            minLength={12} maxLength={256} required aria-describedby="initial-password-help" />
          <small id="initial-password-help">使用至少 12 个字符。</small>
        </div>
        <Button variant="primary" type="submit" busy={busy} disabled={busy}>创建账户</Button>
      </form>
    </section>
  </StudyPage>;
}
