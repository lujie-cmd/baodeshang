import { useEffect, useState } from "react";
import { api } from "../api";
import type { Stats } from "../types";

type Health = { ok: boolean; commit: string; version: string; jobs_count: number };

export default function AboutPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api<Stats>("/stats"), api<Health>("/health")])
      .then(([s, h]) => {
        setStats(s);
        setHealth(h);
      })
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="page narrow">
      <div className="topbar">
        <div>
          <h1>关于报得上</h1>
          <div className="sub">我们能做什么、依据是什么、哪里做不到。</div>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        <h2>一句话</h2>
        <p style={{ margin: 0 }}>
          用职点迷津的公开岗位数据，回答"这个岗位你到底能不能报"；每条结论都能点回字段和原链接，
          不知道的维度会明说，而不是猜。
        </p>
      </div>

      <div className="grid three" style={{ marginTop: 14 }}>
        <div className="metric">
          <div className="n">{stats?.total ?? "—"}</div>
          <div className="l">岗位总数</div>
        </div>
        <div className="metric">
          <div className="n">{stats?.by_type?.["校招"] ?? 0}</div>
          <div className="l">校招岗位</div>
        </div>
        <div className="metric">
          <div className="n">{stats?.by_type?.["实习"] ?? 0}</div>
          <div className="l">实习岗位</div>
        </div>
      </div>

      {stats && (
        <div className="card">
          <h2>数据覆盖</h2>
          <div className="small">
            抓取时间：{String(stats.fetched_at || "").slice(0, 19) || "—"}（首次{" "}
            {String(stats.first_seen_at || "").slice(0, 10) || "—"}）
          </div>
          <div className="row" style={{ marginTop: 8 }}>
            {Object.entries(stats.by_nature || {}).map(([k, v]) => (
              <span className="chip" key={k}>
                {k} {v}
              </span>
            ))}
          </div>
          <div className="row" style={{ marginTop: 8 }}>
            {Object.entries(stats.by_province || {})
              .slice(0, 10)
              .map(([k, v]) => (
                <span className="chip" key={k}>
                  {k} {v}
                </span>
              ))}
          </div>
        </div>
      )}

      <div className="card">
        <h2>可信是怎么做到的</h2>
        <ol className="small" style={{ paddingLeft: 18, margin: 0 }}>
          <li>资格判定是规则引擎，同一画像 + 同一岗位，结果永远一致；模型不参与判定。</li>
          <li>每条岗位事实来自岗位卡片字段，页面提供原链接与抓取时间，可自行核对。</li>
          <li>卡片没有的维度（党员、四六级、年龄、院校、生源地）一律标"需核对原公告"，不猜。</li>
          <li>简历改写只允许重排表达，新增数字/单位/学历会被拦截并说明原因。</li>
          <li>评测集与失败案例公开在「可信评测」页，可复跑。</li>
        </ol>
      </div>

      <div className="card">
        <h2>做不到什么</h2>
        <ul className="small" style={{ paddingLeft: 18, margin: 0 }}>
          <li>没有 JD 正文与公告原文（职点迷津详情页需登录），因此无法核对岗位描述里的细项。</li>
          <li>数据是抓取时点的快照，不保证与官网实时一致；截止日期以原公告为准。</li>
          <li>不自动投递、不代填报名表、不承诺录取或内推。</li>
          <li>匿名会话换设备会丢失历史；演示账号只有一份。</li>
        </ul>
      </div>

      <div className="card">
        <h2>数据来源与合规</h2>
        <p className="small" style={{ margin: 0 }}>
          岗位数据来自职点迷津（www.zhidianmijin.com.cn）的公开列表页，仅抓取页面、不调用站内 API，
          每次请求间隔 2.5 秒；每条岗位保留来源查询、抓取时间与原链接。页面所有判断都以原始公告为准。
        </p>
      </div>

      <div className="footer-note">
        版本 {health?.version || "—"} · 线上 commit {(health?.commit || "dev").slice(0, 12)} · 岗位{" "}
        {health?.jobs_count ?? "—"} 条
      </div>
    </div>
  );
}
