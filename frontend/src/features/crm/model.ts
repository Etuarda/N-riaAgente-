import type { Service } from "../../types/models";
export type Profile = {
  whatsapp: string;
  instagram: string;
  observation: string;
  source: string;
  whatsapp_permission: boolean;
  instagram_permission: boolean;
  permission_source: string;
};
export type Fields = {
  name: string;
  company: string;
  segment: string;
  service_id: string;
  profile: Profile;
};
export type Contact = Fields & {
  id: string;
  stage: string;
  objection: string;
  next_action: string;
  due_at: string | null;
  source_dataset: string;
  source_record: string;
  revision: number;
  updated_at: string;
};
export type Candidate = {
  dataset_id: string;
  record_id: string;
  display_name: string;
  segment: string;
  dataset_name: string;
  stage: string;
};
export type Event = {
  id: string;
  stage: string;
  channel: string;
  note: string;
  objection: string;
  created_at: string;
  schedule: string;
};
export type Guide = {
  status: string;
  reason?: string;
  draft?: string;
  service?: Service;
  differential?: string;
  steps?: string[];
  focus?: string;
  context?: string;
  context_source?: string;
  next_action?: string;
  caution?: string;
  sources?: {
    id: string;
    title: string;
    principle: string;
    references: string[];
  }[];
};
export const stages = [
  "contatado",
  "qualificado",
  "reuniao",
  "proposta",
  "ganho",
  "perdido",
  "nao_contatar",
];
export const objections: Record<string, string> = {
  none: "Não informada",
  price: "Investimento / preço",
  time: "Tempo de implementação",
  trust: "Confiança / segurança",
  provider: "Fornecedor atual",
  priority: "Não é prioridade",
  refusal: "Recusa / não contatar",
};
export const channels: Record<string, string> = {
  whatsapp: "WhatsApp",
  instagram: "Instagram",
  phone: "Telefone",
  meeting: "Reunião",
  email: "E-mail",
  other: "Outro",
};
export const empty = (): Fields => ({
  name: "",
  company: "",
  segment: "",
  service_id: "",
  profile: {
    whatsapp: "",
    instagram: "",
    observation: "",
    source: "",
    whatsapp_permission: false,
    instagram_permission: false,
    permission_source: "",
  },
});
export const fmt = (date: string | null) =>
  date
    ? new Date(date).toLocaleString("pt-BR", {
        dateStyle: "short",
        timeStyle: "short",
      })
    : "Sem data";
export const isClosed = (stage: string) =>
  stage === "nao_contatar" || stage === "perdido";
