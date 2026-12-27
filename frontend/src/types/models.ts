export type Dataset = {
  id: string;
  name: string;
  rows_count: number;
  origin: string;
  source: string;
  headers: string[];
  mapping: Record<string, string>;
};
export type Row = {
  dataset_id: string;
  record_id: string;
  display_name: string;
  segment: string;
  city: string;
  cnpj: string | null;
  stage: string;
  website_status: string;
  raw?: Record<string, string>;
  evidence?: Evidence;
};
export type Evidence = {
  website_status: string;
  website_url: string | null;
  candidate_website_url: string | null;
  registry_url: string | null;
  website_evidence: string;
  collected_on: string;
};
export type Stats = {
  total: number;
  segments: { name: string; count: number }[];
  pipeline: Record<string, number>;
  evidence: Record<string, number>;
  researched: number;
};
export type Service = {
  scope_status?: string;
  id: string;
  name: string;
  family: string;
  problem: string;
  deliverables: string[];
  pricing_model: string;
  prerequisites: string[];
  exclusions: string[];
};
export type Preview = {
  headers: string[];
  rows_count: number;
  blank_rows_skipped: number;
  mapping: Record<string, string | null>;
  preview: Record<string, string>[];
  profile: { name: string; populated: number; distinct_nonempty: number }[];
};
export type Diagnosis = {
  status: string;
  mode: string;
  reason?: string;
  score: number | null;
  coverage_pct: number;
  hypothesis?: string;
  question?: string;
  next_action?: string;
  trace: string[];
  agent_telemetry?: {
    status: string;
    max_steps: number;
    calls: {
      tool: string;
      arguments: Record<string, string>;
      status: string;
      duration_ms: number;
      result_count: number;
    }[];
    inference: {
      step: number;
      status: string;
      duration_ms: number;
      prompt_tokens: number | null;
      output_tokens: number | null;
    }[];
    api_cost_brl: number;
    local_compute_cost_brl: number | null;
  } | null;
  facts: { id: string; text: string; source: string; status?: string }[];
  sources: { id: string; title: string; principle: string }[];
  service_options: {
    id: string;
    name: string;
    problem: string;
    deliverables: string[];
    prerequisites: string[];
  }[];
  draft: string | null;
  proposal: { title: string; conditions: string; deliverables: string } | null;
};
export type Ask = {
  mode: string;
  answer: string;
  items?: Row[];
  stats?: Stats;
  values?: { name: string; count: number }[];
  total?: number;
  source: string;
};
export type Health = {
  version?: string;
  branding_semantic_configured?: boolean;
  llm_configured: boolean;
  web_configured: boolean;
  database: string;
  workspace_mode: string;
  semantic_configured: boolean;
};
