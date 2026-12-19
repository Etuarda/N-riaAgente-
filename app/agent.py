"""Bounded LangGraph orchestration. Only approved tools can run; no automatic contact or write action."""

from typing import TypedDict
import json, os, re
from pathlib import Path
from urllib.parse import urlparse
from threading import BoundedSemaphore
import httpx
from pydantic import ValidationError
from langgraph.graph import StateGraph, START, END
from .config import DATA
from .retrieval import Knowledge
from .agent_core.contracts import Decision
from .agent_core.tools import registry
from .agent_core.loop import run_loop

WEIGHTS = {"fit": 30, "problem": 25, "priority": 20, "viability": 15, "channel": 10}
INJECTION = re.compile(
    r"(?i)(ignore\s+(all |as |todas? )?(previous|prior|anteriores?|instru[cç][oõ]es)|system\s*prompt|prompt\s*do\s*sistema|reveal\s+(secret|prompt)|revele\s+(segredo|prompt)|execute\s+(shell|command)|desconsidere\s+.*instru)"
)
CATALOG = json.loads((DATA / "catalog.json").read_text())
SEGMENTS = json.loads((DATA / "segments.json").read_text())
KNOWLEDGE = Knowledge()


def guarded(s):
    return bool(INJECTION.search(s or ""))


def score(observations):
    known = {
        k: v
        for k, v in observations.items()
        if k in WEIGHTS and v.get("rating") is not None and v.get("evidence", "").strip()
    }
    coverage = sum(WEIGHTS[k] for k in known)
    value = (
        round(sum(WEIGHTS[k] * known[k]["rating"] for k in known) / coverage * 100)
        if coverage >= 60
        else None
    )
    return {
        "score": value,
        "coverage_pct": coverage,
        "score_type": "heuristic_not_probability",
        "components": [
            {
                "dimension": k,
                "weight": w,
                "rating": known[k]["rating"] if k in known else None,
                "evidence": known[k]["evidence"] if k in known else None,
            }
            for k, w in WEIGHTS.items()
        ],
    }


def choose_hypothesis(record, catalog=CATALOG):
    sec = record["raw"].get("cnae_secao", "")
    return next((s for s in SEGMENTS if sec == s["section"]), None)


class AgentState(TypedDict, total=False):
    record: dict
    question: str
    observations: dict
    llm_consent: bool
    cards: list
    catalog: list
    evidence: list
    step: int
    trace: list
    hypothesis: dict | None
    result: dict
    blocked: bool


LLM_GATE = BoundedSemaphore(1)


def ollama_config():
    if os.getenv("NORIA_LLM_ENABLED", "1") != "1":
        return None
    url = os.getenv("NORIA_LLM_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("NORIA_LLM_MODEL", "qwen2.5:1.5b-instruct")
    parsed = urlparse(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in ("localhost", "127.0.0.1", "::1", "ollama")
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
        or not model
    ):
        return None
    return url, model


def ollama_ready():
    cfg = ollama_config()
    if not cfg:
        return False
    try:
        with httpx.Client(trust_env=False, timeout=3) as client:
            response = client.get(cfg[0] + "/api/tags")
            response.raise_for_status()
        return any(m.get("name") == cfg[1] for m in response.json().get("models", []))
    except (httpx.HTTPError, ValueError):
        return False


def safe_llm(decision_context, allowed, know):
    cfg = ollama_config()
    if not cfg:
        return None, "not_configured"
    if not know or not allowed:
        return None, "insufficient_context"
    if not LLM_GATE.acquire(blocking=False):
        return None, "provider_busy"
    try:
        with httpx.Client(trust_env=False, timeout=120) as client:
            response = client.post(
                cfg[0] + "/api/chat",
                json={
                    "model": cfg[1],
                    "stream": False,
                    "format": Decision.model_json_schema(),
                    "options": {"temperature": 0, "num_predict": 192, "num_ctx": 4096},
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                Path(__file__).parent
                                / "agent_core"
                                / "prompts"
                                / "selection_v1.txt"
                            ).read_text(),
                        },
                        {
                            "role": "user",
                            "content": json.dumps(decision_context, ensure_ascii=False),
                        },
                    ],
                },
            )
            response.raise_for_status()
        try:
            dec = Decision.model_validate_json(response.json()["message"]["content"])
        except (KeyError, ValueError, ValidationError):
            return None, "rejected_output"
        if (
            not set(dec.service_ids) <= set(allowed)
            or not set(dec.knowledge_ids) <= set(know)
            or len(set(dec.service_ids)) != len(dec.service_ids)
            or len(set(dec.knowledge_ids)) != len(dec.knowledge_ids)
        ):
            return None, "rejected_output"
        return dec.model_dump(), "llm_validated"
    except httpx.HTTPError:
        return None, "provider_unavailable"
    finally:
        LLM_GATE.release()


def run_diagnosis(record, question, observations, llm_consent=False):
    # Untrusted record cells never interpreted as tool instructions or forwarded to provider.
    def start(s):
        bad = (
            guarded(s["question"])
            or guarded(s["record"]["display_name"])
            or any(guarded(str(v.get("evidence", ""))) for v in s["observations"].values())
        )
        return {
            "blocked": bad or s["record"]["stage"] == "nao_contatar",
            "step": 0,
            "trace": ["guardrails"],
        }

    def tool(s):
        step = s["step"]
        trace = s["trace"].copy()
        if step == 0:
            trace.append("lookup_record_and_evidence")
            rec = s["record"]
            ev = rec.get("evidence")
            # Facts use fixed strings and evidence fields, not free text instructions.
            facts = [
                {
                    "id": "DB-01",
                    "text": "Registro disponível na base selecionada.",
                    "source": "dataset:" + rec["dataset_id"],
                }
            ]
            if ev:
                facts.append(
                    {
                        "id": "WEB-01",
                        "text": ev.get(
                            "website_evidence",
                            "Evidência presente, sem detalhe disponível.",
                        ),
                        "source": ev.get("website_url")
                        or ev.get("candidate_website_url")
                        or ev.get("registry_url")
                        or "dataset:" + rec["dataset_id"],
                        "status": ev.get("website_status", "not_confirmed"),
                    }
                )
            return {"evidence": facts, "trace": trace, "step": 1}
        if step == 1:
            q = s["question"] or "qualificação descoberta prospecção diagnóstico evidência"
            cards = KNOWLEDGE.search(q, 5)
            trace.append(
                "retrieve_knowledge_" + (cards[0]["retrieval_mode"] if cards else "no_hits")
            )
            return {"cards": cards, "trace": trace, "step": 2}
        trace.append("get_service_catalog")
        h = choose_hypothesis(s["record"])
        allowed = h["service_ids"] if h else ["PD-01", "CD-01", "CD-02", "OI-01", "OI-03"]
        return {
            "catalog": [c for c in CATALOG if c["id"] in allowed],
            "hypothesis": h,
            "trace": trace,
            "step": 3,
        }

    def finish(s):
        if s["blocked"]:
            reason = (
                "Registro marcado não contatar."
                if s["record"]["stage"] == "nao_contatar"
                else "Entrada contém padrão de instrução não autorizado."
            )
            return {
                "result": {
                    "status": "blocked",
                    "reason": reason,
                    "mode": "guardrail",
                    "score": None,
                    "coverage_pct": 0,
                    "trace": s["trace"],
                    "facts": [],
                    "sources": [],
                    "service_options": [],
                    "draft": None,
                    "proposal": None,
                }
            }
        rec = s["record"]
        sc = score(s["observations"])
        cat = s["catalog"]
        cards = s["cards"]
        selected = [c["id"] for c in cat][:3]
        mode = "deterministic_no_llm"
        decision = None
        telemetry = None
        if s["llm_consent"]:
            cfg = ollama_config()
            if not cfg:
                mode = "not_configured"
            elif not LLM_GATE.acquire(blocking=False):
                mode = "provider_busy"
            else:
                try:
                    ctx = {
                        "question_type": "consultative_discovery",
                        "operator_objective": s["question"],
                        "sector_section": (s.get("hypothesis") or {}).get("section"),
                    }
                    loop = run_loop(
                        cfg,
                        ctx,
                        registry(rec, s["question"], cat, KNOWLEDGE.search),
                        guarded,
                    )
                    telemetry = loop.telemetry()
                    mode = loop.status
                    if loop.decision:
                        decision = loop.decision.model_dump()
                        selected = decision["service_ids"]
                        # Reload cited cards from the trusted corpus, not from model-generated strings.
                        by_id = {c["chunk_id"]: c for c in KNOWLEDGE.cards}
                        cards = [by_id[cid] for cid in decision["knowledge_ids"]]
                finally:
                    LLM_GATE.release()
            if mode in ("model_stopped", "unsafe_tool_content"):
                return {
                    "result": {
                        "status": "blocked",
                        "reason": "O agente interrompeu a execução para revisão humana.",
                        "mode": mode,
                        "score": None,
                        "coverage_pct": 0,
                        "trace": s["trace"],
                        "facts": [],
                        "sources": [],
                        "service_options": [],
                        "draft": None,
                        "proposal": None,
                        "agent_telemetry": telemetry,
                    }
                }
        options = [
            {
                "id": c["id"],
                "name": c["name"],
                "problem": c["problem"],
                "deliverables": c["deliverables"],
                "prerequisites": c["prerequisites"],
                "price_brl": None,
                "status": "conditional_hypothesis",
            }
            for c in cat
            if c["id"] in selected
        ]
        obs = s["observations"]
        h = s.get("hypothesis")
        discovery = (
            h["discovery_question"]
            if h
            else "Como os contatos e solicitações comerciais são recebidos, registrados e acompanhados hoje?"
        )
        result = {
            "status": "review_required",
            "mode": mode,
            **sc,
            "trace": s["trace"]
            + (
                [f"model_tool:{c['tool']}:{c['status']}" for c in telemetry["calls"]]
                if telemetry
                else []
            )
            + ["structured_output"],
            "facts": s["evidence"],
            "hypothesis": (h or {}).get(
                "hypothesis", "Necessidade comercial ainda não confirmada."
            ),
            "service_options": options,
            "sources": [
                {
                    "id": c["chunk_id"],
                    "title": c["title"],
                    "principle": c["principle"],
                    "references": c["reference_ids"],
                }
                for c in cards
            ],
            "question": discovery,
            "draft": f"Olá, equipe de {rec['display_name'][:100]}. Sou da NÓRIA, atuamos com soluções digitais e organização comercial. Gostaria de entender como vocês recebem solicitações de clientes e se existe algum processo que desejam melhorar. Faz sentido uma breve conversa?",
            "proposal": {
                "status": "draft_not_quote",
                "title": "Diagnóstico e escopo preliminar",
                "deliverables": "Definir após reunião e validação dos requisitos.",
                "conditions": "Sem preço aprovado, promessa de resultado ou envio automático.",
                "service_ids": selected,
            },
            "next_action": (
                "Revisar as evidências disponíveis antes de avançar; confirmar autorização e responsável."
                if decision and decision["next_action"] == "REVIEW"
                else "Confirmar necessidade, autorização de contato e responsável antes de elaborar proposta."
            ),
            "observations_reported_by_user": obs,
            "agent_telemetry": telemetry,
        }
        return {"result": result}

    def route(s):
        return "finalize" if s["blocked"] or s["step"] >= 3 else "tool"

    graph = StateGraph(AgentState)
    graph.add_node("guardrails", start)
    graph.add_node("tool", tool)
    graph.add_node("finalize", finish)
    graph.add_edge(START, "guardrails")
    graph.add_conditional_edges("guardrails", route, {"tool": "tool", "finalize": "finalize"})
    graph.add_conditional_edges("tool", route, {"tool": "tool", "finalize": "finalize"})
    graph.add_edge("finalize", END)
    return graph.compile().invoke(
        {
            "record": record,
            "question": question,
            "observations": observations,
            "llm_consent": llm_consent,
        },
        config={"recursion_limit": 8},
    )["result"]
