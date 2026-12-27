"""Evidence-driven, local consultative discovery. No model or channel side effects."""

from typing import Literal
from datetime import date
from uuid import uuid4
import json
import logging
import time
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .agent import guarded
from .contact_policy import classify_contact
from .crm import SERVICES
from .sales_chat import CARDS, citation
from .storage import j, now
from .governance import eligible, operating_mode
from . import specialists

Dimension = Literal[
    "instagram",
    "landing",
    "website",
    "automation",
    "systems",
    "capture",
    "conversion",
    "retention",
    "branding",
    "paid_media",
    "ai",
    "seo",
]
DIMENSIONS = {
    "branding": (
        "Marca e posicionamento",
        "BR-01",
        "Como vocês apresentam a oferta e os diferenciais da marca hoje?",
    ),
    "paid_media": (
        "Tráfego pago",
        "PM-01",
        "Vocês investem em anúncios e acompanham os resultados?",
    ),
    "ai": (
        "Inteligência artificial e dados",
        "OI-02",
        "Que tipo de informação ou tarefa poderia ser melhor apoiada por tecnologia?",
    ),
    "seo": (
        "Descoberta local e SEO",
        "PD-02",
        "Como clientes localizam informações sobre a empresa?",
    ),
    "instagram": (
        "Instagram e conteúdo",
        "MK-01",
        "Como vocês planejam e avaliam o conteúdo do Instagram hoje?",
    ),
    "landing": (
        "Landing page",
        "CD-01",
        "Existe uma página dedicada a transformar interesse em solicitações?",
    ),
    "website": (
        "Site institucional",
        "PD-01",
        "Como as pessoas encontram informações sobre seus serviços e entram em contato?",
    ),
    "automation": ("Automação", "OI-01", "Quais tarefas repetitivas mais ocupam a equipe?"),
    "systems": (
        "Sistemas",
        "OI-03",
        "Quais ferramentas apoiam os processos internos e onde ainda existe retrabalho?",
    ),
    "capture": ("Captação", "CD-01", "De quais canais vêm as solicitações de novos clientes?"),
    "conversion": (
        "Conversão e atendimento",
        "CD-02",
        "Como a equipe acompanha solicitações até a decisão do cliente?",
    ),
    "retention": ("Fidelização", "CD-02", "Como vocês acompanham clientes depois da entrega?"),
}
log = logging.getLogger("noria.discovery")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Asset(Strict):
    presence: Literal["unknown", "absent", "partial", "present", "not_applicable"] = "unknown"
    adequacy: Literal["unknown", "adequate", "improvement", "problem"] = "unknown"
    source: Literal["operator", "client", "provided_material", "url_reference"] = "operator"
    captured_on: date | None = None
    observation: str = Field(default="", max_length=350)

    @model_validator(mode="after")
    def evidence(self):
        if self.presence != "unknown" or self.adequacy != "unknown":
            if not self.observation or not self.captured_on:
                raise ValueError("Informe a evidência e a data da observação.")
        if self.adequacy != "unknown" and (
            self.presence not in ("present", "partial") or self.source == "url_reference"
        ):
            raise ValueError("Adequação exige ativo existente e evidência examinada.")
        if self.source == "url_reference" and self.presence not in ("unknown", "present"):
            raise ValueError("Uma referência de URL não confirma ausência ou qualidade.")
        return self


class DiscoveryInput(Strict):
    revision: int = Field(default=0, ge=0)
    assets: dict[Dimension, Asset] = Field(default_factory=dict, max_length=len(DIMENSIONS))
    objective: str = Field(default="", max_length=350)
    focus: Dimension | None = None
    problem: str = Field(default="", max_length=350)
    impact: str = Field(default="", max_length=350)
    desired_change: str = Field(default="", max_length=350)
    constraints: str = Field(default="", max_length=350)
    readiness: Literal["unknown", "not_ready", "ready"] = "unknown"
    confirmed: bool = False
    accounting_interest: Literal["unknown", "not_requested", "requested"] = "unknown"

    @model_validator(mode="after")
    def safe(self):
        fields = [
            self.objective,
            self.problem,
            self.impact,
            self.desired_change,
            self.constraints,
            *(a.observation for a in self.assets.values()),
        ]
        if any(guarded(t) for t in fields):
            raise ValueError("Entrada não permitida.")
        if self.confirmed and not (
            self.objective
            and self.focus
            and self.problem
            and self.impact
            and self.desired_change
            and self.readiness == "ready"
        ):
            raise ValueError(
                "Confirme a síntese somente após completar a descoberta e a prontidão."
            )
        return self

    def contact_signal(self):
        return classify_contact(
            " ".join(
                [
                    self.objective,
                    self.problem,
                    self.impact,
                    self.desired_change,
                    self.constraints,
                    *(a.observation for a in self.assets.values()),
                ]
            )
        ).signal


class DiscoveryStore:
    def __init__(self, db):
        self.db = db

    def get(self, owner, kind, scope, target):
        with self.db.connect() as conn:
            row = self.db.sql(
                conn,
                "SELECT revision,payload,updated_at FROM discovery_snapshots WHERE owner_id=? AND kind=? AND scope_id=? AND target_id=?",
                (owner, kind, scope, target),
            ).fetchone()
        if not row:
            return DiscoveryInput(), None
        data = json.loads(row["payload"])
        return DiscoveryInput.model_validate({**data, "revision": row["revision"]}), row[
            "updated_at"
        ]

    def save(self, owner, kind, scope, target, payload):
        stamp = now()
        args = (owner, kind, scope, target)
        with self.db.connect() as conn:
            result = self.db.sql(
                conn,
                """INSERT INTO discovery_snapshots(owner_id,kind,scope_id,target_id,revision,payload,updated_at)
                VALUES (?,?,?,?,1,?,?) ON CONFLICT(owner_id,kind,scope_id,target_id) DO NOTHING""",
                (*args, j(payload.model_dump(mode="json", exclude={"revision"})), stamp),
            )
            if payload.revision != 0 or result.rowcount != 1:
                if result.rowcount == 1:
                    raise ValueError("Revisão inexistente; recarregue.")
                result = self.db.sql(
                    conn,
                    """UPDATE discovery_snapshots SET revision=revision+1,payload=?,updated_at=?
                    WHERE owner_id=? AND kind=? AND scope_id=? AND target_id=? AND revision=?""",
                    (
                        j(payload.model_dump(mode="json", exclude={"revision"})),
                        stamp,
                        *args,
                        payload.revision,
                    ),
                )
                if result.rowcount != 1:
                    raise ValueError("Diagnóstico alterado em outra tela; recarregue.")
        return self.get(owner, kind, scope, target)


def analyze(p: DiscoveryInput, blocked=False, updated_at=None):
    started = time.perf_counter()
    trace = uuid4().hex
    inventory = [
        {"dimension": key, "label": label, **p.assets.get(key, Asset()).model_dump(mode="json")}
        for key, (label, _, _) in DIMENSIONS.items()
    ]
    focus = p.focus
    asset = p.assets.get(focus, Asset())
    stage, question, card_id = (
        "context",
        "Qual objetivo do negócio vocês querem melhorar primeiro?",
        "DIS-01",
    )
    status = "needs_clarification"
    recommendations = []
    pending = []
    if blocked or p.contact_signal() != "none":
        stage, question, card_id, status = "blocked", "", "OBJ-06", "blocked"
    elif p.readiness == "not_ready":
        stage, question, card_id, status = "paused", "", "OBJ-03", "paused"
    elif not p.objective:
        pass
    elif not focus:
        stage, question = "situation", "Em qual etapa do negócio está a maior dificuldade hoje?"
    elif asset.presence == "unknown":
        stage, question = "situation", DIMENSIONS[focus][2]
    elif not p.problem:
        stage, question, card_id = (
            "problem",
            "O que nessa etapa não funciona como vocês gostariam?",
            "DIS-02",
        )
    elif not p.impact:
        stage, question, card_id = (
            "implication",
            "Que consequência esse problema traz na rotina ou nos resultados, se já foi observada?",
            "DIS-02",
        )
    elif not p.desired_change:
        stage, question, card_id = (
            "need",
            "Qual mudança concreta faria diferença primeiro?",
            "DIS-05",
        )
    elif p.readiness == "unknown":
        stage, question, card_id = (
            "viability",
            "Vocês têm disponibilidade para avaliar uma mudança agora ou preferem deixar para outro momento?",
            "DIS-05",
        )
    elif not p.confirmed:
        stage, question, card_id = (
            "confirmation",
            "Minha compreensão do objetivo, gargalo e impacto está correta?",
            "DIS-05",
        )
    else:
        stage, question, card_id = (
            "review",
            "Podemos avaliar o escopo e as alternativas antes de definir uma solução?",
            "VAL-06",
        )
        status = "review_required"
        service = SERVICES[DIMENSIONS[focus][1]]
        # Absence alone is not a business need; adequate or non-applicable assets never justify replacement.
        if (
            asset.presence in ("absent", "partial", "present")
            and (asset.presence == "absent" or asset.adequacy in ("improvement", "problem"))
            and asset.source != "url_reference"
        ):
            if service.get("scope_status") == "approved_working_scope":
                recommendations.append(
                    {
                        "service_id": service["id"],
                        "name": service["name"],
                        "reason": "Objetivo e problema declarados, síntese confirmada e necessidade de melhoria na dimensão selecionada.",
                        "prerequisites": service["prerequisites"],
                        "exclusions": service["exclusions"],
                        "price_status": "quote_required",
                    }
                )
            else:
                pending.append(service["id"])
    if p.accounting_interest == "requested" and not blocked:
        pending.append("AC-01")
    card = CARDS[card_id]
    authorized = eligible("sales", card_id)
    if not authorized and status not in ("blocked", "paused"):
        status, question, recommendations = "approval_required", "", []
    draft = question if status not in ("blocked", "paused", "approval_required") else ""
    if draft and recommendations:
        label = DIMENSIONS[focus][0].lower()
        draft = (
            f"Obrigada por explicar como funciona {label} no negócio de vocês. "
            f"Pelo que alinhamos, vale avaliar {recommendations[0]['name'].lower()}, "
            "aproveitando o que já funciona. Podemos definir juntos o escopo e os critérios de sucesso antes de falar em orçamento?"
        )
    elif draft and stage == "context":
        draft = (
            "Olá, tudo bem? Sou da NÓRIA. Antes de indicar uma solução, gostaria de entender o negócio de vocês. "
            + question
        )
    result = {
        "status": status,
        "stage": stage,
        "mode": "deterministic",
        "trace_id": trace,
        "snapshot": p.model_dump(mode="json"),
        "updated_at": updated_at,
        "inventory": inventory,
        "missing_evidence": [a["dimension"] for a in inventory if a["presence"] == "unknown"],
        "coverage": sum(a["presence"] != "unknown" for a in inventory) / len(inventory),
        "confirmed_summary": p.confirmed,
        "facts_source": "Declarações registradas pelo operador; não verificadas externamente.",
        "next_question": question,
        "draft": draft,
        "recommendations": recommendations,
        "pending_service_review": pending,
        "accounting": "Encaminhamento indisponível até aprovação de profissional e escopo."
        if p.accounting_interest == "requested"
        else "Nenhuma indicação contábil automática.",
        "sources": (
            [citation(card)]
            + (
                [
                    specialists.citation(c)
                    for c in specialists.select(DIMENSIONS[focus][1], DIMENSIONS[focus][0], 1)
                ]
                if focus and status not in ("blocked", "paused", "approval_required")
                else []
            )
        )
        if authorized
        else [],
        "corpus_mode": operating_mode(),
        "review_required": True,
        "delivery": {"sent": False},
    }
    log.info(
        "stage=discovery status=%s trace_id=%s duration_ms=%.2f",
        status,
        trace,
        (time.perf_counter() - started) * 1000,
    )
    return result
