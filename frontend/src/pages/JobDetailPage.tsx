import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { DeadlineBadge, EligibilityTable, VerdictBadge } from "../components";
import type { JobDetail } from "../types";

export default function JobDetailPage() {
  const { id } = useParams();
  const [data, setData] = useState<JobDetail | null>(null);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [compareMsg, setCompareMsg] = useState("");

  useEffect(() => {
    setData(null);
    api<JobDetail>(`/jobs/${id}`)
      .then(setData)
      .catch((err) => setError(err.message));
  }, [id]);

  async function save() {
    try {
      await api("/tracker", {
        method: "POST",
        body: JSON.stringify({ job_id: id, status: "saved" }),
      });
      setSaved(true);
    } catch (err: any) {
      setError(err.message);
    }
  }

  function addCompare() {
    const key = "bs_compare";
    const ids: string[] = JSON.parse(localStorage.getItem(key) || "[]");
    if (ids.includes(String(id))) {
      setCompareMsg("已在对比列表");
      return;
    }
    if (ids.length >= 3) {
      setCompareMsg("最多对比 3 个岗位，请先去对比页移除");
      return;
    }
    ids.push(String(id));
    localStorage.setItem(key, JSON.stringify(ids));
    setCompareMsg("已加入对比（最多 3 个）");
  }

  if (error) return <div className="page"><div className="error">{error}</div></div>;
  if (!data) return <div className="page"><div className="empty"><span className="spinner" /> 加载中…</div></div>;

  const { job, eligibility, scoring } = data;

  return (
    <div className="page narrow">
      <div className="topbar">
        <div>
          <h1>{job.title}</h1>
          <div className="sub">
            {job.company}
            {job.company_nature ? ` · ${job.company_nature}` : ""}
            {job.city ? ` · ${job.city}` : ""}
          </div>
        </div>
        <div className="row">
          <VerdictBadge verdict={eligibility.verdict} label={eligibility.verdict_label} />
          <DeadlineBadge days={eligibility.days_left} />
        </div>
      </div>

      <div className="card">
        <div className="grid two">
          <div>
            <div className="tiny muted">学历要求</div>
            <div>{job.degree_text || "岗位未写"}</div>
          </div>
          <div>
            <div className="tiny muted">专业要求</div>
            <div>{job.major_text || "岗位未写"}</div>
          </div>
          <div>
            <div className="tiny muted">招聘类型</div>
            <div>{job.position_type || "未写"}</div>
          </div>
          <div>
            <div className="tiny muted">届别</div>
            <div>{job.grad_year ? `${job.grad_year} 届` : "岗位未写"}</div>
          </div>
          <div>
            <div className="tiny muted">截止日期</div>
            <div>{job.deadline_text || "未写"}</div>
          </div>
          <div>
            <div className="tiny muted">发布时间</div>
            <div>{job.published_at || "未写"}</div>
          </div>
        </div>
        <div className="small muted" style={{ marginTop: 12 }}>
          来源：{job.source_badge || "未标注"} · 抓取于 {String(job.last_seen_at || "").slice(0, 19)}
        </div>
      </div>

      <div className="card">
        <h2>能不能报</h2>
        <EligibilityTable data={eligibility} />
        {!data.profile_filled && (
          <div className="notice small" style={{ marginTop: 10 }}>
            你还没填画像，学历/专业等判定会显示"待确认"。<Link to="/profile">现在填写</Link>
          </div>
        )}
      </div>

      <div className="card">
        <h2>匹配分项（只用于排序）</h2>
        {scoring.components.map((c) => (
          <div key={c.name} style={{ marginBottom: 10 }}>
            <div className="spread small">
              <span>
                {c.name} <span className="muted">{c.note}</span>
              </span>
              <span>
                {c.score} / {c.weight}
              </span>
            </div>
            <div style={{ height: 6, background: "var(--gray-soft)", borderRadius: 99 }}>
              <div
                style={{
                  width: `${Math.round((c.score / c.weight) * 100)}%`,
                  height: 6,
                  background: "var(--brand)",
                  borderRadius: 99,
                }}
              />
            </div>
          </div>
        ))}
        <div className="tiny muted">
          合计 {scoring.total} / {scoring.max} · {scoring.note}
        </div>
      </div>

      <div className="row" style={{ marginTop: 14, justifyContent: "space-between" }}>
        <div className="row">
          <button className="btn" onClick={save} disabled={saved}>
            {saved ? "已收藏" : "收藏"}
          </button>
          <button className="btn" onClick={addCompare}>
            加入对比
          </button>
          <Link className="btn btn-ghost" to="/compare">
            去对比
          </Link>
        </div>
        <a className="btn btn-primary" href={job.detail_url} target="_blank" rel="noopener noreferrer">
          查看原公告 / 投递
        </a>
      </div>
      {compareMsg && <div className="small muted" style={{ marginTop: 8 }}>{compareMsg}</div>}

      <div className="footer-note">
        系统只做资格初筛与引用说明，不代替你投递，也不承诺录取。最终以招聘单位公告为准。
      </div>
    </div>
  );
}
