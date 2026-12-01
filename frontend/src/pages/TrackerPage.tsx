import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { TrackerItem } from "../types";

const STATUS = [
  { value: "saved", label: "收藏" },
  { value: "preparing", label: "准备中" },
  { value: "applied", label: "已投递" },
  { value: "interview", label: "面试中" },
  { value: "closed", label: "已结束" },
];

export default function TrackerPage() {
  const [items, setItems] = useState<TrackerItem[]>([]);
  const [error, setError] = useState("");

  async function load() {
    try {
      const d = await api<{ items: TrackerItem[] }>("/tracker");
      setItems(d.items);
    } catch (err: any) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function update(jobId: string, status: string) {
    await api("/tracker", { method: "POST", body: JSON.stringify({ job_id: jobId, status }) });
    load();
  }

  async function remove(jobId: string) {
    await api(`/tracker/${jobId}`, { method: "DELETE" });
    load();
  }

  const groups = STATUS.map((s) => ({
    ...s,
    items: items.filter((i) => i.status === s.value),
  }));

  return (
    <div className="page">
      <div className="topbar">
        <div>
          <h1>收藏与投递</h1>
          <div className="sub">这里只记录你自己的进度，系统不会代替你投递。</div>
        </div>
        <Link className="btn" to="/jobs">
          去找岗位
        </Link>
      </div>

      {error && <div className="error">{error}</div>}
      {items.length === 0 && <div className="empty">还没有收藏岗位。在岗位详情页点「收藏」即可加入。</div>}

      {groups
        .filter((g) => g.items.length)
        .map((group) => (
          <div className="card" key={group.value}>
            <h2>
              {group.label} <span className="muted small">（{group.items.length}）</span>
            </h2>
            <table className="table">
              <thead>
                <tr>
                  <th>岗位</th>
                  <th>城市</th>
                  <th>截止</th>
                  <th style={{ width: 120 }}>状态</th>
                  <th style={{ width: 70 }}></th>
                </tr>
              </thead>
              <tbody>
                {group.items.map((item) => (
                  <tr key={item.job_id}>
                    <td>
                      <Link to={`/jobs/${item.job_id}`}>{item.title || item.job_id}</Link>
                      <div className="tiny muted">{item.company}</div>
                    </td>
                    <td>{item.city || "—"}</td>
                    <td>{item.deadline_text || "—"}</td>
                    <td>
                      <select
                        value={item.status}
                        onChange={(e) => update(item.job_id, e.target.value)}
                        style={{ border: "1px solid var(--line)", borderRadius: 8, padding: "4px 6px" }}
                      >
                        {STATUS.map((s) => (
                          <option key={s.value} value={s.value}>
                            {s.label}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <button className="btn btn-ghost small" onClick={() => remove(item.job_id)}>
                        移除
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </div>
  );
}
