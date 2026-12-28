"""Private project lifecycle. Evidence, commercial decisions and delivery are distinct."""

from datetime import date
from typing import Literal
from uuid import uuid4
import json

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .branding.models import safe
from .crm import SERVICES, CRMStore
from .storage import j, now

# Training is a diagnostic candidate, not an approved product or price.
CATALOG = {
    **SERVICES,
    "PD-01": {**SERVICES["PD-01"], "name": "Site institucional"},
    "PD-03": {
        "id": "PD-03",
        "name": "Landing page",
        "family": "Presença digital",
        "problem": "Facilitar a conversão de uma oferta específica",
        "scope_status": "proposed_scope_confirm_before_sale",
    },
    "SM-01": {
        "id": "SM-01",
        "name": "Gestão de redes sociais",
        "family": "Marketing",
        "problem": "Organizar presença e relacionamento nas redes sociais",
        "scope_status": "proposed_scope_confirm_before_sale",
    },
    "ED-01": {
        "id": "ED-01",
        "name": "Formação e capacitação",
        "family": "Formação",
        "problem": "Identificar necessidade de treinamento",
        "scope_status": "proposed_scope_confirm_before_sale",
    },
}
PRESENCE = {
    "unknown": "Não avaliado",
    "present": "Possui",
    "partial": "Parcial",
    "absent": "Não possui",
    "not_applicable": "Não aplicável",
}
NEED = {
    "unknown": "A confirmar",
    "adequate": "Adequado",
    "recommended": "Recomendado",
    "not_recommended": "Não recomendado",
}
STAGES = {
    "not_discussed": "Não discutido",
    "qualified": "Qualificado",
    "offered": "Ofertado",
    "negotiating": "Negociação",
    "won": "Contratado",
    "lost": "Perdido",
    "deferred": "Adiado",
    "excluded": "Fora de escopo",
}
METRICS = {
    "leads": ("Leads recebidos", "contatos", "up"),
    "qualified_leads": ("Leads qualificados", "contatos", "up"),
    "sales": ("Vendas confirmadas", "vendas", "up"),
    "visits": ("Visitas ao site", "visitas", "up"),
    "reach": ("Alcance", "pessoas", "up"),
    "spend": ("Investimento em mídia", "BRL", "neutral"),
    "revenue": ("Receita registrada", "BRL", "up"),
    "response_minutes": ("Tempo médio de resposta", "minutos", "down"),
    "deliveries": ("Entregas concluídas", "entregas", "up"),
    "engagements": ("Interações com conteúdo", "interações", "up"),
    "appointments": ("Agendamentos confirmados", "agendamentos", "up"),
    "conversion_rate": ("Taxa de conversão observada", "%", "up"),
    "cpl": ("Custo por lead", "BRL", "down"),
    "roas": ("Retorno atribuído à mídia", "razão", "up"),
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LinkInput(Strict):
    dataset_id: str = Field(default="", max_length=80)
    record_id: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def validate_pair(self):
        if bool(self.dataset_id) != bool(self.record_id):
            raise ValueError("Selecione a base e o registro.")
        return self


class OriginInput(LinkInput):
    crm_contact_id: str = Field(default="", max_length=80)
    objective: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def check_origin(self):
        safe(self.objective)
        if not self.crm_contact_id and not self.dataset_id:
            raise ValueError("Selecione uma origem.")
        return self


class ServiceEntry(Strict):
    service_id: str
    presence: Literal["unknown", "present", "partial", "absent", "not_applicable"] = "unknown"
    need: Literal["unknown", "adequate", "recommended", "not_recommended"] = "unknown"
    stage: Literal[
        "not_discussed",
        "qualified",
        "offered",
        "negotiating",
        "won",
        "lost",
        "deferred",
        "excluded",
    ] = "not_discussed"
    observation: str = Field(min_length=3, max_length=700)
    source: str = Field(min_length=2, max_length=250)
    reason: str = Field(default="", max_length=500)
    next_action: str = Field(default="", max_length=240)
    observed_on: date
    confirmed: Literal[True]
    revision: int = Field(ge=0)
    scope_confirmed: bool = False

    @model_validator(mode="after")
    def check(self):
        safe(self.observation, self.source, self.reason, self.next_action)
        if self.service_id not in CATALOG:
            raise ValueError("Serviço desconhecido.")
        if self.observed_on > date.today():
            raise ValueError("Informe a data de uma observação já realizada.")
        if self.need != "unknown" and not self.reason:
            raise ValueError("Justifique a recomendação ou exclusão.")
        if self.need == "recommended" and self.presence in ("unknown", "not_applicable"):
            raise ValueError("Confirme a situação e a necessidade antes de recomendar.")
        if self.stage in ("lost", "deferred", "excluded") and not self.reason:
            raise ValueError("Informe o motivo confirmado.")
        if self.stage in ("lost", "excluded") and self.next_action:
            raise ValueError("Não agende nova ação para oportunidade encerrada.")
        if self.stage in ("offered", "negotiating", "won") and not self.scope_confirmed:
            raise ValueError("Confirme o escopo comercial antes de registrar oferta ou contrato.")
        if self.service_id == "AC-01" and self.need == "recommended" and not self.scope_confirmed:
            raise ValueError("Confirme interesse e encaminhamento habilitado.")
        return self


class MetricEntry(Strict):
    service_id: str
    metric: str
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    value: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    target: float | None = Field(default=None, ge=0, le=1e12, allow_inf_nan=False)
    source: str = Field(min_length=2, max_length=250)
    confirmed: Literal[True]

    @model_validator(mode="after")
    def check(self):
        safe(self.source)
        if self.service_id not in CATALOG or self.metric not in METRICS:
            raise ValueError("Serviço ou métrica desconhecidos.")
        if self.metric == "conversion_rate" and (
            self.value > 100 or (self.target is not None and self.target > 100)
        ):
            raise ValueError("Taxa percentual deve estar entre 0 e 100.")
        if self.period > date.today().strftime("%Y-%m"):
            raise ValueError("Registre somente períodos observados.")
        return self


class PlanEntry(Strict):
    item_id: str = Field(default="", max_length=80)
    service_id: str
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    title: str = Field(min_length=2, max_length=150)
    material: str = Field(default="", max_length=8000)
    due_on: date | None = None
    status: Literal["planned", "in_progress", "review", "delivered", "cancelled"] = "planned"
    result: str = Field(default="", max_length=500)
    confirmed: Literal[True]

    @model_validator(mode="after")
    def check(self):
        safe(self.title, self.material, self.result)
        if self.service_id not in CATALOG:
            raise ValueError("Serviço desconhecido.")
        if self.due_on and self.due_on.strftime("%Y-%m") != self.month:
            raise ValueError("Prazo deve pertencer ao mês de planejamento.")
        if self.status == "delivered" and not self.result:
            raise ValueError("Registre a entrega realizada e sua evidência.")
        return self


class WorkspaceStore:
    def __init__(self, db):
        self.db = db

    def require(self, conn, owner, bid, lock=False):
        if lock:
            self.db.sql(
                conn,
                "UPDATE brands SET updated_at=updated_at WHERE id=? AND owner_id=?",
                (bid, owner),
            )
        row = self.db.sql(
            conn, "SELECT * FROM brands WHERE id=? AND owner_id=?", (bid, owner)
        ).fetchone()
        if not row:
            raise LookupError("Marca não encontrada.")
        return dict(row)

    def events(self, conn, bid, kind=None):
        args = (bid, kind) if kind else (bid,)
        query = (
            "SELECT * FROM brand_workspace_events WHERE brand_id=?"
            + (" AND kind=?" if kind else "")
            + " ORDER BY sequence"
        )
        return [
            {**dict(r), "payload": json.loads(r["payload"])}
            for r in self.db.sql(conn, query, args).fetchall()
        ]

    def append(self, owner, bid, kind, payload):
        with self.db.connect() as conn:
            self.require(conn, owner, bid, True)
            rows = self.events(conn, bid, kind)
            if len(rows) >= 3000:
                raise ValueError("Limite de histórico do projeto atingido.")
            p = payload.model_dump(mode="json")
            if kind == "service":
                previous = [e for e in rows if e["payload"]["service_id"] == p["service_id"]]
                revision = len(previous)
                if p["revision"] != revision:
                    raise ValueError("Oportunidade atualizada; recarregue antes de salvar.")
                p["revision"] = revision + 1
            elif kind == "plan":
                if p["item_id"]:
                    if not any(e["payload"]["item_id"] == p["item_id"] for e in rows):
                        raise LookupError("Material não encontrado.")
                else:
                    p["item_id"] = uuid4().hex
            elif kind == "metric":
                if p["value"] < 0:
                    raise ValueError("Valor inválido.")
            seq = (
                self.db.sql(
                    conn,
                    "SELECT COALESCE(MAX(sequence),0) AS n FROM brand_workspace_events WHERE brand_id=?",
                    (bid,),
                ).fetchone()["n"]
                + 1
            )
            self.db.sql(
                conn,
                "INSERT INTO brand_workspace_events(brand_id,sequence,kind,payload,created_at) VALUES (?,?,?,?,?)",
                (bid, seq, kind, j(p), now()),
            )
        return self.view(owner, bid)

    def link(self, owner, bid, p):
        with self.db.connect() as conn:
            brand = self.require(conn, owner, bid, True)
            if p.dataset_id:
                r = self.db.sql(
                    conn,
                    "SELECT r.record_id FROM records r JOIN datasets d ON d.id=r.dataset_id WHERE d.owner_id=? AND d.id=? AND r.record_id=?",
                    (owner, p.dataset_id, p.record_id),
                ).fetchone()
                if not r:
                    raise LookupError("Registro não encontrado.")
                if brand["crm_contact_id"]:
                    contact = self.db.sql(
                        conn,
                        "SELECT source_dataset,source_record FROM crm_contacts WHERE owner_id=? AND id=?",
                        (owner, brand["crm_contact_id"]),
                    ).fetchone()
                    if (
                        contact
                        and contact["source_dataset"]
                        and (contact["source_dataset"], contact["source_record"])
                        != (p.dataset_id, p.record_id)
                    ):
                        raise ValueError("A origem do contato é diferente do registro selecionado.")
            self.db.sql(conn, "DELETE FROM brand_chat_turns WHERE brand_id=?", (bid,))
            self.db.sql(
                conn,
                "UPDATE brands SET revision=revision+1 WHERE id=? AND owner_id=?",
                (bid, owner),
            )
            self.db.sql(
                conn,
                "INSERT INTO brand_record_links(brand_id,dataset_id,record_id) VALUES (?,?,?) ON CONFLICT(brand_id) DO UPDATE SET dataset_id=excluded.dataset_id,record_id=excluded.record_id",
                (bid, p.dataset_id, p.record_id),
            )
        return self.view(owner, bid)

    def from_origin(self, owner, payload):
        with self.db.connect() as conn:
            did, rid, cid = payload.dataset_id, payload.record_id, payload.crm_contact_id
            name = ""
            if cid:
                self.db.sql(
                    conn,
                    "UPDATE crm_contacts SET updated_at=updated_at WHERE id=? AND owner_id=?",
                    (cid, owner),
                )
                c = self.db.sql(
                    conn, "SELECT * FROM crm_contacts WHERE id=? AND owner_id=?", (cid, owner)
                ).fetchone()
                if not c:
                    raise LookupError("Contato não encontrado.")
                name = json.loads(c["payload"])["company"]
                if c["source_dataset"]:
                    if did and (did, rid) != (c["source_dataset"], c["source_record"]):
                        raise ValueError("Origens incompatíveis.")
                    did, rid = c["source_dataset"], c["source_record"]
            if did:
                self.db.sql(
                    conn,
                    "UPDATE records SET ordinal=ordinal WHERE dataset_id=? AND record_id=? AND EXISTS(SELECT 1 FROM datasets d WHERE d.id=records.dataset_id AND d.owner_id=?)",
                    (did, rid, owner),
                )
                record = self.db.sql(
                    conn,
                    "SELECT r.display_name FROM records r JOIN datasets d ON d.id=r.dataset_id WHERE d.owner_id=? AND d.id=? AND r.record_id=?",
                    (owner, did, rid),
                ).fetchone()
                if not record:
                    raise LookupError("Registro não encontrado.")
                name = name or record["display_name"]
            existing = self.db.sql(
                conn,
                "SELECT b.id,b.crm_contact_id FROM brands b LEFT JOIN brand_record_links l ON l.brand_id=b.id LEFT JOIN crm_contacts c ON c.id=b.crm_contact_id AND c.owner_id=b.owner_id WHERE b.owner_id=? AND ((b.crm_contact_id=? AND b.crm_contact_id<>'') OR (l.dataset_id=? AND l.record_id=? AND l.dataset_id<>'') OR (c.source_dataset=? AND c.source_record=? AND c.source_dataset<>'')) ORDER BY b.created_at LIMIT 1",
                (owner, cid, did, rid, did, rid),
            ).fetchone()
            if existing:
                if cid and not existing["crm_contact_id"]:
                    self.db.sql(
                        conn, "DELETE FROM brand_chat_turns WHERE brand_id=?", (existing["id"],)
                    )
                    self.db.sql(
                        conn,
                        "UPDATE brands SET crm_contact_id=?,revision=revision+1 WHERE id=? AND owner_id=?",
                        (cid, existing["id"], owner),
                    )
                elif cid and existing["crm_contact_id"] != cid:
                    raise ValueError(
                        "Registro já vinculado a outro contato; revise a associação na marca."
                    )
                return {"id": existing["id"], "created": False}
            if (
                self.db.sql(
                    conn, "SELECT COUNT(*) AS n FROM brands WHERE owner_id=?", (owner,)
                ).fetchone()["n"]
                >= 100
            ):
                raise ValueError("Limite de projetos atingido.")
            bid = uuid4().hex
            self.db.sql(
                conn,
                "INSERT INTO brands(id,owner_id,name,objective,crm_contact_id,created_at,updated_at,revision) VALUES (?,?,?,?,?,?,?,0)",
                (bid, owner, name[:120], payload.objective, cid, now(), now()),
            )
            if did:
                self.db.sql(
                    conn,
                    "INSERT INTO brand_record_links(brand_id,dataset_id,record_id) VALUES (?,?,?)",
                    (bid, did, rid),
                )
            return {"id": bid, "created": True}

    def view(self, owner, bid):
        with self.db.connect() as conn:
            brand = self.require(conn, owner, bid)
            rows = self.events(conn, bid)
            link = self.db.sql(
                conn,
                "SELECT l.dataset_id,l.record_id,r.display_name,r.segment,d.name AS dataset_name FROM brand_record_links l JOIN datasets d ON d.id=l.dataset_id JOIN records r ON r.dataset_id=l.dataset_id AND r.record_id=l.record_id WHERE l.brand_id=? AND d.owner_id=?",
                (bid, owner),
            ).fetchone()
            if not link and brand["crm_contact_id"]:
                link = self.db.sql(
                    conn,
                    "SELECT r.dataset_id,r.record_id,r.display_name,r.segment,d.name AS dataset_name FROM crm_contacts c JOIN datasets d ON d.id=c.source_dataset JOIN records r ON r.dataset_id=d.id AND r.record_id=c.source_record WHERE c.id=? AND c.owner_id=? AND d.owner_id=?",
                    (brand["crm_contact_id"], owner, owner),
                ).fetchone()
        from .discovery import DiscoveryStore

        linked_diagnostics = []
        if brand["crm_contact_id"] and CRMStore(self.db).get(owner, brand["crm_contact_id"]):
            snapshot, stamp = DiscoveryStore(self.db).get(
                owner, "crm", brand["crm_contact_id"], brand["crm_contact_id"]
            )
            if stamp:
                linked_diagnostics.append(
                    {
                        "origin": "CRM",
                        "updated_at": stamp,
                        "snapshot": snapshot.model_dump(mode="json"),
                    }
                )
        if link:
            snapshot, stamp = DiscoveryStore(self.db).get(
                owner, "record", link["dataset_id"], link["record_id"]
            )
            if stamp:
                linked_diagnostics.append(
                    {
                        "origin": "base",
                        "updated_at": stamp,
                        "snapshot": snapshot.model_dump(mode="json"),
                    }
                )
        services = {}
        metrics = {}
        plans = {}
        for e in rows:
            p = {**e["payload"], "recorded_at": e["created_at"]}
            if e["kind"] == "service":
                services[p["service_id"]] = p
            elif e["kind"] == "metric":
                metrics[(p["service_id"], p["metric"], p["period"])] = p
            elif e["kind"] == "plan":
                plans[p["item_id"]] = p
        from . import specialists
        from .governance import eligible
        from .sales_chat import CARDS, citation

        inventory = []
        for sid, entry in CATALOG.items():
            current = services.get(
                sid,
                {
                    "service_id": sid,
                    "presence": "unknown",
                    "need": "unknown",
                    "stage": "not_discussed",
                    "revision": 0,
                },
            )
            gap = current["need"] == "recommended" and current["stage"] == "not_discussed"
            ref_sid = {"PD-03": "PD-01", "SM-01": "MK-01"}.get(sid, sid)
            cards = [
                specialists.citation(c)
                for c in specialists.CARDS.values()
                if c["service_id"] == ref_sid and eligible("specialists", c["chunk_id"])
            ][:2]
            if eligible("sales", "DIS-05"):
                cards.append(citation(CARDS["DIS-05"]))
            inventory.append(
                {
                    **current,
                    "name": entry["name"],
                    "family": entry["family"],
                    "problem": entry["problem"],
                    "scope_status": entry.get("scope_status"),
                    "unexplored": gap,
                    "sources": cards,
                    "next_question": (
                        "Como a marca atende hoje à necessidade de "
                        + entry["problem"].lower()
                        + "? Quais resultados e dificuldades consegue confirmar?"
                    )
                    if current["presence"] == "unknown"
                    else "Qual mudança seria prioritária, por quê e como acompanhar o resultado?",
                }
            )
        ms = sorted(metrics.values(), key=lambda x: (x["service_id"], x["metric"], x["period"]))
        for i, item in enumerate(ms):
            label, unit, direction = METRICS[item["metric"]]
            previous = next(
                (
                    old
                    for old in reversed(ms[:i])
                    if (old["service_id"], old["metric"]) == (item["service_id"], item["metric"])
                ),
                None,
            )
            item.update(
                label=label,
                unit=unit,
                delta=item["value"] - previous["value"] if previous else None,
                previous_period=previous["period"] if previous else None,
                target_met=(
                    item["value"] <= item["target"]
                    if direction == "down"
                    else item["value"] >= item["target"]
                )
                if item["target"] is not None and direction != "neutral"
                else None,
            )
        counts = {stage: sum(x["stage"] == stage for x in inventory) for stage in STAGES}
        decided = counts["won"] + counts["lost"]
        contact = (
            CRMStore(self.db).get(owner, brand["crm_contact_id"])
            if brand["crm_contact_id"]
            else None
        )
        if (
            contact
            and link
            and contact.get("source_dataset")
            and (contact["source_dataset"], contact["source_record"])
            != (link["dataset_id"], link["record_id"])
        ):
            # Fail closed on inconsistent explicit associations; do not expose unrelated row to chat.
            link = None
            linked_diagnostics = [x for x in linked_diagnostics if x["origin"] != "base"]
        return {
            "brand_id": bid,
            "linked_diagnostics": linked_diagnostics,
            "record": dict(link) if link else None,
            "crm_contact_id": contact["id"] if contact else "",
            "segment": (contact or {}).get("segment") or (link["segment"] if link else ""),
            "inventory": inventory,
            "metrics": ms,
            "plans": list(plans.values()),
            "history": [e for e in reversed(rows) if e["kind"] == "service"][:100],
            "indicators": {
                "coverage": sum(x["presence"] != "unknown" for x in inventory),
                "total": len(inventory),
                "unexplored": sum(x["unexplored"] for x in inventory),
                "stages": counts,
                "win_rate": counts["won"] / decided if decided else None,
                "planned": len(plans),
                "delivered": sum(x["status"] == "delivered" for x in plans.values()),
            },
            "metric_catalog": [{"id": k, "label": v[0], "unit": v[1]} for k, v in METRICS.items()],
        }

    def plan_draft(self, owner, bid, service_id, month):
        state = self.view(owner, bid)
        selected = next((r for r in state["inventory"] if r["service_id"] == service_id), None)
        if not selected:
            raise ValueError("Serviço desconhecido.")
        with self.db.connect() as conn:
            brand = self.require(conn, owner, bid)
        templates = {
            "MK-01": [
                "Semana 1: peças de descoberta e proposta de valor.",
                "Semana 2: conteúdo educativo e dúvidas frequentes.",
                "Semana 3: prova verificável com autorização.",
                "Semana 4: convite para conversa, com revisão de interações.",
            ],
            "SM-01": [
                "Semana 1: revisar bio, oferta, canais e frequência viável.",
                "Semana 2: produzir conteúdo educativo e de descoberta.",
                "Semana 3: organizar respostas e prova de valor autorizada.",
                "Semana 4: testar chamada para contato e revisar alcance e leads.",
            ],
            "MK-02": [
                "Semana 1: confirmar pauta, público e objetivo editorial.",
                "Semana 2: criar esboços e materiais por etapa da jornada.",
                "Semana 3: revisar linguagem, fontes e ativos.",
                "Semana 4: organizar publicação e avaliar feedback.",
            ],
            "PD-01": [
                "Semana 1: briefing, arquitetura de informação e serviços.",
                "Semana 2: rascunho de home, sobre, portfólio autorizado e contato.",
                "Semana 3: revisar copy, acessibilidade e navegação.",
                "Semana 4: validar versão e mensuração com critérios de aceite.",
            ],
            "PD-03": [
                "Semana 1: confirmar oferta, público e objetivo de conversão.",
                "Semana 2: estruturar headline, benefícios verificáveis, dúvidas e CTA.",
                "Semana 3: revisar formulário, privacidade e mobile.",
                "Semana 4: validar experiência e mensuração sem prometer conversão.",
            ],
            "PM-01": [
                "Semana 1: conferir objetivo, conta, orçamento autorizado e destino.",
                "Semana 2: preparar criativos e hipóteses de teste.",
                "Semana 3: acompanhar métricas reais e atendimento.",
                "Semana 4: relatório com custos, conversões confirmadas e próximos testes.",
            ],
            "AC-01": [
                "Confirmar interesse e escopo de triagem.",
                "Identificar profissional habilitado e ambiente apropriado.",
                "Registrar o encaminhamento autorizado, sem armazenar documentos fiscais.",
                "Confirmar andamento administrativo sem interpretar dados fiscais.",
            ],
            "ED-01": [
                "Confirmar habilidades e público da formação.",
                "Definir objetivos observáveis e responsável.",
                "Propor módulos, materiais e atividades sujeitos a aprovação.",
                "Registrar participação, avaliação e feedback.",
            ],
        }
        steps = templates.get(
            service_id,
            [
                "Semana 1: confirmar objetivo, necessidade e escopo autorizado.",
                "Semana 2: preparar material ou protótipo revisável.",
                "Semana 3: testar com o responsável, registrar feedback e ajustar.",
                "Semana 4: validar entrega, critérios de aceite e métricas observadas.",
            ],
        )
        suffix = (
            "Escopo candidato: confirmar oferta e capacidade antes de executar."
            if selected["scope_status"] != "approved_working_scope"
            else "Confirme escopo contratado antes de executar."
        )
        return {
            "title": f"{selected['name']} — {month}",
            "material": f"Objetivo declarado: {brand['objective']}\nRascunho para revisão — {month}. {suffix}\n"
            + "\n".join(steps)
            + "\nRegistrar fonte, período, responsável e evidências de execução; não prometer resultados.",
            "sources": selected["sources"],
        }

    def chat_state(self, owner, bid):
        with self.db.connect() as conn:
            brand = self.require(conn, owner, bid, True)
            guard = self.db.sql(
                conn, "SELECT epoch FROM brand_chat_guards WHERE brand_id=?", (bid,)
            ).fetchone()
            turns = [
                json.loads(r["payload"])
                for r in self.db.sql(
                    conn,
                    "SELECT payload FROM brand_chat_turns WHERE brand_id=? ORDER BY sequence",
                    (bid,),
                ).fetchall()
            ]
            return turns, guard["epoch"] if guard else "", brand["revision"]

    def turns(self, owner, bid):
        return self.chat_state(owner, bid)[0]

    def save_turn(self, owner, bid, expected, epoch, revision, turn):
        with self.db.connect() as conn:
            brand = self.require(conn, owner, bid, True)
            guard = self.db.sql(
                conn, "SELECT epoch FROM brand_chat_guards WHERE brand_id=?", (bid,)
            ).fetchone()
            current_epoch = guard["epoch"] if guard else ""
            n = self.db.sql(
                conn, "SELECT COUNT(*) AS n FROM brand_chat_turns WHERE brand_id=?", (bid,)
            ).fetchone()["n"]
            if n != expected or epoch != current_epoch or brand["revision"] != revision:
                raise ValueError("Chat ou marca alterados; recarregue para continuar.")
            if n >= 100:
                raise ValueError("Limite de conversa atingido; inicie nova conversa.")
            turn["id"] = n + 1
            self.db.sql(
                conn,
                "INSERT INTO brand_chat_turns(brand_id,sequence,payload) VALUES (?,?,?)",
                (bid, n + 1, j(turn)),
            )
        return turn

    def clear_chat(self, owner, bid):
        with self.db.connect() as conn:
            self.require(conn, owner, bid, True)
            self.db.sql(conn, "DELETE FROM brand_chat_turns WHERE brand_id=?", (bid,))
            self.db.sql(
                conn,
                "INSERT INTO brand_chat_guards(brand_id,epoch) VALUES (?,?) ON CONFLICT(brand_id) DO UPDATE SET epoch=excluded.epoch",
                (bid, uuid4().hex),
            )
        return {"cleared": True}

    def overview(self, owner):
        with self.db.connect() as conn:
            ids = [
                r["id"]
                for r in self.db.sql(
                    conn, "SELECT id FROM brands WHERE owner_id=?", (owner,)
                ).fetchall()
            ]
        projects = [self.view(owner, bid) for bid in ids]
        views = [p["indicators"] for p in projects]
        per_service = []
        for sid, service in CATALOG.items():
            entries = [row for p in projects for row in p["inventory"] if row["service_id"] == sid]
            counts = {stage: sum(row["stage"] == stage for row in entries) for stage in STAGES}
            decided_count = counts["won"] + counts["lost"]
            per_service.append(
                {
                    "name": service["name"],
                    "service_id": sid,
                    "unexplored": sum(row["unexplored"] for row in entries),
                    "stages": counts,
                    "win_rate": counts["won"] / decided_count if decided_count else None,
                }
            )
        stages = {key: sum(v["stages"][key] for v in views) for key in STAGES}
        decided = stages["won"] + stages["lost"]
        return {
            "brands": len(ids),
            "per_service": per_service,
            "stages": stages,
            "unexplored": sum(v["unexplored"] for v in views),
            "coverage": sum(v["coverage"] for v in views),
            "total": sum(v["total"] for v in views),
            "win_rate": stages["won"] / decided if decided else None,
            "planned": sum(v["planned"] for v in views),
            "delivered": sum(v["delivered"] for v in views),
        }
