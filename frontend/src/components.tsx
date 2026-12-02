import { Link } from "react-router-dom";
import type { Citation, Eligibility, Job, Rule } from "./types";

export function VerdictBadge({ verdict, label }: { verdict?: string; label?: string }) {
  const map: Record<string, { cls: string; text: string }> = {
    eligible: { cls: "green", text: "可报" },
    needs_review: { cls: "amber", text: "待确认" },
    ineligible: { cls: "red", text: "不可报" },
  };
  const item = map[verdict || ""] || { cls: "gray", text: label || "未判定" };
  return <span className={`badge ${item.cls}`}>{label || item.text}</span>;
}

export function DeadlineBadge({ days }: { days?: number | null }) {
  if (days === undefined || days === null) return null;
  if (days < 0) return <span className="badge red">已截止</span>;
  if (days <= 3) return <span className="badge amber">剩 {days} 天</span>;
  if (days <= 7) return <span className="badge gray">剩 {days} 天</span>;
  return null;
}

export function JobCard({ job, verdict }: { job: Job; verdict?: { verdict?: string; label?: string } }) {
  return (
    <Link to={`/jobs/${job.id}`} className="job-card job-card-link">
      <div className="spread">
        <h3 className="job-title">{job.title}</h3>
        <div className="row">
          {verdict?.verdict ? (
            <VerdictBadge verdict={verdict.verdict} label={verdict.label} />
          ) : null}
          <span className="job-open">查看岗位 →</span>
        </div>
      </div>
      <div className="job-meta">
        {job.company}
        {job.company_nature ? ` · ${job.company_nature}` : ""}
        {job.city ? ` · ${job.city}` : job.province ? ` · ${job.province}` : ""}
      </div>
      <div className="job-tags">
        {job.degree_text && <span className="chip">{job.degree_text}</span>}
        {job.position_type && <span className="chip">{job.position_type}</span>}
        {job.grad_year && <span className="chip">{job.grad_year} 届</span>}
        {job.major_text && (
          <span className="chip" title={job.major_text}>
            {job.major_text.length > 24 ? `${job.major_text.slice(0, 24)}…` : job.major_text}
          </span>
        )}
        <span className="chip">{job.deadline_text || "截止未写"}</span>
      </div>
    </Link>
  );
}

export function RuleRow({ rule }: { rule: Rule }) {
  const icon = rule.result === "pass" ? "✓" : rule.result === "fail" ? "✗" : "?";
  const cls =
    rule.result === "pass" ? "rule-pass" : rule.result === "fail" ? "rule-fail" : "rule-unknown";
  return (
    <tr>
      <td>
        <span className={`rule-icon ${cls}`}>{icon}</span>
        {rule.dimension}
      </td>
      <td>{rule.requirement || "—"}</td>
      <td>{rule.user || "—"}</td>
      <td className="small muted">{rule.note || ""}</td>
    </tr>
  );
}

export function EligibilityTable({ data }: { data: Eligibility }) {
  return (
    <div>
      <div className="spread" style={{ marginBottom: 8 }}>
        <div className="row">
          <VerdictBadge verdict={data.verdict} label={data.verdict_label} />
          <span className="small muted">{data.summary}</span>
        </div>
        {typeof data.days_left === "number" && <DeadlineBadge days={data.days_left} />}
      </div>
      <table className="table">
        <thead>
          <tr>
            <th style={{ width: 110 }}>维度</th>
            <th style={{ width: 180 }}>岗位要求</th>
            <th style={{ width: 130 }}>你的情况</th>
            <th>说明</th>
          </tr>
        </thead>
        <tbody>
          {data.rules.map((rule) => (
            <RuleRow key={rule.id + rule.dimension} rule={rule} />
          ))}
        </tbody>
      </table>
      <div className="small muted" style={{ marginTop: 10 }}>
        岗位卡片未提供：{data.caveats.join("、")}。这些维度需核对原公告，系统不会替你猜测。
      </div>
      {data.source_url && (
        <div className="small" style={{ marginTop: 6 }}>
          依据：
          <a href={data.source_url} target="_blank" rel="noopener noreferrer">
            原始岗位页面
          </a>
          {data.evidence_fetched_at ? `（抓取于 ${data.evidence_fetched_at.slice(0, 19)}）` : ""}
        </div>
      )}
    </div>
  );
}

export function CitationChips({ items }: { items: Citation[] }) {
  if (!items?.length) return null;
  return (
    <details className="citations-box">
      <summary className="cite-summary">依据 {items.length} 条 · 点击展开</summary>
      <div className="citations">
        {items.map((c, i) => (
          <a
            key={`${c.job_id}-${c.field}-${i}`}
            className="cite"
            href={c.source_url || "#"}
            target="_blank"
            rel="noopener noreferrer"
            title={`${c.field_label || c.field}：${c.value}`}
          >
            {c.field_label || c.field} · {String(c.value).slice(0, 18)}
          </a>
        ))}
      </div>
    </details>
  );
}

export function ErrorBox({ message }: { message?: string | null }) {
  if (!message) return null;
  return <div className="error">{message}</div>;
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="empty">{children}</div>;
}
