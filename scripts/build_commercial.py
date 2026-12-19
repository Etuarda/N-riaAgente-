import json, csv, collections, pathlib

D = pathlib.Path(__file__).resolve().parents[1] / "data"


def put(name, data):
    (D / name).write_text(json.dumps(data, ensure_ascii=False, indent=2))


services = [
    (
        "PD-01",
        "Presença Digital",
        "Site e landing page",
        "Apresentar oferta e oferecer caminho de contato",
        [
            "Página responsiva",
            "CTA de contato",
            "SEO técnico básico",
            "Analytics mediante consentimento/configuração",
            "Treinamento e documentação",
        ],
        ["Domínio/hospedagem e material aprovado", "Oferta e público definidos"],
        ["Branding, mídia paga, conteúdo recorrente, promessa de vendas"],
        "implantação + suporte opcional",
    ),
    (
        "PD-02",
        "Presença Digital",
        "Descoberta local e mensuração",
        "Facilitar descoberta e medir ações",
        [
            "Auditoria SEO local",
            "Ajustes técnicos",
            "Orientação para Perfil da Empresa elegível",
            "Mapa de eventos",
        ],
        ["Acesso autorizado", "Perfil elegível e ativos do cliente"],
        ["Posição garantida em buscas", "Avaliações artificiais"],
        "projeto + suporte opcional",
    ),
    (
        "CD-01",
        "Captação Digital",
        "Estrutura de captação",
        "Coletar solicitações e organizar o retorno",
        [
            "Landing de campanha",
            "Formulário minimizado",
            "Eventos",
            "Registro de lead",
            "Integração definida",
        ],
        [
            "Oferta validada",
            "Responsável por atendimento",
            "Base legal e finalidade definidas",
        ],
        ["Gestão de tráfego", "Garantias de volume"],
        "implantação + manutenção",
    ),
    (
        "CD-02",
        "Captação Digital",
        "CRM e jornada de atendimento",
        "Organizar solicitações, estágio e próximos passos",
        [
            "Pipeline",
            "Campos de qualificação",
            "Lembretes internos",
            "Relatório de funil",
            "Treinamento",
        ],
        ["Processo comercial mapeado", "Responsáveis", "Permissões de dados"],
        ["Disparo em massa", "Contato sem autorização", "Vendas garantidas"],
        "implantação + manutenção",
    ),
    (
        "OI-01",
        "Operação Inteligente",
        "Integrações e automação",
        "Reduzir retrabalho mensurável",
        [
            "Mapeamento do fluxo",
            "Integração via APIs autorizadas",
            "Log de falhas",
            "Teste e contingência",
        ],
        [
            "APIs/credenciais autorizadas",
            "Dono do processo",
            "Volume e regra definidos",
        ],
        ["Automação irreversível sem aprovação", "Acesso indevido"],
        "descoberta + orçamento",
    ),
    (
        "OI-02",
        "Operação Inteligente",
        "IA supervisionada e RAG",
        "Apoiar decisões com conhecimento e evidências",
        [
            "Corpus autorizado",
            "Recuperação e fontes",
            "Guardrails",
            "Avaliações",
            "Revisão humana",
        ],
        ["Dados autorizados", "Casos de uso e critérios", "Validação de risco"],
        ["Treinar com dados pessoais sem autorização", "Respostas garantidas"],
        "descoberta + orçamento",
    ),
    (
        "OI-03",
        "Operação Inteligente",
        "Dashboards e sistemas sob medida",
        "Unificar dados e apoiar decisão",
        [
            "Modelagem",
            "API/aplicação conforme escopo",
            "Indicadores definidos",
            "QA e documentação",
        ],
        [
            "Dados e processos identificados",
            "Requisitos e acessos",
            "Critérios de aceitação",
        ],
        ["Escopo ilimitado", "Indicadores inventados"],
        "descoberta + orçamento",
    ),
]
put(
    "catalog.json",
    [
        dict(
            id=i,
            family=f,
            name=n,
            problem=p,
            deliverables=d,
            prerequisites=q,
            exclusions=e,
            pricing_model=m,
            price_brl=None,
            price_status="quote_required",
            scope_status="approved_working_scope",
            source="Notion: arquitetura de marcas v1; aprovação da abordagem em 19/12/2026",
            source_url="https://app.notion.com/p/41e1d4f4692281619686cf735308fc5e",
        )
        for i, f, n, p, d, q, e, m in services
    ],
)
put(
    "icp.json",
    [
        dict(
            id="ICP-01",
            name="Especialistas prestadores de serviço",
            priority=1,
            sections=["M", "P", "Q", "S"],
            conditions=[
                "Oferta validada",
                "Responsável comercial",
                "Objetivo de descoberta ou atendimento declarado",
            ],
            disqualifiers=[
                "Demanda não relacionada",
                "Restrição ética não resolvida",
                "Ausência de autorização de contato",
            ],
            recommended=["PD-01", "CD-01", "CD-02"],
            status="hypothesis_to_validate",
        ),
        dict(
            id="ICP-02",
            name="Pequenos negócios locais",
            priority=2,
            sections=["G", "I", "R", "S", "F", "L"],
            conditions=[
                "Venda ou orçamento recorrente",
                "Responsável por retorno",
                "Necessidade comprovada de organização ou descoberta",
            ],
            disqualifiers=[
                "Somente intenção inferida do CNAE",
                "Escopo fora de capacidade",
            ],
            recommended=["PD-01", "PD-02", "CD-01", "CD-02"],
            status="hypothesis_to_validate",
        ),
        dict(
            id="ICP-03",
            name="Empresas em digitalização",
            priority=3,
            sections=["A", "B", "C", "D", "E", "H", "J", "K", "N"],
            conditions=[
                "Fluxos manuais confirmados",
                "Sistemas com acesso autorizado",
                "Indicador de impacto e dono do processo",
            ],
            disqualifiers=[
                "Sem autorização de acesso",
                "Risco regulatório não tratado",
            ],
            recommended=["OI-01", "OI-02", "OI-03"],
            status="hypothesis_to_validate",
        ),
    ],
)
cards = {
    "A": (
        "Produção agropecuária",
        "Solicitações de produtos e distribuidores",
        "Como recebem pedidos e acompanham disponibilidade?",
        "PD-01,OI-01",
        "Tempo de resposta; pedidos rastreáveis",
    ),
    "B": (
        "Indústria extrativa",
        "Orçamentos B2B e atendimento técnico",
        "Como são encaminhados pedidos de orçamento e documentação?",
        "PD-01,CD-02",
        "Prazo de retorno; propostas",
    ),
    "C": (
        "Indústria de transformação",
        "Catálogo e relacionamento B2B",
        "O catálogo facilita solicitações de distribuidores?",
        "PD-01,CD-02,OI-01",
        "Solicitações qualificadas; prazo de retorno",
    ),
    "D": (
        "Energia e gás",
        "Orçamento e qualificação técnica",
        "Quais informações são necessárias antes de avaliar viabilidade?",
        "CD-01,CD-02",
        "Formulários completos; reuniões",
    ),
    "E": (
        "Água e resíduos",
        "Solicitação e rastreio de serviços",
        "Como acompanham solicitações e documentos operacionais?",
        "CD-02,OI-01",
        "Solicitações resolvidas; tempo",
    ),
    "F": (
        "Construção",
        "Captação de orçamento e visita",
        "Como registram interessados e orçamentos?",
        "CD-01,CD-02",
        "Orçamentos; visitas",
    ),
    "G": (
        "Comércio",
        "Descoberta de produtos e acompanhamento de contatos",
        "Como cliente consulta catálogo e recebe resposta?",
        "PD-01,CD-01,CD-02",
        "Contatos; conversão observada",
    ),
    "H": (
        "Transporte e armazenagem",
        "Cotação e status de serviço",
        "Quais dados entram na cotação e como acompanham pedidos?",
        "CD-01,OI-01",
        "Tempo de cotação; solicitações completas",
    ),
    "I": (
        "Alojamento e alimentação",
        "Reservas, pedidos e informações",
        "Como clientes consultam cardápio, reservas ou disponibilidade?",
        "PD-01,PD-02,CD-01",
        "Reservas; pedidos rastreáveis",
    ),
    "J": (
        "Informação e comunicação",
        "Solicitações B2B e integrações",
        "Quais canais e ferramentas são usados para registrar demanda?",
        "CD-02,OI-01",
        "Tempo de resposta; integrações",
    ),
    "K": (
        "Financeiro e seguros",
        "Atendimento com controle regulatório",
        "Quais etapas podem ser informatizadas sob revisão de conformidade?",
        "OI-01,OI-03",
        "Tempo operacional; erros",
    ),
    "L": (
        "Atividades imobiliárias",
        "Solicitações de imóveis e visitas",
        "Como qualificam interessados e agendam visitas?",
        "PD-01,CD-02",
        "Visitas; contatos qualificados",
    ),
    "M": (
        "Serviços profissionais",
        "Apresentação de especialidade e reuniões",
        "Como novos clientes conhecem a oferta e agendam?",
        "PD-01,CD-01,CD-02",
        "Reuniões; taxa de propostas",
    ),
    "N": (
        "Serviços administrativos",
        "Orçamento, locação e atendimento",
        "Como acompanham solicitações, disponibilidade e contratos?",
        "CD-02,OI-01",
        "Tempo de operação; retrabalho",
    ),
    "O": (
        "Administração pública",
        "Fluxos e informações institucionais",
        "Qual necessidade pública exige processo formal de contratação?",
        "OI-03",
        "Acessibilidade; tempo processual",
    ),
    "P": (
        "Educação",
        "Informação de cursos e matrícula",
        "Como acompanham interessados e inscrições?",
        "PD-01,CD-01,CD-02",
        "Inscrições; reuniões",
    ),
    "Q": (
        "Saúde e serviços sociais",
        "Agendamento e informação institucional",
        "Como tratam solicitações sem coletar dados sensíveis desnecessários?",
        "PD-01,CD-02",
        "Agendamentos; tempo de retorno",
    ),
    "R": (
        "Artes, cultura e lazer",
        "Agendamentos e informações de serviços",
        "Como registram reservas e interesse em eventos?",
        "PD-01,CD-01",
        "Reservas; consultas",
    ),
    "S": (
        "Outros serviços",
        "Informação, contato e agendamento",
        "Como o cliente encontra a oferta e agenda?",
        "PD-01,CD-02",
        "Agendamentos; taxa de resposta",
    ),
    "T": (
        "Serviços domésticos",
        "Oferta de serviço e permissões",
        "Existe atividade empresarial compatível e autorização para tratar contato?",
        "PD-01",
        "Solicitações autorizadas",
    ),
    "U": (
        "Organismos internacionais",
        "Contratação formal e informação",
        "Qual processo institucional e autorização existe?",
        "OI-03",
        "Prazo de atendimento",
    ),
}
cnt = collections.Counter(
    r["cnae_secao"] for r in csv.DictReader((D / "companies.csv").open(encoding="utf-8-sig"))
)
put(
    "segments.json",
    [
        dict(
            section=s,
            description=x[0],
            companies_in_sample=cnt[s],
            hypothesis=x[1],
            discovery_question=x[2],
            service_ids=x[3].split(","),
            possible_kpi=x[4],
            status="hypothesis_not_company_fact",
            restriction="Verificar evidência individual, autorização de contato, capacidade e normas do setor. Não imputar orçamento ou maturidade.",
        )
        for s, x in cards.items()
        if s in cnt
    ],
)
put(
    "market_references.json",
    [
        dict(
            id="MKT-01",
            source="CGI.br/NIC.br/Cetic.br TIC Empresas 2024",
            url="https://cetic.br/media/docs/publicacoes/2/20250512122204/tic_empresas_2024_livro_eletronico.pdf#page=63",
            metric="Posse de website entre empresas com internet",
            year=2024,
            values={"total_pct": 53, "pequenas_10_49_ocupados_pct": 49},
            scope="Brasil, população da pesquisa TIC Empresas; não extrapolar a MEIs nem Campina Grande.",
            accessed_on="2026-12-19",
        ),
        dict(
            id="MKT-02",
            source="Cetic.br TIC Empresas 2024, E2C",
            url="https://cetic.br/pt/tics/pesquisa/2024/empresas/E2C/expandido/",
            metric="Canais entre empresas que venderam pela internet",
            year=2024,
            values={"mensagens_pct": 81, "website_pct": 32, "redes_sociais_pct": 42},
            scope="Brasil, entre empresas que venderam pela internet; múltiplos canais. Não é taxa de venda, penetração local nem chance de conversão.",
            accessed_on="2026-12-19",
        ),
    ],
)
print("Serviços", len(services), "seções", len(cnt))
