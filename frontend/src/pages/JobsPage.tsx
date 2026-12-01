import { useEffect, useState } from "react";
import { api } from "../api";
import { JobCard } from "../components";
import type { Job } from "../types";

type Listing = { items: Job[]; total: number; page: number; size: number };

const DEGREES = ["", "大专", "本科", "硕士", "博士"];
const TYPES = ["", "校招", "实习", "社招"];

export default function JobsPage() {
  const [q, setQ] = useState("");
  const [city, setCity] = useState("");
  const [positionType, setPositionType] = useState("");
  const [degree, setDegree] = useState("");
  const [deadline, setDeadline] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Listing | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function load(nextPage = page) {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams();
      if (q) params.set("q", q);
      if (city) params.set("city", city);
      if (positionType) params.set("position_type", positionType);
      if (degree) params.set("degree", degree);
      if (deadline) params.set("deadline_days", deadline);
      params.set("page", String(nextPage));
      params.set("size", "20");
      const res = await api<Listing>(`/jobs?${params.toString()}`);
      setData(res);
      setPage(nextPage);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1;

  return (
    <div className="page">
      <div className="topbar">
        <div>
          <h1>岗位库</h1>
          <div className="sub">
            每条岗位附来源；报名资格和截止日期以原始公告为准
            {data ? ` · 共 ${data.total} 条` : ""}
          </div>
        </div>
      </div>

      <form
        className="card"
        onSubmit={(e) => {
          e.preventDefault();
          load(1);
        }}
      >
        <div className="grid three">
          <div className="field">
            <label>关键词</label>
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="岗位、公司、专业，如 财务 / 中国原子能"
            />
          </div>
          <div className="field">
            <label>城市 / 省份</label>
            <input value={city} onChange={(e) => setCity(e.target.value)} placeholder="如 成都" />
          </div>
          <div className="field">
            <label>招聘类型</label>
            <select value={positionType} onChange={(e) => setPositionType(e.target.value)}>
              {TYPES.map((t) => (
                <option key={t} value={t}>
                  {t || "全部"}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>学历（按你的学历筛可报）</label>
            <select value={degree} onChange={(e) => setDegree(e.target.value)}>
              {DEGREES.map((d) => (
                <option key={d} value={d}>
                  {d || "不限"}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>截止时间</label>
            <select value={deadline} onChange={(e) => setDeadline(e.target.value)}>
              <option value="">不限</option>
              <option value="3">3 天内</option>
              <option value="7">7 天内</option>
              <option value="30">30 天内</option>
            </select>
          </div>
          <div className="field" style={{ justifyContent: "flex-end" }}>
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? <span className="spinner" /> : "筛选"}
            </button>
          </div>
        </div>
      </form>

      {error && <div className="error" style={{ marginTop: 14 }}>{error}</div>}

      <div className="job-list" style={{ marginTop: 16 }}>
        {loading && !data && <div className="empty"><span className="spinner" /> 加载中…</div>}
        {data?.items.map((job) => (
          <JobCard key={job.id} job={job} />
        ))}
        {data && data.items.length === 0 && (
          <div className="empty">没有符合条件的岗位。试着放宽城市、学历或截止时间。</div>
        )}
      </div>

      {data && data.total > data.size && (
        <div className="row" style={{ justifyContent: "center", marginTop: 18 }}>
          <button className="btn" disabled={page <= 1} onClick={() => load(page - 1)}>
            上一页
          </button>
          <span className="small muted">
            第 {page} / {totalPages} 页
          </span>
          <button className="btn" disabled={page >= totalPages} onClick={() => load(page + 1)}>
            下一页
          </button>
        </div>
      )}
    </div>
  );
}
