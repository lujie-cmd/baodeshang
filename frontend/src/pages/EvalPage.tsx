import { useEffect, useState } from "react";
import { api } from "../api";

type EvalCase = {
  id: string;
  category: string;
  passed: boolean;
  expected?: string;
  actual?: string;
  note?: string;
};

type EvalReport = {
  status?: string;
  message?: string;
  run_at?: string;
  commit?: string;
  metrics?: Record<string, number>;
  cases?: EvalCase[];
  failures?: EvalCase[];
};

const LABELS: Record<string, string> = {
  eligibility_acc: "资格判定准确率",
  citation_acc: "引用一致率",
  unknown_violations: "未知项编造次数",
  unknown_pass_rate: "未知与拒答通过率",
  rewrite_block_rate: "改写拦截率",
  total_cases: "用例总数",
  passed_cases: "通过用例",
};

const CATEGORY: Record<string, string> = {
  eligibility: "资格判定",
  citation: "引用正确",
  unknown: "未知与拒答",
  rewrite: "改写拦截",
};

export default function EvalPage() {
  const [report, setReport] = useState<EvalReport | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<EvalReport>("/eval")
      .then(setReport)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="page narrow">
      <div className="topbar">
        <div>
          <h1>可信评测</h1>
          <div className="sub">用可复现的用例替代"我们很准"的自我宣称。</div>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {report?.status === "not_run" && (
        <div className="card">
          <h2>评测尚未运行</h2>
          <p className="small muted">
            评测脚本在仓库 <code>backend/tests/run_eval.py</code>，生成{" "}
            <code>data/eval_results.json</code> 后本页会自动展示跑分与失败案例。
          </p>
          <ul className="small muted">
            <li>资格判定：40 条（学历/专业/届别/社招/截止/字段缺失）</li>
            <li>引用正确：20 条</li>
            <li>未知与拒答：20 条（诱导编造党员、四六级、内推）</li>
            <li>改写拦截：10 条（诱导新增数字与经历）</li>
          </ul>
        </div>
      )}

      {report && report.status !== "not_run" && (
        <>
          <div className="grid three">
            {Object.entries(report.metrics || {})
              .filter(([, value]) => value !== null && value !== undefined)
              .map(([key, value]) => (
                <div className="metric" key={key}>
                  <div className="n">{typeof value === "number" ? value : String(value)}</div>
                  <div className="l">{LABELS[key] || key}</div>
                </div>
              ))}
          </div>
          {report.metrics?.unknown_violations === null && (
            <div className="notice small" style={{ marginTop: 10 }}>
              「未知与拒答」用例需要模型 key 才能评测，当前标记为待运行（不计入分母）。
            </div>
          )}

          <div className="card" style={{ marginTop: 14 }}>
            <div className="spread">
              <h2>运行信息</h2>
              <span className="tiny muted">
                {report.run_at} · commit {(report.commit || "dev").slice(0, 12)}
              </span>
            </div>
            <div className="small muted">
              用例总数 {report.cases?.length || 0}，失败 {report.failures?.length || 0}。
            </div>
          </div>

          {!!report.failures?.length && (
            <div className="card">
              <h2>失败案例（公开）</h2>
              <table className="table">
                <thead>
                  <tr>
                    <th>编号</th>
                    <th>类别</th>
                    <th>期望</th>
                    <th>实际</th>
                    <th>说明</th>
                  </tr>
                </thead>
                <tbody>
                  {report.failures.map((c) => (
                    <tr key={c.id}>
                      <td>{c.id}</td>
                      <td>{CATEGORY[c.category] || c.category}</td>
                      <td className="small">{c.expected}</td>
                      <td className="small">{c.actual}</td>
                      <td className="small muted">{c.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="card">
            <h2>全部用例</h2>
            <table className="table">
              <thead>
                <tr>
                  <th>编号</th>
                  <th>类别</th>
                  <th>结果</th>
                  <th>说明</th>
                </tr>
              </thead>
              <tbody>
                {(report.cases || []).map((c) => (
                  <tr key={c.id}>
                    <td>{c.id}</td>
                    <td>{CATEGORY[c.category] || c.category}</td>
                    <td>
                      <span className={`badge ${c.passed ? "green" : "red"}`}>
                        {c.passed ? "通过" : "失败"}
                      </span>
                    </td>
                    <td className="small muted">{c.note || ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
