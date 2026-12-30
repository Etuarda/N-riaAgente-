export type Brand = {
  id: string;
  name: string;
  objective: string;
  crm_contact_id: string;
  revision: number;
  created_at: string;
  updated_at: string;
};
export type Evidence = {
  id: string;
  kind: string;
  title: string;
  content: string;
  source: string;
  captured_on: string | null;
  supersedes_id: string;
  created_at: string;
};
export type BrandSource = {
  id: string;
  title: string;
  principle: string;
  references: {
    reference_id: string;
    title: string;
    author: string;
    url: string | null;
    basis: string;
  }[];
};
export type Criterion = {
  criterion_id: string;
  label: string;
  weight: number;
  evidence_requirements: string[];
  anchors: Record<string, string>;
  card_ids: string[];
};
export type Assessment = {
  criterion_id: string;
  rating: number | null;
  evidence_ids: string[];
  justification: string;
  confirmed: boolean;
  not_applicable: boolean;
};
export type Rubric = {
  version: string;
  minimum_coverage: number;
  minimum_evaluated_criteria: number;
  criteria: Criterion[];
};
export type Finding = {
  kind: "declared" | "observed" | "hypothesis";
  title: string;
  detail: string;
  evidence_ids: string[];
  card_id: string;
};
export type Report = {
  type: string;
  status: string;
  summary: string;
  approach: string;
  retrieval_mode: string;
  evidence: {
    evidence_id: string;
    title: string;
    kind: string;
    excerpt: string;
    source: string;
    captured_on: string | null;
    classification: string;
  }[];
  findings: Finding[];
  priorities: {
    priority: string;
    title: string;
    detail: string;
    evidence_ids: string[];
    card_id: string;
  }[];
  proposal: {
    label: string;
    text: string;
    evidence_ids: string[];
    card_id: string;
  }[];
  rubric: {
    version: string;
    score: number | null;
    coverage: number;
    evaluated_criteria: number;
    meaning: string;
    grading: string;
    criteria: (Criterion & {
      rating: number | null;
      justification: string;
      status: string;
      evidence_ids: string[];
    })[];
  };
  sources: BrandSource[];
  reference_policy: string;
  evidence_ids: string[];
};
export type Audit = {
  id: string;
  question: string;
  mode: "audit" | "strategy";
  revision: number;
  status: "draft" | "approved";
  created_at: string;
  approved_at: string | null;
  result: Report;
};
export type BrandDetail = Brand & { evidence: Evidence[]; audits: Audit[] };
export type Handoff = {
  brand_id?: string;
  crm_contact_id: string;
  question: string;
  audit_id: string;
  sent: false;
};
export const evidenceKinds: Record<string, string> = {
  briefing: "Briefing / oferta / público",
  bio: "Bio do perfil",
  headline: "Headline / chamada",
  page_text: "Texto de página (recorte)",
  site: "Texto de site",
  description: "Descrição de peça visual",
  visual_description: "Descrição visual detalhada",
  reference: "Referência de direção de arte",
  feedback: "Relato de cliente",
  competitor: "Material de alternativa / concorrente",
  approved_guide: "Guia aprovado",
  catalog: "Catálogo / oferta",
  diagnosis: "Diagnóstico fornecido",
  journey: "Fluxo / jornada descrita",
  metrics: "Métricas fornecidas",
  pasted_text: "Outro texto",
};
