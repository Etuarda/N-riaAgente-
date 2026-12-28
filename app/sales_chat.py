"""Conversational sales RAG. Local-only composition with provenance and bounded fallback."""

from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal
import json
import os
import re
import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .agent import KNOWLEDGE, LLM_GATE, guarded, ollama_config
from .config import DATA
from .contact_policy import classify_contact
from .crm import SERVICES
from .storage import norm
from .governance import eligible, operating_mode
from . import specialists
from .sales_outcomes import is_contact_return, is_outcome_objection, compose_outcome

REFERENCES = {
    r["reference_id"]: r
    for r in json.loads((DATA / "noria_references_v1.json").read_text())["references"]
}
REFERENCES.update(specialists.REFERENCES)
BOOKS = {
    i
    for i, r in REFERENCES.items()
    if r.get("reference_kind") == "bibliografia_comercial_sem_texto_integral"
}
CARDS = {c["chunk_id"]: c for c in KNOWLEDGE.cards}
PROMPT = (Path(__file__).parent / "agent_core" / "prompts" / "sales_chat_v1.txt").read_text()
PROMPT_VERSION = "sales_chat_v1"
MAX_DRAFT = 1200


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=1800)
    history: list[str] = Field(default_factory=list, max_length=12)
    previous_draft: str = Field(default="", max_length=MAX_DRAFT)
    crm_contact_id: str = Field(default="", max_length=80)
    channel: Literal["whatsapp", "instagram", "email", "other"] = "whatsapp"
    llm_consent: bool = True
    use_conversation: bool = True


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    card_id: str = Field(min_length=1, max_length=20)
    text: str = Field(min_length=5, max_length=450)


class Composition(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: str = Field(min_length=10, max_length=1800)
    recommendations: list[Recommendation] = Field(min_length=1, max_length=4)
    draft: str = Field(min_length=10, max_length=MAX_DRAFT)
    draft_card_ids: list[str] = Field(min_length=1, max_length=3)
    next_question: str = Field(default="", max_length=240)


class ModelDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: str = Field(min_length=10, max_length=420)
    draft: str = Field(min_length=20, max_length=650)
    card_ids: list[str] = Field(min_length=1, max_length=2)


# Fixed, explainable intents ensure useful retrieval even on small models or without Ollama.
INTENTS = {
    "results": ("OBJ-01", "objeção resultado retorno do investimento impacto critério de sucesso"),
    "small_business": ("OBJ-01", "objeção empresa pequena escopo proporcional prioridade"),
    "objectives": ("DIS-05", "objetivos resultado desejado critérios de sucesso"),
    "price": ("OBJ-02", "investimento preço valor escopo alternativas"),
    "time": ("OBJ-03", "tempo prioridade disponibilidade implementação"),
    "trust": ("OBJ-04", "confiança titularidade segurança prova verificável"),
    "provider": ("OBJ-05", "fornecedor concorrente comparação"),
    "followup": ("FUP-03", "follow-up proposta retorno sem pressão"),
    "proposal": ("VAL-06", "proposta entregáveis investimento escopo decisão"),
    "closing": ("NEG-03", "fechamento acordo decisão informada condições"),
    "discovery": ("DIS-02", "SPIN situação problema impacto necessidade descoberta"),
    "initial": ("PRO-04", "prospecção abordagem inicial rapport pertinência"),
    "strategy": ("EST-02", "estratégia vendas perfil cliente ideal valor"),
}
SERVICE_QUERY = (
    (("imposto de renda", "declaracao de renda", "contabil", "contador", "irpf"), "AC-01"),
    (("auditoria de campanha", "roas", "custo por lead", "cpl", "mensuracao de campanha"), "PM-02"),
    (
        ("trafego pago", "meta ads", "google ads", "anuncios", "campanha paga", "remarketing"),
        "PM-01",
    ),
    (("planejamento editorial", "ebook", "e-book", "planejamento de conteudo"), "MK-02"),
    (("seo local", "perfil da empresa", "google meu negocio"), "PD-02"),
    (("identidade visual", "direcao de arte", "brand book"), "BR-02"),
    (("branding", "posicionamento de marca", "estrategia de marca"), "BR-01"),
    (
        (
            "criativ",
            "arte para",
            "posts",
            "conteudo visual",
            "social media",
            "redes sociais",
            "instagram",
            "midias sociais",
        ),
        "MK-01",
    ),
    (("landing page", "landing pages", "site", "sites", "pagina de vendas"), "PD-01"),
    (("trafego", "captacao de leads", "captacao digital", "landing de campanha"), "CD-01"),
    (("crm", "funil", "pipeline"), "CD-02"),
    (("automac", "automatizar", "integrac"), "OI-01"),
    (("inteligencia artificial", "rag", "agente de ia"), "OI-02"),
    (("sistema", "dashboard"), "OI-03"),
)


def input_safe(payload: ChatInput):
    if any(not h.strip() or len(h) > 1800 for h in payload.history):
        raise ValueError("Histórico inválido.")
    return not any(guarded(x) for x in [payload.question, *payload.history, payload.previous_draft])


def refusal(text):
    return classify_contact(text).blocked


# Normalize common Portuguese spelling/typing variants only for routing, never for evidence.
_TYPOS = {
    "diagnistico": "diagnostico",
    "diagnotico": "diagnostico",
    "aqrquiteto": "arquiteto",
    "arqutieto": "arquiteto",
    "onjecao": "objecao",
    "obejecao": "objecao",
    "peequeno": "pequeno",
    "peequena": "pequena",
}
_REVISION = re.compile(
    r"\b(mais curt[oa]|mais objetiv[oa]|resuma|encurte|reescreva|melhore|ajuste|"
    r"mais human[oa]|reformule|mais formal|menos formal|mais informal|"
    r"mais natural|mais simples|sem emoji|mais diret[oa]|mais voltad[oa]|foco em|em vez de|ao inves de)\b"
)
_INFORMAL = re.compile(r"\b(mais informal|menos formal|mais human[oa]|mais natural|mais simples)\b")


def routing_text(value):
    return re.sub(r"\b\w+\b", lambda m: _TYPOS.get(m[0], m[0]), norm(value))


def revision_requested(question):
    return bool(_REVISION.search(routing_text(question)))


def tone_requested(question):
    return (
        "informal"
        if _INFORMAL.search(routing_text(question))
        else ("formal" if "mais formal" in routing_text(question) else "")
    )


def effective_tone(question, history):
    return next(
        (tone for value in [question, *reversed(history)] if (tone := tone_requested(value))), ""
    )


def service_ids_in(text):
    roots = {"criativ", "automac", "integrac"}
    return [
        sid
        for terms, sid in SERVICE_QUERY
        if any(
            re.search(r"\b" + re.escape(term) + (r"\w*\b" if term in roots else r"\b"), text)
            for term in terms
        )
    ]


def service_id_in(text):
    return next(iter(service_ids_in(text)), "")


def last_service(question, history, contact):
    # Current explicit offer wins; then the most recent offer, not the first
    # match across the concatenated historical text.
    for value in [question, *reversed(history)]:
        text = routing_text(value)
        # Explicit "X em vez de Y" / "X do que Y" keeps the requested X.
        focus = re.split(r"\b(?:em vez de|ao inves de|do que|so que)\b", text, maxsplit=1)[0]
        if sid := service_id_in(focus):
            return sid
    return (contact or {}).get("service_id", "")


def earlier_outcome(history, service_id):
    for value in reversed(history):
        text = routing_text(value)
        explicit = service_id_in(text)
        if explicit and explicit != service_id:
            break
        if is_outcome_objection(text, service_id):
            return True
    return False


def supporting_card_ids(intent, service_id="", tone=""):
    # All applied guidance cards must be approved and available, in both the
    # regular copilot and the private conversation import path.
    ids = [
        INTENTS[intent][0],
        *{
            "discovery": ["DIS-03", "DIS-04", "DIS-05"],
            "objectives": ["DIS-04", "VAL-04"],
            "small_business": ["OBJ-02", "VAL-04"],
            "results": ["DIS-05", "VAL-02", "VAL-04"],
        }.get(intent, []),
    ]
    if intent == "price" and service_id and service_id != "AC-01":
        ids.extend(["DIS-05", "VAL-04"])
    if tone:
        ids.append("COM-01")
    return list(dict.fromkeys(ids))


def sector_for(question, history, contact):
    # Only explicit sector mentions; never infer a missing business asset from the sector.
    for value in [question, *reversed(history), (contact or {}).get("segment", "")]:
        text = routing_text(value)
        if re.search(r"\barquit(?:et[oa]s?|etura)\b|escritorio de arquitetura", text):
            return "architecture"
        if re.search(r"psicolog|terapeut|psicanal|clinica", text):
            return "health"
        if re.search(r"restaurante|lanchonete|cafeteria|pizzaria", text):
            return "food"
        if re.search(r"loja|varejo|comercio", text):
            return "retail"
    return ""


def detect(question, history, contact):
    current = routing_text(question)
    revise = revision_requested(question)
    service_id = last_service(question, history, contact)
    # A new diagnostic subject starts a new offer context, not the previous objection.
    if (
        not revise
        and "diagnostico" in current
        and sector_for(question, [], None)
        and not service_id_in(current)
    ):
        service_id = ""
    # Revisions use the most recent substantive request rather than concatenate unrelated
    # older intents (e.g. price must not override a later diagnosis).
    prior = next((routing_text(h) for h in reversed(history) if not revision_requested(h)), "")
    rules = (
        (
            "small_business",
            (
                "negocio e pequeno",
                "negocio e pequena",
                "empresa e pequena",
                "empresa e pequeno",
                "negocio pequeno",
                "empresa pequena",
                "sou pequeno",
                "sou pequena",
                "empresa muito pequena",
                "negocio muito pequeno",
                "negocio ainda e pequeno",
                "empresa ainda e pequena",
            ),
        ),
        (
            "objectives",
            (
                "exemplos dos objetivos",
                "exemplos de objetivos",
                "objetivos do",
                "objetivos para",
                "quais objetivos",
                "metas do",
                "metas para",
                "exemplos de metas",
                "objetivos comerciais",
            ),
        ),
        (
            "price",
            (
                "caro",
                "muito cara",
                "preco",
                "investimento alto",
                "valor alto",
                "sem dinheiro",
                "orcamento",
                "desconto",
                "fora do meu orcamento",
            ),
        ),
        ("time", ("sem tempo", "falta de tempo", "agora nao", "nao tenho tempo", "sem prioridade")),
        ("trust", ("confi", "seguranca", "medo", "garantia")),
        ("provider", ("fornecedor", "ja tenho", "concorrente", "outra agencia")),
        (
            "followup",
            (
                "follow-up",
                "follow up",
                "sem resposta",
                "nao respondeu",
                "retomar",
                "mensagem de retorno",
                "retorno ao cliente",
                "retorno do cliente",
                "visualizou",
            ),
        ),
        ("proposal", ("proposta", "escopo", "apresentacao comercial")),
        ("closing", ("fechamento", "fechar", "contratar", "contratacao")),
        (
            "discovery",
            (
                "spin",
                "diagnostico",
                "diagnosticar",
                "qualifica",
                "descoberta",
                "perguntas",
                "auditoria comercial",
            ),
        ),
        (
            "initial",
            (
                "abord",
                "primeir",
                "prospect",
                "captar",
                "apresentar",
                "mensagem",
                "whatsapp",
                "instagram",
                "email",
            ),
        ),
    )

    def classify(text):
        if is_contact_return(text):
            return "followup"
        if is_outcome_objection(text, service_id):
            return "results"
        # Explicit diagnostic requests must not be confused with price merely
        # because the operator mentions an architectural project orçamento.
        if "objecao" not in text and any(
            t in text
            for t in (
                "diagnostico",
                "diagnosticar",
                "spin",
                "reuniao de descoberta",
                "qualificacao",
            )
        ):
            return "discovery"
        return next((i for i, terms in rules if any(t in text for t in terms)), "strategy")

    intent = classify(current)
    if revise and prior and intent in {"strategy", "initial"}:
        intent = classify(prior)
    if current.startswith("crie uma abordagem consultiva de qualificacao"):
        intent = "discovery"
    if intent == "strategy" and re.search(r"\b(?:retorno|objecao)\b", current):
        return intent, SERVICES.get(service_id), revise
    if intent == "strategy" and contact:
        intent = {
            "price": "price",
            "time": "time",
            "trust": "trust",
            "provider": "provider",
            "priority": "time",
        }.get(contact.get("objection"), intent)
    if intent == "strategy" and contact:
        intent = {
            "proposta": "followup",
            "contatado": "followup",
            "qualificado": "discovery",
            "reuniao": "discovery",
        }.get(contact.get("stage"), intent)
    return intent, SERVICES.get(service_id), revise


def retrieve(payload, intent, service):
    _, theme = INTENTS[intent]
    # Explicitly retrieve commercial references using the latest question and recent operator context.
    query = " ".join(
        [theme, (service or {}).get("name", ""), *payload.history[-2:], payload.question]
    )[-2500:]
    strategy = "diverse" if os.getenv("NORIA_CHAT_RETRIEVAL") == "diverse" else "baseline"
    retrieved = KNOWLEDGE.search(query, k=8, strategy=strategy)
    supporting = supporting_card_ids(
        intent, (service or {}).get("id", ""), effective_tone(payload.question, payload.history)
    )
    ids = list(
        dict.fromkeys(
            [
                *supporting,
                *[c["chunk_id"] for c in retrieved if BOOKS.intersection(c["reference_ids"])],
            ]
        )
    )[:6]
    return [CARDS[i] for i in ids if i in CARDS], retrieved[0][
        "retrieval_mode"
    ] if retrieved else "intent_anchor_only"


def citation(card):
    # Resolve only from the actual manifest and selected cards; no invented page numbers.
    return {
        "id": card["chunk_id"],
        "title": card["title"],
        "principle": card["principle"],
        "references": [
            {
                k: REFERENCES[i][k]
                for k in ("reference_id", "author", "title", "url", "basis", "ingested_full_text")
            }
            for i in card["reference_ids"]
            if i in REFERENCES
        ],
    }


# Value statements of actual service scope, not unsupported results.
BENEFIT = {
    "MK-02": "avaliar necessidades de planejamento e materiais de comunicação",
    "PM-01": "avaliar a estrutura de aquisição e o atendimento antes de investir em mídia",
    "PM-02": "entender como as campanhas são medidas e onde investigar gargalos",
    "AC-01": "entender se existe interesse em encaminhamento a um profissional contábil",
    "PD-02": "avaliar descoberta local e mensuração",
    "BR-01": "entender como a marca apresenta sua oferta e clarear o posicionamento",
    "BR-02": "avaliar uma direção visual coerente com os objetivos declarados",
    "MK-01": "planejar peças visuais alinhadas ao objetivo da comunicação",
    "PD-01": "organizar a apresentação dos serviços e facilitar o caminho de contato",
    "CD-01": "estruturar uma jornada de captação e acompanhamento",
    "CD-02": "organizar contatos, próximos passos e acompanhamento comercial",
    "OI-01": "identificar tarefas repetitivas que podem ser simplificadas",
    "OI-02": "avaliar processos em que a IA pode apoiar o trabalho",
    "OI-03": "entender quais informações e processos precisam ser organizados",
}


def fallback(
    payload, intent, service, cards, revise, contact=None, *, tone_override="", prior_outcome=False
):
    anchor = cards[0]
    sector = sector_for(payload.question, payload.history, contact)
    tone = tone_override or effective_tone(payload.question, payload.history)
    service_id = (service or {}).get("id", "")
    outcome = compose_outcome(
        intent,
        service_id,
        sector,
        tone,
        prior_outcome or earlier_outcome(payload.history, service_id),
    )
    if outcome:
        draft = outcome.draft
        if revise and re.search(r"curt|encurt|resum|objetiv|diret", routing_text(payload.question)):
            sentences = re.split(r"(?<=[.!?])\s+", draft)
            if len(sentences) > 2:
                draft = " ".join([sentences[0], sentences[-1]])
        if payload.channel == "email":
            draft += "\n\nAtenciosamente,\nEquipe NÓRIA"
        return Composition(
            answer=outcome.answer,
            recommendations=[
                Recommendation(card_id=cid, text=text) for cid, text in outcome.recommendations
            ],
            draft=draft,
            draft_card_ids=[*outcome.draft_ids, *(["COM-01"] if tone else [])],
            next_question=outcome.next_question,
        )
    benefit = BENEFIT.get(
        (service or {}).get("id"),
        "entender as necessidades do negócio e avaliar soluções digitais adequadas",
    )
    messages = {
        "results": "Entendo sua preocupação. Antes de avaliar uma solução, podemos entender o resultado esperado e o que já foi tentado?",
        "small_business": "Entendo. Ser pequeno não significa precisar de uma estrutura grande. Podemos começar somente pelo que fizer sentido para a sua rotina. Hoje, o que pesa mais: conseguir novos clientes, organizar o atendimento ou o investimento?",
        "objectives": "Antes de pensar em uma solução, queria entender o que seria um bom resultado para você. Hoje, sua prioridade é atrair mais clientes, melhorar os contatos que já recebe ou ganhar tempo com a rotina?",
        "price": f"Entendo! O investimento precisa fazer sentido para você. A ideia é {benefit}. O que pesa mais na decisão: o orçamento disponível, o escopo ou a dúvida sobre o benefício? Podemos conversar sobre as opções antes de qualquer compromisso.",
        "time": "Entendo que agora pode não ser o melhor momento. Para não tomar seu tempo, gostaria de entender se vale retomar essa conversa em outra ocasião. Você prefere que eu aguarde ou encerre o contato por aqui?",
        "trust": f"É totalmente válido querer entender a solução antes de decidir. Posso explicar como avaliamos a necessidade, definimos o escopo e validamos as entregas para {benefit}. Qual ponto você gostaria de esclarecer primeiro?",
        "provider": "Entendo que vocês já têm uma solução ou parceiro. Não quero substituir o que funciona: gostaria apenas de entender se existe alguma necessidade complementar. Há algum ponto que ainda faça sentido avaliar?",
        "followup": "Olá! Gostaria de saber se faz sentido retomarmos a conversa sobre uma possível solução digital. Posso esclarecer algum ponto ou entender melhor suas prioridades. Se agora não for o momento, tudo bem.",
        "proposal": f"Olá! Posso apresentar uma proposta para {benefit}, considerando objetivo, entregas, condições e critérios de aceite. Antes de fechar o escopo, gostaria de confirmar: qual é a prioridade e o resultado que você espera alcançar?",
        "closing": "Para avançarmos com segurança, vamos confirmar o escopo, as condições e os próximos passos. Ficou alguma dúvida ou ponto que você gostaria de ajustar antes de tomar sua decisão?",
        "discovery": f"Olá! Antes de sugerir qualquer solução para {benefit}, quero entender como funciona o seu processo atualmente. Qual é a principal dificuldade que você gostaria de resolver?",
        "initial": f"Olá, tudo bem? Sou da NÓRIA e trabalho com marketing e tecnologia. Gostaria de entender se faz sentido {benefit} no seu negócio. Como vocês organizam esse processo hoje?",
        "strategy": f"Olá! Sou da NÓRIA. Gostaria de entender suas prioridades para {benefit}. Qual objetivo é mais importante para você neste momento?",
    }
    # Use sector-specific questions only when explicitly provided by the operator.
    if intent in {"initial", "discovery"} and sector == "health":
        if (service or {}).get("id") == "PD-01":
            messages[intent] = (
                "Olá, tudo bem? Sou da NÓRIA e trabalho com soluções digitais. "
                "Gostaria de entender como você apresenta seus serviços e facilita "
                "o primeiro contato de quem busca atendimento. Você já tem um site "
                "ou prefere concentrar essas informações em outro canal?"
            )
        elif (service or {}).get("id") in {"OI-01", "CD-02"}:
            messages[intent] = (
                "Olá, tudo bem? Sou da NÓRIA. Gostaria de entender se faz sentido "
                "simplificar as tarefas administrativas da sua rotina, sem envolver "
                "informações clínicas. Como você organiza os pedidos de agendamento "
                "e os retornos hoje?"
            )
    # Specific, authored examples tied to SPIN, not fabricated company findings.
    diagnostics = {
        "architecture": (
            "um escritório de arquitetura",
            "projetos que quer conquistar",
            "portfólio, Instagram, site e indicações",
            "acompanhar briefings, orçamentos e propostas",
            "receber pedidos de orçamento compatíveis com o tipo de projeto",
            "reduzir tempo gasto com WhatsApp, triagem e acompanhamento de propostas",
            "medir quantos pedidos de orçamento viram reuniões e propostas",
            "Oi! Tudo bem? Queria entender como você capta projetos hoje. As pessoas chegam mais por indicação, Instagram ou site? Depois do primeiro contato, como você organiza os briefings e orçamentos?",
        ),
        "health": (
            "um negócio de atendimento",
            "serviços que deseja divulgar",
            "Instagram, site e canais de agendamento",
            "organizar solicitações administrativas sem dados clínicos",
            "facilitar o primeiro contato de interessados",
            "reduzir tempo em tarefas administrativas",
            "acompanhar solicitações de agendamento sem dados clínicos",
            "Olá! Como as pessoas encontram seus serviços e fazem o primeiro contato hoje? Você gostaria de melhorar alguma etapa da comunicação ou do agendamento administrativo?",
        ),
        "food": (
            "um negócio de alimentação",
            "pedidos e produtos prioritários",
            "Instagram, cardápio digital, site e indicações",
            "acompanhar pedidos e retornos",
            "facilitar pedidos qualificados pelo canal escolhido",
            "reduzir tarefas repetitivas de atendimento",
            "medir pedidos recebidos e concluídos por canal",
            "Oi! Como seus clientes costumam encontrar o negócio e fazer pedidos? Tem alguma etapa do atendimento ou divulgação que você gostaria de facilitar?",
        ),
        "retail": (
            "um comércio",
            "produtos e públicos prioritários",
            "Instagram, catálogo, loja virtual e indicações",
            "acompanhar consultas, pedidos e retornos",
            "gerar consultas relevantes sobre produtos",
            "reduzir tempo de resposta e organização de pedidos",
            "acompanhar consultas que viram pedidos",
            "Oi! Como os clientes encontram seus produtos hoje? Você gostaria de facilitar a divulgação, o atendimento ou o acompanhamento dos pedidos?",
        ),
    }
    profile = diagnostics.get(
        sector,
        (
            "a empresa",
            "serviços e público prioritários",
            "Instagram, site, landing page e indicações",
            "acompanhar contatos e propostas",
            "receber mais contatos compatíveis com a oferta",
            "reduzir tempo gasto em tarefas manuais",
            "acompanhar contatos que viram propostas",
            messages["discovery"],
        ),
    )
    label, offer, channels, process, leads, time_goal, metric, opener = profile
    answer = f"{anchor['principle']} " + (
        f"Para {service['name'].lower()}, concentre-se em {benefit}, sem prometer resultados."
        if service
        else "Confirme a necessidade antes de oferecer um serviço."
    )
    recs = [(anchor["chunk_id"], p) for p in anchor["procedure"][:3]]
    draft_ids = [anchor["chunk_id"]]
    next_question = "Qual informação do cliente você já confirmou?"
    if intent == "discovery":
        answer = f"Para diagnosticar {label}, comece pelo objetivo, não pela ferramenta. Use SPIN: situação, problema, implicação e necessidade. Não presuma que algum canal ou sistema está ausente."
        recs = [
            (
                "DIS-02",
                f"Situação: quais são os {offer}? De onde chegam os contatos ({channels})? Confirme marca, criativos, site/landing page, presença no Google, tráfego pago, CRM, automação e sistemas. Pergunte sobre apoio contábil somente se houver necessidade administrativa.",
            ),
            ("DIS-03", f"Problema: existe dificuldade em {process}? O que já foi tentado?"),
            (
                "DIS-04",
                "Implicação: quando isso acontece, há perda de tempo, atraso ou oportunidades que deixam de avançar? Peça exemplos, sem estimar prejuízo.",
            ),
            (
                "DIS-05",
                "Necessidade: qual mudança faria diferença e como saberíamos que funcionou? Registre o objetivo, a situação atual e a prioridade.",
            ),
        ]
        draft_ids = ["DIS-02", "DIS-03"]
        messages[intent] = opener if sector and not service else messages[intent]
        if service_id == "MK-01":
            topic = (
                "projetos e portfólio" if sector == "architecture" else "serviços e diferenciais"
            )
            answer = f"Diagnóstico SPIN de redes sociais: avalie como a empresa apresenta {topic}, atrai interessados e transforma contatos em oportunidades. Não presuma que a frequência ou a estética são o problema."
            recs = [
                (
                    "DIS-02",
                    f"Situação: como apresenta {topic} no Instagram e de onde chegam os contatos?",
                ),
                (
                    "DIS-03",
                    "Problema: qual dificuldade existe no planejamento, produção ou consistência do conteúdo?",
                ),
                (
                    "DIS-04",
                    "Implicação: como essa dificuldade afeta o tempo, a qualidade dos contatos ou os pedidos de orçamento?",
                ),
                (
                    "DIS-05",
                    "Necessidade: que objetivo mensurável o conteúdo deveria ajudar a alcançar?",
                ),
            ]
            messages[intent] = (
                f"Oi! Queria entender como você divulga seus {topic} nas redes sociais. Hoje, o Instagram ajuda a trazer pedidos de orçamento ou você gostaria de melhorar alguma etapa?"
            )
            next_question = (
                "O que a marca já publica e como acompanha os contatos recebidos pelas redes?"
            )
        next_question = "Você já sabe como a empresa capta clientes e organiza o atendimento?"
    elif intent == "objectives":
        answer = f"Exemplos de objetivos para {label}. São hipóteses para validar na conversa, não metas ou problemas já confirmados."
        recs = [
            ("DIS-05", f"Captação: {leads}."),
            ("DIS-05", f"Eficiência: {time_goal}."),
            ("DIS-05", f"Conversão: {metric}."),
        ]
        next_question = "Qual desses objetivos o cliente realmente quer priorizar?"
    elif intent == "small_business":
        answer = "Acolha a objeção sem assumir falta de dinheiro. O tamanho do negócio pode refletir receio de investir, pouca demanda ou falta de tempo. Confirme o motivo e proponha um escopo proporcional somente se houver necessidade real."
        recs = [
            (
                "OBJ-01",
                "Reconheça a preocupação e pergunte o que ser pequeno significa para a decisão.",
            ),
            (
                "OBJ-02",
                "Entenda o valor esperado, a prioridade e o investimento viável; não presuma orçamento.",
            ),
            (
                "VAL-04",
                "Se houver aderência, delimite uma primeira entrega pequena e verificável; não prometa desconto ou resultado.",
            ),
        ]
        next_question = (
            "A pessoa mencionou o tamanho por causa do orçamento, da demanda ou da rotina?"
        )
    draft = messages[intent]
    if tone == "informal":
        informal = {
            "results": "Faz sentido! Me conta o que você esperava melhorar antes de pensar em outra solução?",
            "discovery": (
                opener
                if sector and not service
                else "Oi! Tudo bem? Antes de sugerir qualquer coisa, queria entender como você trabalha hoje. De onde vêm os clientes e o que você gostaria de facilitar na sua rotina?"
            ),
            "objectives": "Me conta uma coisa: o que você mais quer melhorar hoje — atrair clientes, fechar mais propostas ou ter menos trabalho manual?",
            "small_business": "Super entendo! A ideia não é montar algo enorme. Podemos ver se existe uma necessidade que faça sentido resolver agora. O que mais te preocupa hoje: conseguir clientes, tempo ou investimento?",
            "price": "Entendo! Pra fazer sentido, precisamos alinhar o que você precisa com o investimento. O que pesa mais pra você agora: o orçamento ou a dúvida sobre o que vai receber?",
            "time": "Tudo bem, entendo! Você prefere conversar em outro momento ou deixar por aqui?",
            "trust": "Faz sentido querer entender melhor antes de decidir. O que você gostaria que eu explicasse primeiro?",
            "provider": "Que bom que você já tem apoio! Não quero mexer no que está funcionando. Tem algum ponto que você ainda gostaria de melhorar?",
            "followup": "Oi! Tudo bem? Faz sentido retomar nossa conversa? Se não for o momento, sem problema.",
            "proposal": f"Oi! Vamos alinhar o que você precisa para {benefit}? Assim conseguimos conversar sobre as entregas antes de definir uma proposta.",
            "closing": "Ficou alguma dúvida sobre as entregas ou as condições antes de decidirmos o próximo passo?",
            "initial": f"Oi! Tudo bem? Sou da NÓRIA. Queria entender se faz sentido {benefit}. Como você faz isso hoje?",
            "strategy": f"Oi! Sou da NÓRIA. Queria entender sua prioridade para {benefit}. O que você quer melhorar primeiro?",
        }
        # The architecture opener is already conversational but requires a real change on revision.
        if intent == "discovery" and service_id == "MK-01":
            informal[intent] = messages[intent]
        if intent == "discovery" and sector == "architecture" and not service:
            informal[intent] = (
                "Oi! Me conta: seus projetos chegam mais por indicação, Insta ou site? E como você organiza os orçamentos depois que alguém te chama?"
            )
        draft = informal[intent]
        answer = "Use um tom mais leve e direto, sem presumir intimidade. " + answer
        draft_ids = list(dict.fromkeys([*draft_ids, "COM-01"]))
    elif tone == "formal":
        draft = f"Olá. {draft.removeprefix('Olá! ').removeprefix('Oi! ')}"
        draft_ids = list(dict.fromkeys([*draft_ids, "COM-01"]))
    # Shorter revisions are real edits of the prior draft; never truncate mid-word or invent the rest.
    if (
        revise
        and payload.previous_draft
        and re.search(r"curt|encurt|resum|objetiv|diret", norm(payload.question))
    ):
        sentences = re.split(r"(?<=[.!?])\s+", payload.previous_draft.strip())
        if len(sentences) > 2:
            draft = " ".join([sentences[0], sentences[-1]])
        elif len(sentences) == 2:
            draft = sentences[-1] if len(sentences[-1]) >= 10 else sentences[0]
    if payload.channel == "email":
        draft = draft + "\n\nAtenciosamente,\nEquipe NÓRIA"
    return Composition(
        answer=answer,
        recommendations=[Recommendation(card_id=cid, text=text) for cid, text in recs],
        draft=draft[:MAX_DRAFT],
        draft_card_ids=draft_ids,
        next_question=next_question,
    )


def valid_composition(result, ids):
    cited = result.draft_card_ids + [r.card_id for r in result.recommendations]
    if not set(cited) <= set(ids):
        return False
    texts = [
        result.answer,
        result.draft,
        result.next_question,
        *[x.text for x in result.recommendations],
    ]
    if any(guarded(t) for t in texts):
        return False
    # Keep sales output ready to copy and prevent invented commercial promises/links.
    ungrounded = r"(?i)(R\$|\b(?:garantimos|garanto|vendas garantidas)\b|https?://|\[\s*(?:nome|empresa|cliente|valor|servi[cç]o)[^\]]*\])"
    return not any(re.search(ungrounded, t) for t in texts)


def model_compose(payload, intent, service, cards, contact):
    cfg = ollama_config() if payload.llm_consent else None
    if not cfg:
        return None, "model_disabled" if not payload.llm_consent else "model_unconfigured"
    if not LLM_GATE.acquire(blocking=False):
        return None, "model_busy"
    try:
        # Only explicitly typed user text and controlled projections; no raw CSV/CRM rows,
        # recipient identity, stored observation, phone or handles are forwarded.
        context = {
            "question": payload.question,
            "previous_user_messages": payload.history[-3:],
            "previous_draft": payload.previous_draft,
            "intent": intent,
            "channel": payload.channel,
            "service": {
                k: service.get(k) for k in ("id", "name", "problem", "deliverables", "exclusions")
            }
            if service
            else None,
            "relationship_stage": contact.get("stage") if contact else None,
            "cards": [
                {
                    "id": c["chunk_id"],
                    "title": c["title"],
                    "principle": c["principle"],
                    "procedure": c["procedure"][:4],
                }
                for c in cards
            ],
        }
        schema = ModelDraft.model_json_schema()
        context["cards"] = context["cards"][:3]
        ids = [c["id"] for c in context["cards"]]
        schema["properties"]["card_ids"]["items"]["enum"] = ids
        with httpx.Client(trust_env=False, timeout=httpx.Timeout(35.0, connect=3.0)) as client:
            response = client.post(
                cfg[0] + "/api/chat",
                json={
                    "model": cfg[1],
                    "stream": False,
                    "format": schema,
                    "options": {
                        "temperature": 0.1,
                        "num_predict": 400,
                        "num_ctx": 8192,
                        "repeat_penalty": 1.15,
                    },
                    "messages": [
                        {"role": "system", "content": PROMPT},
                        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
                    ],
                },
            )
            response.raise_for_status()
        composed = ModelDraft.model_validate_json(response.json()["message"]["content"])
        # Require the intent's grounding anchor; do not trust arbitrary valid-looking citations.
        if ids[0] not in composed.card_ids or not set(composed.card_ids) <= set(ids):
            return None, "model_rejected"
        result = Composition(
            answer=composed.answer,
            draft=composed.draft,
            recommendations=[
                Recommendation(card_id=cards[0]["chunk_id"], text=p)
                for p in cards[0]["procedure"][:3]
            ],
            draft_card_ids=composed.card_ids,
            next_question="Quer ajustar o tom, encurtar ou acrescentar um contexto confirmado?",
        )
        # A draft must address the prospect, not repeat operator-facing instructions.
        if (
            SequenceMatcher(None, norm(composed.answer), norm(composed.draft)).ratio() > 0.7
            or not composed.draft.endswith((".", "?", "!"))
            or not composed.answer.endswith((".", "?", "!"))
            or re.search(
                r"(?i)\b(sugiro focarmos|oriente o cliente|recomendo que voc[eê]|sua equipe deve)\b",
                composed.draft,
            )
        ):
            return None, "model_rejected"
        model_text = composed.answer + " " + composed.draft
        for piece in (composed.answer, composed.draft):
            words = norm(piece).split()
            ngrams = [tuple(words[i : i + 6]) for i in range(max(0, len(words) - 5))]
            if len(ngrams) > 0 and len(set(ngrams)) < len(ngrams) * 0.90:
                return None, "model_rejected"
        if re.search(
            r"(?i)\b(j[aá] (?:atendemos|entregamos|analisamos|verificamos)|garantimos|oferta [ée] acess[ií]vel|a p[aá]gina (?:do site )?atual)\b",
            model_text,
        ):
            return None, "model_rejected"
        if not valid_composition(result, ids):
            return None, "model_rejected"
        return result, "llm_validated"
    except (ValidationError, ValueError, KeyError, TypeError):
        return None, "model_rejected"
    except httpx.HTTPError:
        return None, "model_unavailable"
    finally:
        LLM_GATE.release()


def chat(payload: ChatInput, contact=None, blocked=False, commercial_state=None):
    if not input_safe(payload):
        raise ValueError("Entrada bloqueada ou histórico inválido.")
    contact_signal = classify_contact(" ".join([*payload.history, payload.question])).signal
    if blocked or contact_signal != "none":
        return {
            "status": "blocked",
            "answer": "Há bloqueio ou sinal de recusa de contato. Nenhuma mensagem comercial será preparada; registre ou revise a decisão no CRM.",
            "contact_signal": contact_signal,
            "commercial_state": commercial_state,
            "crm_contact_id": payload.crm_contact_id,
            "draft": "",
            "recommendations": [],
            "sources": [citation(CARDS["OBJ-06"])],
            "draft_card_ids": [],
            "mode": "blocked",
            "next_question": "",
        }
    intent, service, revise = detect(payload.question, payload.history, contact)
    ambiguous = intent == "strategy" and bool(
        re.search(r"\b(?:retorno|objecao)\b", routing_text(payload.question))
    )
    if ambiguous or (
        intent == "strategy"
        and not service
        and not contact
        and not any(
            t in routing_text(payload.question)
            for t in (
                "estrategia",
                "venda",
                "cliente ideal",
                "perfil",
                "icp",
                "negocio",
                "marketing",
            )
        )
        and not (revise and payload.history)
    ):
        return {
            "status": "needs_clarification",
            "answer": (
                "Você está falando de retorno financeiro/resultado da solução ou de uma resposta que o cliente ainda não enviou? Me conte a objeção ou situação."
                if ambiguous
                else "Não consegui identificar o objetivo comercial. Posso ajudar com diagnóstico SPIN, objetivos, abordagem, objeções, proposta ou follow-up. Qual é a situação do cliente?"
            ),
            "draft": "",
            "recommendations": [],
            "sources": [],
            "draft_card_ids": [],
            "mode": "rag_fallback",
            "next_question": "Qual serviço ou etapa da venda você quer trabalhar?",
            "crm_contact_id": payload.crm_contact_id,
            "commercial_state": commercial_state,
        }
    cards, retrieval_mode = retrieve(payload, intent, service)
    if not cards or not all(eligible("sales", c["chunk_id"]) for c in cards):
        return {
            "status": "approval_required",
            "answer": "O corpus precisa de aprovação para uso no piloto.",
            "draft": "",
            "recommendations": [],
            "sources": [],
            "draft_card_ids": [],
            "mode": "blocked",
            "next_question": "",
            "crm_contact_id": payload.crm_contact_id,
            "commercial_state": commercial_state,
        }
    if (
        service
        and operating_mode() == "pilot"
        and not specialists.select(service["id"], service["name"], 1)
    ):
        return {
            "status": "approval_required",
            "answer": "Corpus especializado aguarda aprovação para este serviço.",
            "draft": "",
            "recommendations": [],
            "sources": [],
            "draft_card_ids": [],
            "mode": "blocked",
            "next_question": "",
            "crm_contact_id": payload.crm_contact_id,
            "commercial_state": commercial_state,
        }
    result, mode = model_compose(payload, intent, service, cards, contact)
    if result is None:
        result = fallback(payload, intent, service, cards, revise, contact)
        if not valid_composition(result, [c["chunk_id"] for c in cards]):
            raise ValueError("Não foi possível preparar um rascunho seguro.")
    data = result.model_dump()
    used = list(
        dict.fromkeys([*data["draft_card_ids"], *[r["card_id"] for r in data["recommendations"]]])
    )
    data.update(
        {
            "status": "review_required",
            "corpus_mode": operating_mode(),
            "mode": mode if mode == "llm_validated" else "rag_fallback",
            "model_status": mode,
            "intent": intent,
            "context_used": {
                "sector": sector_for(payload.question, payload.history, contact),
                "service": (service or {}).get("name", ""),
                "tone": effective_tone(payload.question, payload.history),
            },
            "retrieval_mode": retrieval_mode,
            "sources": [citation(CARDS[i]) for i in used],
            "reference_policy": "Orientações autorais do playbook NÓRIA fundamentadas em referências conceituais; os textos integrais dos livros não foram indexados.",
            "prompt_version": PROMPT_VERSION,
            "crm_contact_id": payload.crm_contact_id,
            "commercial_state": commercial_state,
            "contact_signal": contact_signal,
        }
    )
    if service:
        expert_cards = specialists.select(service["id"], INTENTS[intent][1] + " " + service["name"])
        # Additional guidance remains visibly separate from evidence and approved deliverables.
        if expert_cards:
            data["sources"].extend(specialists.citation(c) for c in expert_cards)
            data["answer"] += " Orientação especializada: " + expert_cards[0]["principle"]
            if intent == "discovery" and not revise:
                data["next_question"] = expert_cards[0]["question"]
        if service.get("scope_status") != "approved_working_scope":
            data["answer"] += (
                " Escopo proposto: confirme capacidade e responsabilidades antes de ofertar."
            )
            if service["id"] == "AC-01":
                data["draft"] = (
                    "Você gostaria de conversar com um profissional contábil sobre a sua necessidade? Posso verificar a possibilidade de encaminhamento, se for do seu interesse."
                )
            elif service["id"].startswith("PM-") and intent in (
                "proposal",
                "closing",
                "initial",
                "discovery",
                "strategy",
            ):
                data["draft"] = (
                    "Antes de sugerir investimento em anúncios, gostaria de entender como funciona a captação e o acompanhamento de contatos hoje. Podemos conversar sobre isso?"
                )
    return data
