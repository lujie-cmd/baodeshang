export type Job = {
  id: string;
  title: string;
  company: string;
  company_nature?: string | null;
  degree_text?: string | null;
  degree_level?: number | null;
  major_text?: string | null;
  major_list?: string[];
  grad_year?: number | null;
  position_type?: string | null;
  city?: string | null;
  province?: string | null;
  location_text?: string | null;
  deadline_at?: string | null;
  deadline_text?: string | null;
  published_at?: string | null;
  source_badge?: string | null;
  detail_url: string;
  first_seen_at?: string;
  last_seen_at?: string;
};

export type Rule = {
  id: string;
  dimension: string;
  result: "pass" | "fail" | "unknown";
  requirement?: string | null;
  user?: string | null;
  note?: string | null;
  days_left?: number;
  urgent?: boolean;
  evidence?: { field?: string; value?: unknown; source?: string } | null;
};

export type Eligibility = {
  job_id: string;
  verdict: "eligible" | "ineligible" | "needs_review";
  verdict_label: string;
  summary: string;
  rules: Rule[];
  blockers: string[];
  unknowns: string[];
  caveats: string[];
  days_left?: number | null;
  source_url?: string;
  evidence_fetched_at?: string;
  engine?: string;
};

export type ScoreComponent = {
  name: string;
  weight: number;
  score: number;
  note: string;
};

export type Scoring = {
  total: number;
  max: number;
  components: ScoreComponent[];
  note: string;
};

export type JobDetail = {
  job: Job;
  eligibility: Eligibility;
  scoring: Scoring;
  profile_filled: boolean;
};

export type Citation = {
  job_id: string;
  field: string;
  field_label?: string;
  value: string;
  claim?: string;
  source_url?: string;
  fetched_at?: string;
};

export type ChatJob = {
  id: string;
  title: string;
  company: string;
  company_nature?: string;
  city?: string;
  degree_text?: string;
  major_text?: string;
  position_type?: string;
  deadline_text?: string;
  detail_url: string;
  verdict?: string;
  verdict_label?: string;
  summary?: string;
  unknowns?: string[];
  score?: number;
};

export type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  jobs?: ChatJob[];
  pending?: boolean;
  notice?: string;
};

export type Profile = {
  education?: {
    degree?: string;
    school?: string;
    major?: string;
    major_category?: string;
    graduation_year?: number;
    status?: string;
  };
  politics?: string;
  language?: { cet4?: number | null; cet6?: number | null };
  preferences?: { cities?: string[]; natures?: string[] };
  skills?: string[];
  source?: string;
  updated_at?: string;
};

export type TrackerItem = {
  job_id: string;
  status: string;
  note?: string;
  updated_at: string;
  title?: string;
  company?: string;
  city?: string;
  deadline_text?: string;
  detail_url?: string;
  position_type?: string;
  degree_text?: string;
};

export type Stats = {
  total: number;
  by_type: Record<string, number>;
  by_nature: Record<string, number>;
  by_province: Record<string, number>;
  fetched_at?: string;
  first_seen_at?: string;
};

export type ResumeExtract = {
  basic?: { name?: string; phone?: string; email?: string; city?: string };
  education?: {
    school?: string;
    major?: string;
    degree?: string;
    graduation_year?: number | null;
    status?: string;
  };
  politics?: string | null;
  language?: { cet4?: number | null; cet6?: number | null };
  skills?: string[];
  certificates?: string[];
};
