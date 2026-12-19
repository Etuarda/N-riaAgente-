export const STAGES: Record<string, string> = {
  novo: "Novo",
  pesquisa: "Em pesquisa",
  qualificado: "Qualificado",
  contatado: "Contatado",
  reuniao: "Reunião",
  proposta: "Proposta",
  ganho: "Ganho",
  perdido: "Perdido",
  nao_contatar: "Não contatar",
};
export const EVID: Record<string, string> = {
  verified_cnpj: "Vínculo CNPJ",
  corroborated_address: "Vínculo endereço",
  candidate_brand: "Site candidato",
  not_confirmed: "Inconclusivo",
  not_researched: "Não pesquisado",
};
export const DIMS: Record<string, string> = {
  fit: "Adequação ao perfil",
  problem: "Problema comprovado",
  priority: "Prioridade declarada",
  viability: "Viabilidade",
  channel: "Canal apropriado",
};
export const num = (v: number) => v.toLocaleString("pt-BR");
export function err(e: unknown) {
  return e instanceof Error ? e.message : String(e);
}
