export type Reference = {
  reference_id: string;
  author: string;
  title: string;
  url: string;
  basis: string;
  ingested_full_text: boolean;
};
export type Source = {
  id: string;
  title: string;
  principle: string;
  references: Reference[];
};
export type CommercialState = {
  stage: string;
  objection: string;
  service_id: string;
  revision: number;
  followup_pending: boolean;
  due_at: string | null;
  blocked: boolean;
  hold: { signal: "refusal" | "review"; created_at: string } | null;
  last_event: {
    stage: string;
    channel: string;
    objection: string;
    created_at: string;
  } | null;
  source: string;
};
export type SalesReply = {
  intent?: string;
  historical?: boolean;
  brand_context?: {
    brand_id: string;
    name: string;
    objective: string;
    segment: string;
    coverage: number;
    total: number;
    facts: string[];
    evidence_count: number;
  };
  context_used?: { sector: string; service: string; tone: string };
  conversation_revision?: string;
  evidence?: {
    message_id: string;
    occurred_at: string;
    excerpt: string;
    service_id: string;
  }[];
  suggested_assets?: {
    dimension: string;
    presence: "present" | "absent" | "review";
    message_id: string;
    occurred_at: string;
    excerpt: string;
  }[];
  suggested_services?: { id: string; name: string; status: string }[];
  commercial_state?: CommercialState | null;
  corpus_mode?: string;
  discovery?: {
    stage: string;
    coverage: number;
    accounting: string;
    recommendations: { service_id: string; name: string; reason: string }[];
  };
  contact_signal?: "none" | "refusal" | "review";
  status: string;
  answer: string;
  draft: string;
  recommendations: { card_id: string; text: string }[];
  draft_card_ids: string[];
  sources: Source[];
  mode: string;
  model_status?: string;
  next_question: string;
  reference_policy?: string;
  crm_contact_id?: string;
  retrieval_mode?: string;
};
export type Turn = {
  id: number;
  question: string;
  response: SalesReply;
  channel: Channel;
};
export type Channel = "whatsapp" | "instagram" | "email" | "other";
