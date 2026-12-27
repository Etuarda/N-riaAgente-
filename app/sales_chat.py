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
    history: list[str] = Field(default_factory=list, max_length=4)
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
    recommendations: list[Recommendation] = Field(min_length=1, max_length=3)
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
    (("criativ", "arte para", "posts", "conteudo visual", "social media"), "MK-01"),
    (("landing page", "site", "pagina de vendas"), "PD-01"),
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


def detect(question, history, contact):
    current = norm(question)
    previous = norm(" ".join(history))
    revise = bool(
        re.search(
            r"\b(mais curt[oa]|mais objetiv[oa]|resuma|encurte|reescreva|melhore|ajuste|mais human[oa]|reformule|mais formal|menos formal|sem emoji|mais diret[oa])\b",
            current,
        )
    )
    text = previous + " " + current if revise else current
    rules = (
        ("price", ("caro", "preco", "investimento alto", "sem dinheiro", "orcamento", "desconto")),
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
                "retorno",
                "visualizou",
                "acompanhamento",
            ),
        ),
        ("proposal", ("proposta", "escopo", "apresentacao comercial")),
        ("closing", ("fechamento", "fechar", "contratar", "contratacao")),
        ("discovery", ("spin", "diagnostico", "qualifica", "descoberta", "perguntas")),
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
    intent = next((i for i, terms in rules if any(t in text for t in terms)), "strategy")
    if current.startswith("crie uma abordagem consultiva de qualificacao"):
        intent = "discovery"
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
    service = next((sid for terms, sid in SERVICE_QUERY if any(t in text for t in terms)), "")
    if not service and previous:
        service = next(
            (sid for terms, sid in SERVICE_QUERY if any(t in previous for t in terms)), ""
        )
    if not service and contact:
        service = contact.get("service_id", "")
    return intent, SERVICES.get(service), revise


def retrieve(payload, intent, service):
    anchor, theme = INTENTS[intent]
    # Explicitly retrieve commercial references using the latest question and recent operator context.
    query = " ".join(
        [theme, (service or {}).get("name", ""), *payload.history[-2:], payload.question]
    )[-2500:]
    strategy = "diverse" if os.getenv("NORIA_CHAT_RETRIEVAL") == "diverse" else "baseline"
    retrieved = KNOWLEDGE.search(query, k=8, strategy=strategy)
    ids = list(
        dict.fromkeys(
            [anchor, *[c["chunk_id"] for c in retrieved if BOOKS.intersection(c["reference_ids"])]]
        )
    )[:5]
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


def fallback(payload, intent, service, cards, revise):
    anchor = cards[0]
    benefit = BENEFIT.get(
        (service or {}).get("id"),
        "entender as necessidades do negócio e avaliar soluções digitais adequadas",
    )
    messages = {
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
    context = norm(" ".join([*payload.history[-2:], payload.question]))
    if intent in {"initial", "discovery"} and any(
        t in context for t in ("psicolog", "terapeut", "psicanal", "clinica")
    ):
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
    draft = messages[intent]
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
        answer=f"{anchor['principle']} "
        + (
            f"Para {service['name'].lower()}, concentre-se em {benefit}, sem prometer resultados."
            if service
            else "Confirme a necessidade antes de oferecer um serviço."
        ),
        recommendations=[
            Recommendation(card_id=anchor["chunk_id"], text=p) for p in anchor["procedure"][:3]
        ],
        draft=draft[:MAX_DRAFT],
        draft_card_ids=[anchor["chunk_id"]],
        next_question="Quer adaptar o tom ou me informar qual foi a última resposta do contato?",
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
        result = fallback(payload, intent, service, cards, revise)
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
