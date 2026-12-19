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
export type SalesReply = {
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
