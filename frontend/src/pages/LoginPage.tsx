import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";

export default function LoginPage() {
  const [email, setEmail] = useState("demo@baodeshang.local");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/auth/demo", { method: "POST", body: JSON.stringify({ email, password }) });
      navigate("/");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page narrow">
      <div className="topbar">
        <div>
          <h1>演示账号登录</h1>
          <div className="sub">
            免登录也能用全部功能；演示账号用于展示预置的画像与历史数据。
          </div>
        </div>
      </div>

      <form className="card" onSubmit={submit} style={{ maxWidth: 420 }}>
        <div className="field" style={{ marginBottom: 10 }}>
          <label>邮箱</label>
          <input value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" />
        </div>
        <div className="field" style={{ marginBottom: 12 }}>
          <label>密码</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            placeholder="见提交说明"
          />
        </div>
        {error && <div className="error" style={{ marginBottom: 10 }}>{error}</div>}
        <button className="btn btn-primary" disabled={busy}>
          {busy ? <span className="spinner" /> : "登录"}
        </button>
        <div className="tiny muted" style={{ marginTop: 10 }}>
          不登录也可以直接对话、上传简历、收藏岗位。登录只是把数据绑定到演示账号。
        </div>
      </form>
    </div>
  );
}
