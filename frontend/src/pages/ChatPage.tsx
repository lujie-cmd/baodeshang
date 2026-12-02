import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, streamChat } from "../api";
import { CitationChips, DeadlineBadge, VerdictBadge } from "../components";
import type { ChatJob, ChatMessage, Profile } from "../types";

function RichText({ text }: { text: string }) {
  return (
    <>
      {text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong key={i}>{part.slice(2, -2)}</strong>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </>
  );
}

const STARTERS = [
  "我是 2027 届数据科学本科，CET-4，想回成都，能报什么？",
  "这周有哪些要截止的央国企岗位？",
  "帮我看看中国原子能的财务岗我能不能报",
  "推荐几个适合会计专业的校招岗位",
];

const SENIOR_STARTERS = [
  "我已毕业两年，有哪些社招岗位适合我？",
  "帮我看看我的经历能投什么岗位",
  "这周有哪些社招岗位要截止？",
  "我的专业能投哪些央企社招？",
];

function introText(fresh: Freshness | null): string {
  if (fresh?.category === "往届") {
    return `我是「报得上」。你已不属于应届生（${fresh.graduation_year} 届），校招/实习岗位通常不能报名，我会优先为你匹配**社招**岗位，并逐条说明依据。\n\n如果你想核对简历或修改毕业信息，可以先去「我的画像」。`;
  }
  return "我是「报得上」。告诉我你的学历、专业、毕业年份和意向城市，我会从职点迷津的岗位库里挑出**你真正能报名**的央国企校招/实习，并给出逐条依据。\n\n你也可以先去「我的画像」上传简历。";
}

type Freshness = {
  category: string;
  label: string;
  note: string;
  campus: boolean | null;
  graduation_year?: number | null;
};

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: "assistant", content: introText(null) },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [llm, setLlm] = useState<boolean | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [fresh, setFresh] = useState<Freshness | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api<{ profile: Profile; freshness?: Freshness }>("/profile")
      .then((d) => {
        setProfile(d.profile);
        setFresh(d.freshness || null);
      })
      .catch(() => {});
  }, []);

  // 切页/刷新后恢复当前会话的对话与岗位卡片
  useEffect(() => {
    api<{
      items: Array<{
        role: string;
        content: string;
        citations?: ChatMessage["citations"];
        jobs?: ChatMessage["jobs"];
      }>;
    }>("/chat")
      .then((d) => {
        if (d.items?.length) {
          setMessages(
            d.items.map((m) => ({
              role: m.role === "user" ? ("user" as const) : ("assistant" as const),
              content: m.content,
              citations: m.citations || [],
              jobs: m.jobs || [],
            }))
          );
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  useEffect(() => {
    if (!fresh) return;
    setMessages((ms) =>
      ms.length === 1 && ms[0].role === "assistant"
        ? [{ ...ms[0], content: introText(fresh) }]
        : ms
    );
  }, [fresh]);

  const patchLast = (fn: (m: ChatMessage) => ChatMessage) =>
    setMessages((ms) => ms.map((m, i) => (i === ms.length - 1 ? fn(m) : m)));

  async function send(text?: string) {
    const value = (text ?? input).trim();
    if (!value || busy) return;
    setBusy(true);
    setInput("");
    setMessages((ms) => [
      ...ms,
      { role: "user", content: value },
      { role: "assistant", content: "", pending: true },
    ]);

    try {
      await streamChat(value, {
        onMeta: (d) => {
          setLlm(d.llm);
          if (d.freshness) setFresh(d.freshness);
          patchLast((m) => ({ ...m, jobs: d.jobs, notice: d.notice }));
        },
        onDelta: (t) => patchLast((m) => ({ ...m, content: m.content + t })),
        onCitations: (items) => patchLast((m) => ({ ...m, citations: items })),
        onNotice: (n) =>
          patchLast((m) => ({ ...m, notice: [m.notice, n].filter(Boolean).join("；") })),
        onError: (e) => patchLast((m) => ({ ...m, content: `${m.content}\n\n[出错] ${e}` })),
        onDone: () => patchLast((m) => ({ ...m, pending: false })),
      });
    } catch (err: any) {
      patchLast((m) => ({ ...m, content: m.content || `请求失败：${err.message}`, pending: false }));
    } finally {
      setBusy(false);
      patchLast((m) => ({ ...m, pending: false }));
    }
  }

  const edu = profile?.education;
  const profileLine = [
    edu?.degree,
    edu?.major,
    edu?.graduation_year ? `${edu.graduation_year} 届` : "",
    edu?.status,
  ]
    .filter(Boolean)
    .join(" · ");
  const starters = fresh?.category === "往届" ? SENIOR_STARTERS : STARTERS;

  return (
    <div className="page narrow">
      <div className="topbar">
        <div>
          <h1>和报得上聊聊</h1>
          <div className="sub">
            {profileLine ? (
              <>
                当前画像：{profileLine} · <Link to="/profile">修改</Link>
              </>
            ) : (
              <>
                还没填画像 · <Link to="/profile">去填写/上传简历</Link>
              </>
            )}
          </div>
        </div>
        <div className="row">
          {llm === false && <span className="badge amber">规则模式（未配置模型 key）</span>}
          {llm === true && <span className="badge green">模型已连接</span>}
        </div>
      </div>

      {fresh && fresh.category !== "未知" && (
        <div
          className={fresh.category === "往届" ? "error" : "notice"}
          style={{ marginBottom: 14 }}
        >
          <div className="spread">
            <strong>应届身份：{fresh.label}</strong>
            {fresh.campus === false && (
              <span className="badge red">校招/实习不可报</span>
            )}
            {fresh.campus === null && <span className="badge amber">需确认</span>}
          </div>
          <div className="small" style={{ marginTop: 2 }}>
            {fresh.note}
          </div>
        </div>
      )}

      <div>
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="avatar">{m.role === "user" ? "你" : "报"}</div>
            <div className="bubble">
              <div className="content">
                {m.content ? <RichText text={m.content} /> : m.pending ? <span className="spinner" /> : ""}
              </div>
              {m.notice && <div className="notice small" style={{ marginTop: 8 }}>{m.notice}</div>}
              {!!m.jobs?.length && (
                <div className="job-list" style={{ marginTop: 12 }}>
                  {m.jobs.map((job: ChatJob) => (
                    <Link
                      to={`/jobs/${job.id}`}
                      className="job-card job-card-link"
                      key={job.id}
                    >
                      <div className="spread">
                        <h3 className="job-title">{job.title}</h3>
                        <div className="row">
                          {typeof job.score === "number" && (
                            <span className="badge gray">匹配 {job.score}</span>
                          )}
                          <VerdictBadge verdict={job.verdict} label={job.verdict_label} />
                          <span className="job-open">查看岗位 →</span>
                        </div>
                      </div>
                      <div className="job-meta">
                        {job.company}
                        {job.company_nature ? ` · ${job.company_nature}` : ""}
                        {job.city ? ` · ${job.city}` : ""}
                      </div>
                      <div className="job-tags">
                        {job.degree_text && <span className="chip">{job.degree_text}</span>}
                        {job.major_text && <span className="chip">{job.major_text}</span>}
                        <span className="chip">{job.deadline_text || "截止未写"}</span>
                        {!!job.unknowns?.length && (
                          <span className="chip">待确认：{job.unknowns.join("、")}</span>
                        )}
                      </div>
                    </Link>
                  ))}
                </div>
              )}
              {!!m.citations?.length && <CitationChips items={m.citations} />}
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </div>

      {messages.length <= 1 && (
        <div className="row" style={{ marginBottom: 12 }}>
          {starters.map((s) => (
            <button key={s} className="chip" onClick={() => send(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="composer">
        <div className="box">
          <textarea
            value={input}
            placeholder={
              fresh?.category === "往届"
                ? "例如：我已毕业两年，有哪些社招岗位适合我？"
                : "例如：我是 2027 届会计学本科，想回成都，能报什么？"
            }
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
            rows={2}
          />
          <button className="btn btn-primary" onClick={() => send()} disabled={busy || !input.trim()}>
            {busy ? <span className="spinner" /> : "发送"}
          </button>
        </div>
        <div className="tiny muted" style={{ marginTop: 6 }}>
          回答只基于岗位卡片字段；党员、四六级、年龄等需核对原公告。不会代替你投递。
        </div>
      </div>

      <div className="footer-note">
        数据来源：职点迷津公开页面（快照）。每条岗位附原链接；报名资格与截止日期以原始公告为准。
      </div>
    </div>
  );
}
