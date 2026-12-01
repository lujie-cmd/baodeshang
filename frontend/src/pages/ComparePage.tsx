import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { VerdictBadge } from "../components";
import type { Eligibility, Job, Scoring } from "../types";

type Item = { job: Job; eligibility: Eligibility; scoring: Scoring };

export default function ComparePage() {
  const [items, setItems] = useState<Item[]>([]);
  const [ids, setIds] = useState<string[]>([]);
  const [error, setError] = useState("");

  function readIds(): string[] {
    try {
      return JSON.parse(localStorage.getItem("bs_compare") || "[]");
    } catch {
      return [];
    }
  }

  async function load(list: string[]) {
    setIds(list);
    if (list.length < 2) {
      setItems([]);
      return;
    }
    try {
      const d = await api<{ items: Item[] }>("/compare", {
        method: "POST",
        body: JSON.stringify({ job_ids: list }),
      });
      setItems(d.items);
    } catch (err: any) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load(readIds());
  }, []);

  function remove(id: string) {
    const next = ids.filter((x) => x !== id);
    localStorage.setItem("bs_compare", JSON.stringify(next));
    setItems([]);
    load(next);
  }

  function clear() {
    localStorage.removeItem("bs_compare");
    setIds([]);
    setItems([]);
  }

  return (
    <div className="page">
      <div className="topbar">
        <div>
          <h1>岗位对比</h1>
          <div className="sub">最多 3 个岗位，重点看资格结论、硬性条件和截止时间。</div>
        </div>
        <div className="row">
          <Link className="btn" to="/jobs">
            去挑岗位
          </Link>
          {ids.length > 0 && (
            <button className="btn btn-ghost" onClick={clear}>
              清空
            </button>
          )}
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {ids.length < 2 && (
        <div className="empty">
          还没选够岗位。去岗位库打开详情页，点「加入对比」（当前 {ids.length} 个）。
        </div>
      )}

      {items.length >= 2 && (
        <div className="card" style={{ overflowX: "auto" }}>
          <table className="table">
            <thead>
              <tr>
                <th style={{ width: 96 }}>维度</th>
                {items.map((item) => (
                  <th key={item.job.id}>
                    <Link to={`/jobs/${item.job.id}`}>{item.job.title}</Link>
                    <div className="tiny muted">{item.job.company}</div>
                    <button className="btn btn-ghost tiny" onClick={() => remove(item.job.id)}>
                      移除
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>结论</td>
                {items.map((item) => (
                  <td key={item.job.id}>
                    <VerdictBadge
                      verdict={item.eligibility.verdict}
                      label={item.eligibility.verdict_label}
                    />
                  </td>
                ))}
              </tr>
              {[
                ["学历", "degree_text"],
                ["专业", "major_text"],
                ["地点", "city"],
                ["类型", "position_type"],
                ["届别", "grad_year"],
                ["截止", "deadline_text"],
              ].map(([label, key]) => (
                <tr key={key}>
                  <td>{label}</td>
                  {items.map((item) => (
                    <td key={item.job.id}>
                      {key === "grad_year"
                        ? item.job.grad_year
                          ? `${item.job.grad_year} 届`
                          : "—"
                        : (item.job as any)[key] || "—"}
                    </td>
                  ))}
                </tr>
              ))}
              <tr>
                <td>匹配分</td>
                {items.map((item) => (
                  <td key={item.job.id}>
                    {item.scoring.total} / {item.scoring.max}
                  </td>
                ))}
              </tr>
              <tr>
                <td>待确认</td>
                {items.map((item) => (
                  <td key={item.job.id} className="small">
                    {item.eligibility.unknowns.length
                      ? item.eligibility.unknowns.join("、")
                      : "无"}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
          <div className="tiny muted" style={{ marginTop: 10 }}>
            表中字段均来自岗位卡片；党员、四六级、年龄等需核对原公告。
          </div>
        </div>
      )}
    </div>
  );
}
