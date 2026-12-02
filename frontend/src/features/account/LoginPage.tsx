import { useState } from "react";
import type { FormEvent } from "react";
import logo from "../../../../design-system/logo.svg";
import { Button } from "../../components/Controls";
import { signIn } from "../../lib/accounts";
import { ApiError } from "../../lib/api";

export function LoginPage() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const values = new FormData(event.currentTarget);
    setError("");
    setBusy(true);
    try {
      await signIn(String(values.get("handle") ?? ""), String(values.get("password") ?? ""));
      window.location.reload();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "登录未完成，请重试。");
      setBusy(false);
    }
  }

  return <main id="main-content" className="account-entry">
    <div className="brand"><img src={logo} alt="" width={36} height={36} /><span>阅澜</span></div>
    <h1 className="page-title">登录阅澜</h1>
    <form className="account-form" onSubmit={(event) => void submit(event)}>
      <label className="field">账户名
        <input className="input" name="handle" autoComplete="username" maxLength={48} required />
      </label>
      <label className="field">密码
        <input className="input" name="password" type="password" autoComplete="current-password" maxLength={256} required />
      </label>
      {error && <p className="error-text" role="alert">{error}</p>}
      <Button variant="primary" type="submit" busy={busy} disabled={busy}>登录</Button>
    </form>
  </main>;
}
