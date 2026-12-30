// Read-only navigation and prefill registry. No action executes a write or sends a message.
export const guideActions = {
  overview: {
    label: "Visão geral",
    description: "Acompanhe os indicadores da base ativa.",
  },
  records: {
    label: "Explorar registros",
    description: "Selecione uma empresa e abra o diagnóstico.",
  },
  csv: {
    label: "Importar CSV",
    description: "Escolha o arquivo e revise a importação antes de confirmar.",
  },
  crm: {
    label: "Abrir CRM",
    description: "Selecione o contato para acompanhar o relacionamento.",
  },
  pipeline: {
    label: "Acompanhar pipeline",
    description: "Veja as etapas registradas na base ativa.",
  },
  knowledge: {
    label: "Consultar conhecimento",
    description: "Explore as fontes e referências do playbook.",
  },
  data: {
    label: "Consultar base",
    description: "Faça perguntas sobre a base de empresas selecionada.",
  },
  brand: {
    label: "Projetos de marca",
    description: "Escolha uma marca para vincular CRM, base e evidências.",
  },
  diagnosis: {
    label: "Diagnóstico 360°",
    description: "Selecione uma marca e avalie os serviços com evidências.",
  },
  metrics: {
    label: "Metas e métricas",
    description:
      "Selecione uma marca e acompanhe valores registrados, fontes e metas.",
  },
  plan: {
    label: "Planejamento mensal",
    description: "Escolha uma marca para organizar entregas e materiais.",
  },
  whatsapp: {
    label: "Importar conversa do WhatsApp",
    description:
      "Selecione o contato e revise a importação TXT/ZIP. Não há envio automático.",
  },
  sales: {
    label: "Copiloto comercial",
    description:
      "Revise a pergunta e o contexto antes de consultar o RAG comercial.",
  },
} as const;

export type GuideAction = keyof typeof guideActions;
export type GuideCommand = { action: GuideAction; question?: string };
export type GuideRequest = GuideCommand & { id: number };

const normalized = (text: string) =>
  text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();

// Explicit operational intents take priority; domain questions remain with the commercial agent.
export function resolveGuideIntent(input: string): GuideCommand {
  const q = normalized(input);
  const nav =
    /^(?:como (?:eu )?|quero |preciso |me (?:leve|mostre|ajude a) |(?:abrir?|ir para|acessar?|mostrar?|onde|ver|consultar?|cadastrar?|criar?|importar?|acompanhar?)\b)/.test(
      q,
    );
  if (
    /(?:import|upload|anex|carreg).*(?:conversa|historico|whatsapp|txt|zip)/.test(
      q,
    ) ||
    /(?:conversa|historico|whatsapp).*(?:import|upload|txt|zip)/.test(q)
  )
    return { action: "whatsapp" };
  if (/(?:import|upload|anex|carreg).*(?:csv|planilha|base de dados)/.test(q))
    return { action: "csv" };
  if (
    /^(?:painel|visao geral|inicio|dashboard)$/.test(q) ||
    (nav && /(?:visao geral|dashboard)/.test(q))
  )
    return { action: "overview" };
  if (
    /^(?:crm|contatos|carteira)$/.test(q) ||
    (nav &&
      /(?:\bcrm\b|(?:cadastr|list|ver|abrir|acess).*(?:contato|cliente))/.test(
        q,
      ) &&
      !/mensagem|abordagem|obje[cç][aã]o/.test(q))
  )
    return { action: "crm" };
  if (
    /^(?:pipeline|funil)$/.test(q) ||
    (nav && /(?:pipeline|funil comercial)/.test(q))
  )
    return { action: "pipeline" };
  if (
    /^(?:registros|empresas)$/.test(q) ||
    (nav && /(?:registros|explorar.*base|buscar.*empresa)/.test(q))
  )
    return { action: "records" };
  if (
    /^(?:conhecimento|fontes|referencias|playbook)$/.test(q) ||
    (nav &&
      /(?:base de conhecimento|playbook|referencias bibliograficas)/.test(q))
  )
    return { action: "knowledge" };
  if (/^(?:consultar base|consulta de dados)$/.test(q))
    return { action: "data" };
  if (
    /^(?:diagnostico 360°?|diagnostico da marca)$/.test(q) ||
    (nav && /diagnostico.*(?:360|da marca|do projeto)/.test(q))
  )
    return { action: "diagnosis" };
  if (
    /^(?:metricas|metas|indicadores|metas e metricas)$/.test(q) ||
    (nav && /(?:metas|metricas|indicadores).*(?:marca|projeto)/.test(q))
  )
    return { action: "metrics" };
  if (
    /^(?:planejamento|planejamento mensal)$/.test(q) ||
    (nav && /planejamento.*(?:mensal|da marca|do projeto)/.test(q))
  )
    return { action: "plan" };
  if (
    /^(?:branding|marcas|projetos|projetos de marca)$/.test(q) ||
    (nav &&
      /(?:abrir|acessar|cadastrar|criar|selecionar).*(?:marca|projeto)/.test(
        q,
      ) &&
      !/mensagem|conteudo|site|post/.test(q))
  )
    return { action: "brand" };
  if (/^(?:chat comercial|copiloto comercial|assistente comercial)$/.test(q))
    return { action: "sales" };
  return { action: "sales", question: input.trim() };
}
