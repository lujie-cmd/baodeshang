import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { Profile, ResumeExtract } from "../types";

type Form = {
  degree: string;
  school: string;
  major: string;
  graduation_year: string;
  status: string;
  politics: string;
  cet4: string;
  cet6: string;
  cities: string;
  skills: string;
};

const EMPTY: Form = {
  degree: "",
  school: "",
  major: "",
  graduation_year: "",
  status: "",
  politics: "",
  cet4: "",
  cet6: "",
  cities: "",
  skills: "",
};

function fromProfile(p: Profile): Form {
  const edu = p.education || {};
  return {
    degree: edu.degree || "",
    school: edu.school || "",
    major: edu.major || "",
    graduation_year: edu.graduation_year ? String(edu.graduation_year) : "",
    status: edu.status || "",
    politics: p.politics || "",
    cet4: p.language?.cet4 ? String(p.language.cet4) : "",
    cet6: p.language?.cet6 ? String(p.language.cet6) : "",
    cities: (p.preferences?.cities || []).join("、"),
    skills: (p.skills || []).join("、"),
  };
}

function fromExtract(e: ResumeExtract): Form {
  const edu = e.education || {};
  return {
    degree: edu.degree || "",
    school: edu.school || "",
    major: edu.major || "",
    graduation_year: edu.graduation_year ? String(edu.graduation_year) : "",
    status: edu.status || "",
    politics: e.politics || "",
    cet4: e.language?.cet4 ? String(e.language.cet4) : "",
    cet6: e.language?.cet6 ? String(e.language.cet6) : "",
    cities: "",
    skills: (e.skills || []).join("、"),
  };
}

function toExtract(f: Form): ResumeExtract {
  return {
    education: {
      degree: f.degree || undefined,
      school: f.school || undefined,
      major: f.major || undefined,
      graduation_year: f.graduation_year ? Number(f.graduation_year) : undefined,
      status: f.status || undefined,
    },
    politics: f.politics || null,
    language: {
      cet4: f.cet4 ? Number(f.cet4) : null,
      cet6: f.cet6 ? Number(f.cet6) : null,
    },
    skills: f.skills
      .split(/[、,，\s]+/)
      .map((s) => s.trim())
      .filter(Boolean),
  };
}

type Freshness = {
  category: string;
  label: string;
  note: string;
  campus: boolean | null;
  graduation_year?: number | null;
};

export default function ProfilePage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [fresh, setFresh] = useState<Freshness | null>(null);
  const [form, setForm] = useState<Form>(EMPTY);
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [method, setMethod] = useState("");
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  async function load() {
    try {
      const d = await api<{ profile: Profile; freshness?: Freshness }>("/profile");
      setProfile(d.profile);
      setFresh(d.freshness || null);
      if (d.profile?.education) setForm(fromProfile(d.profile));
    } catch (err: any) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function upload(file: File) {
    setBusy(true);
    setError("");
    setMessage("");
    const body = new FormData();
    body.append("file", file);
    try {
      const res = await api<{
        upload_id: string;
        extract: ResumeExtract;
        warnings: string[];
        method: string;
        text_preview: string;
        ocr_available: boolean;
      }>("/resume", { method: "POST", body });
      setUploadId(res.upload_id);
      setWarnings(res.warnings || []);
      setMethod(res.method || "");
      setPreview(res.text_preview || "");
      setForm(fromExtract(res.extract));
      setMessage("解析完成，请核对下方字段后保存。");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    if (!uploadId) return;
    setBusy(true);
    setError("");
    try {
      await api(`/resume/${uploadId}/confirm`, {
        method: "POST",
        body: JSON.stringify({ extract: toExtract(form) }),
      });
      setMessage("已保存到画像");
      setUploadId(null);
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveManual() {
    setBusy(true);
    setError("");
    try {
      const patch = {
        education: {
          degree: form.degree || null,
          school: form.school || null,
          major: form.major || null,
          graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
          status: form.status || null,
        },
        politics: form.politics || null,
        language: {
          cet4: form.cet4 ? Number(form.cet4) : null,
          cet6: form.cet6 ? Number(form.cet6) : null,
        },
        preferences: {
          cities: form.cities
            .split(/[、,，\s]+/)
            .map((s) => s.trim())
            .filter(Boolean),
        },
        skills: form.skills
          .split(/[、,，\s]+/)
          .map((s) => s.trim())
          .filter(Boolean),
      };
      await api("/profile", { method: "PATCH", body: JSON.stringify({ patch }) });
      setMessage("画像已保存");
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function reset() {
    if (!window.confirm("将删除你的画像和已上传的简历文件，确定吗？")) return;
    setBusy(true);
    try {
      await api("/profile", { method: "DELETE" });
      setProfile(null);
      setForm(EMPTY);
      setUploadId(null);
      setMessage("已删除");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const set = (key: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [key]: e.target.value }));

  return (
    <div className="page narrow">
      <div className="topbar">
        <div>
          <h1>我的画像</h1>
          <div className="sub">画像越完整，资格判定越准确。简历只用于本次会话，可随时删除。</div>
        </div>
      </div>

      {fresh && fresh.category !== "未知" && (
        <div
          className={fresh.category === "往届" ? "error" : "notice"}
          style={{ marginBottom: 12 }}
        >
          <strong>应届身份：{fresh.label}</strong>
          <div className="small" style={{ marginTop: 2 }}>
            {fresh.note}
          </div>
        </div>
      )}

      {error && <div className="error" style={{ marginBottom: 12 }}>{error}</div>}
      {message && <div className="notice" style={{ marginBottom: 12 }}>{message}</div>}

      <div
        className="dropzone"
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const file = e.dataTransfer.files?.[0];
          if (file) upload(file);
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,.doc,.txt,.md,.html,.rtf,.png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff"
          hidden
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) upload(file);
          }}
        />
        {busy ? (
          <div><span className="spinner" /> 解析中…</div>
        ) : (
          <div>
            <div style={{ fontSize: 15, fontWeight: 600 }}>拖入或点击上传简历</div>
            <div className="small muted" style={{ marginTop: 4 }}>
              支持 PDF（含扫描件）、图片、Word、TXT/MD、HTML、RTF，≤10MB
            </div>
          </div>
        )}
      </div>

      {warnings.length > 0 && (
        <div className="notice small" style={{ marginTop: 10 }}>
          {warnings.join("；")}
        </div>
      )}
      {method && <div className="tiny muted" style={{ marginTop: 6 }}>解析方式：{method}</div>}

      <div className="card" style={{ marginTop: 16 }}>
        <h2>{uploadId ? "核对解析结果" : "画像信息"}</h2>
        <div className="grid three">
          <div className="field">
            <label>学历</label>
            <select value={form.degree} onChange={set("degree")}>
              <option value="">请选择</option>
              {["大专", "本科", "硕士", "博士"].map((d) => (
                <option key={d}>{d}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>毕业年份</label>
            <input value={form.graduation_year} onChange={set("graduation_year")} placeholder="2027" />
          </div>
          <div className="field">
            <label>身份</label>
            <select value={form.status} onChange={set("status")}>
              <option value="">请选择</option>
              {["在读", "应届", "择业期", "已毕业"].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>学校</label>
            <input value={form.school} onChange={set("school")} />
          </div>
          <div className="field">
            <label>专业</label>
            <input value={form.major} onChange={set("major")} placeholder="如 数据科学与大数据技术" />
          </div>
          <div className="field">
            <label>政治面貌</label>
            <select value={form.politics} onChange={set("politics")}>
              <option value="">请选择</option>
              {["中共党员", "中共预备党员", "共青团员", "群众"].map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>CET-4 分数</label>
            <input value={form.cet4} onChange={set("cet4")} placeholder="如 450" />
          </div>
          <div className="field">
            <label>CET-6 分数</label>
            <input value={form.cet6} onChange={set("cet6")} placeholder="如 480" />
          </div>
          <div className="field">
            <label>意向城市（顿号分隔）</label>
            <input value={form.cities} onChange={set("cities")} placeholder="成都、重庆" />
          </div>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label>技能（顿号分隔）</label>
            <input value={form.skills} onChange={set("skills")} placeholder="Python、SQL、RAG" />
          </div>
        </div>

        <div className="row" style={{ marginTop: 14 }}>
          {uploadId ? (
            <button className="btn btn-primary" onClick={confirm} disabled={busy}>
              确认并保存到画像
            </button>
          ) : (
            <button className="btn btn-primary" onClick={saveManual} disabled={busy}>
              保存画像
            </button>
          )}
          <button className="btn btn-ghost" onClick={() => setForm(EMPTY)}>
            清空表单
          </button>
          {profile && (
            <button className="btn btn-danger" onClick={reset}>
              删除我的数据
            </button>
          )}
        </div>
      </div>

      {preview && (
        <div className="card">
          <h2>解析原文预览</h2>
          <pre className="small" style={{ whiteSpace: "pre-wrap", margin: 0 }}>
            {preview}
          </pre>
        </div>
      )}

      <div className="footer-note">
        简历属敏感个人信息：原件存于服务器随机文件名下，不对外提供下载；点击「删除我的数据」会同时删除文件与画像。
      </div>
    </div>
  );
}
