"""Private relationship CRM. Prospecting and external delivery remain separate."""

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4, uuid5, NAMESPACE_URL
import json
import hashlib
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .agent import CATALOG, KNOWLEDGE, guarded
from .contact_policy import classify_contact, Signal
from .storage import Database, j, now
from .sdr import SDRProfile, SDROpenInput, prepare_link
from .specialists import (
    SERVICES_EXTENSION,
    select as select_experts,
    REFERENCES as EXPERT_REFERENCES,
)

Stage = Literal[
    "contatado", "qualificado", "reuniao", "proposta", "ganho", "perdido", "nao_contatar"
]
Objection = Literal["none", "price", "time", "trust", "provider", "priority", "refusal"]
Channel = Literal["whatsapp", "instagram", "phone", "meeting", "email", "other"]
ACTIVE = ("contatado", "qualificado", "reuniao", "proposta", "ganho")
SOURCE_STAGES = ("contatado", "reuniao", "proposta", "ganho", "perdido")
# Creative services are an explicitly requested marketing-company offer. This overlay does
# not silently rewrite the historical NÓRIA/GYRA corpus or establish commercial prices.
CREATIVE = {
    "id": "MK-01",
    "name": "Criativos e conteúdo visual",
    "family": "Marketing",
    "problem": "Comunicar uma oferta com clareza e consistência",
    "deliverables": [
        "Briefing",
        "Criativos para Instagram: posts, carrosséis e stories conforme escopo",
        "Criativos para anúncios e peças comerciais conforme escopo",
        "Revisão conforme escopo",
    ],
    "prerequisites": ["Objetivo, público, identidade e materiais aprovados"],
    "exclusions": ["Mídia paga, volume ilimitado, resultado de vendas garantido"],
    "pricing_model": "orçamento por escopo",
    "price_brl": None,
    "scope_status": "proposed_scope_confirm_before_sale",
}
# Proposed own-brand services (not an approved price list or promise of delivery).
BRANDING_SERVICES = [
    {
        "id": "BR-01",
        "name": "Branding e posicionamento",
        "family": "Marketing",
        "problem": "Esclarecer oferta, público e posicionamento",
        "deliverables": [
            "Briefing e diagnóstico textual",
            "Proposta de posicionamento",
            "Plano priorizado sujeito à revisão",
        ],
        "prerequisites": ["Materiais e objetivos fornecidos", "Escopo aprovado pelo operador"],
        "exclusions": [
            "Pesquisa externa automática",
            "Garantia de aumento de conversão",
            "Identidade visual sem escopo",
        ],
        "pricing_model": "orçamento por escopo",
        "price_brl": None,
        "scope_status": "proposed_scope_confirm_before_sale",
    },
    {
        "id": "BR-02",
        "name": "Identidade visual e direção de arte",
        "family": "Marketing",
        "problem": "Traduzir estratégia em aplicações coerentes",
        "deliverables": [
            "Direção de arte proposta",
            "Logotipo, identidade visual e aplicações conforme escopo contratado",
            "Manual de marca conforme escopo",
            "Regras de uso e revisão",
        ],
        "prerequisites": [
            "Estratégia, referências e objetivos aprovados",
            "Capacidade de produção confirmada",
        ],
        "exclusions": [
            "Reprodução de marcas de terceiros",
            "Certificação visual por descrição textual",
            "Garantia de resultados",
        ],
        "pricing_model": "orçamento por escopo",
        "price_brl": None,
        "scope_status": "proposed_scope_confirm_before_sale",
    },
]
SERVICES = {c["id"]: c for c in [CREATIVE, *BRANDING_SERVICES, *CATALOG, *SERVICES_EXTENSION]}


class CRMInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    company: str = Field(min_length=1, max_length=160)
    segment: str = Field(default="", max_length=100)
    service_id: str = Field(default="", max_length=20)
    profile: SDRProfile = Field(default_factory=SDRProfile)

    @model_validator(mode="after")
    def check(self):
        if self.service_id and self.service_id not in SERVICES:
            raise ValueError("Serviço fora do catálogo.")
        if any(guarded(x) for x in (self.name, self.company, self.segment)):
            raise ValueError("Entrada rejeitada pelo guardrail.")
        return self


class CRMCreate(CRMInput):
    initial_note: str = Field(min_length=1, max_length=800)
    initial_channel: Channel = "other"
    source_dataset: str = Field(default="", max_length=80)
    source_record: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def source_check(self):
        if bool(self.source_dataset) != bool(self.source_record) or guarded(self.initial_note):
            raise ValueError("Origem ou histórico inválido.")
        return self


class CRMEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    stage: Stage
    channel: Channel = "other"
    note: str = Field(min_length=1, max_length=800)
    objection: Objection = "none"
    next_action: str = Field(default="", max_length=240)
    due_at: datetime | None = None
    event_type: Literal[
        "legacy",
        "sent_confirmed",
        "response_confirmed",
        "meeting_held",
        "proposal_confirmed",
        "won_confirmed",
        "lost_confirmed",
        "opted_out",
    ] = "legacy"
    occurred_at: datetime | None = None
    idempotency_key: str = Field(default="", max_length=100)

    @model_validator(mode="after")
    def check(self):
        if self.event_type != "legacy":
            if (
                not self.idempotency_key
                or self.occurred_at is None
                or self.occurred_at.utcoffset() is None
            ):
                raise ValueError(
                    "Eventos confirmados exigem data com fuso e chave de idempotência."
                )
            self.occurred_at = self.occurred_at.astimezone(timezone.utc)
            if self.occurred_at > datetime.now(timezone.utc):
                raise ValueError("Evento confirmado não pode estar no futuro.")
            expected = {
                "meeting_held": "reuniao",
                "proposal_confirmed": "proposta",
                "won_confirmed": "ganho",
                "lost_confirmed": "perdido",
                "opted_out": "nao_contatar",
            }.get(self.event_type)
            if expected and self.stage != expected:
                raise ValueError("Tipo de evento incompatível com estágio.")
        if guarded(self.note) or guarded(self.next_action):
            raise ValueError("Entrada rejeitada pelo guardrail.")
        if bool(self.next_action) != bool(self.due_at):
            raise ValueError("Preencha ação e data juntas.")
        if self.due_at:
            if self.due_at.utcoffset() is None:
                raise ValueError("Data exige fuso horário.")
            self.due_at = self.due_at.astimezone(timezone.utc)
        if (
            self.stage in ("perdido", "nao_contatar") or self.objection == "refusal"
        ) and self.due_at:
            raise ValueError("Encerramento ou recusa não deve gerar follow-up.")
        if self.objection == "refusal" and self.stage != "nao_contatar":
            raise ValueError("Respeite a recusa e marque Não contatar.")
        return self


class HoldReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed_false_positive: Literal[True]


class CRMStore:
    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def row(row):
        if not row:
            return None
        d = dict(row)
        d.update(json.loads(d.pop("payload")))
        d.pop("owner_id", None)
        return d

    def get(self, owner, cid):
        with self.db.connect() as db:
            return self.row(
                self.db.sql(
                    db, "SELECT * FROM crm_contacts WHERE owner_id=? AND id=?", (owner, cid)
                ).fetchone()
            )

    def list(self, owner):
        with self.db.connect() as db:
            return [
                self.row(r)
                for r in self.db.sql(
                    db,
                    "SELECT * FROM crm_contacts WHERE owner_id=? ORDER BY updated_at DESC,id",
                    (owner,),
                ).fetchall()
            ]

    def candidates(self, owner):
        with self.db.connect() as db:
            rows = self.db.sql(
                db,
                """SELECT r.dataset_id,r.record_id,r.display_name,r.segment,d.name AS dataset_name,l.stage
                FROM records r JOIN datasets d ON d.id=r.dataset_id
                JOIN leads l ON l.dataset_id=r.dataset_id AND l.record_id=r.record_id
                WHERE d.owner_id=? AND l.stage IN ('contatado','reuniao','proposta','ganho','perdido')
                ORDER BY l.updated_at DESC LIMIT 500""",
                (owner,),
            ).fetchall()
            return [dict(r) for r in rows]

    def hold(self, owner, cid):
        with self.db.connect() as db:
            row = self.db.sql(
                db,
                """SELECT h.signal,h.created_at FROM crm_contact_holds h
                JOIN crm_contacts c ON c.id=h.contact_id
                WHERE c.owner_id=? AND c.id=? AND h.resolved_at IS NULL""",
                (owner, cid),
            ).fetchone()
        return dict(row) if row else None

    def _place_hold(self, db, owner, cid, signal: Signal):
        if signal == "none":
            return
        if not self.db.sql(
            db, "SELECT id FROM crm_contacts WHERE owner_id=? AND id=?", (owner, cid)
        ).fetchone():
            raise LookupError("Contato não encontrado.")
        self.db.sql(
            db,
            """INSERT INTO crm_contact_holds VALUES (?,?,?,NULL)
            ON CONFLICT(contact_id) DO UPDATE SET
            signal=CASE WHEN crm_contact_holds.resolved_at IS NULL AND crm_contact_holds.signal='refusal'
                THEN 'refusal' ELSE excluded.signal END,
            created_at=CASE WHEN crm_contact_holds.resolved_at IS NULL
                THEN crm_contact_holds.created_at ELSE excluded.created_at END,
            resolved_at=NULL""",
            (cid, signal, now()),
        )

    def place_hold(self, owner, cid, signal: Signal):
        with self.db.connect() as db:
            self._place_hold(db, owner, cid, signal)

    def resolve_review(self, owner, cid):
        with self.db.connect() as db:
            result = self.db.sql(
                db,
                """UPDATE crm_contact_holds SET resolved_at=?
                WHERE contact_id IN (SELECT id FROM crm_contacts WHERE owner_id=? AND id=? AND stage NOT IN ('nao_contatar','perdido'))
                AND resolved_at IS NULL AND signal='review'""",
                (now(), owner, cid),
            )
            if result.rowcount != 1:
                raise ValueError(
                    "Apenas um bloqueio por dúvida pode ser liberado após revisão; recusas exigem encerramento."
                )
        return self.state(owner, self.get(owner, cid))

    def source_blocked(self, owner, did, rid):
        with self.db.connect() as db:
            row = self.db.sql(
                db,
                """SELECT r.cnpj FROM records r JOIN datasets d ON d.id=r.dataset_id
                WHERE d.owner_id=? AND r.dataset_id=? AND r.record_id=?""",
                (owner, did, rid),
            ).fetchone()
            if not row:
                return True
            cnpj = row["cnpj"]
            identity = "cnpj:" + cnpj if cnpj else "record:" + did + ":" + rid
            if self.db.sql(
                db,
                "SELECT 1 FROM record_holds WHERE owner_id=? AND identity_key=?",
                (owner, identity),
            ).fetchone():
                return True
            return bool(
                self.db.sql(
                    db,
                    """SELECT r.record_id FROM records r JOIN datasets d ON d.id=r.dataset_id
                LEFT JOIN crm_contacts c ON c.source_dataset=r.dataset_id AND c.source_record=r.record_id AND c.owner_id=d.owner_id
                LEFT JOIN crm_contact_holds h ON h.contact_id=c.id AND h.resolved_at IS NULL
                LEFT JOIN leads l ON l.dataset_id=r.dataset_id AND l.record_id=r.record_id
                WHERE d.owner_id=? AND ((r.dataset_id=? AND r.record_id=?) OR r.cnpj=?)
                AND (c.stage='nao_contatar' OR h.contact_id IS NOT NULL OR l.stage='nao_contatar') LIMIT 1""",
                    (owner, did, rid, cnpj),
                ).fetchone()
            )

    def place_record_hold(self, owner, did, rid):
        if not self.db.dataset(did, owner):
            raise LookupError("Origem não localizada.")
        record = self.db.record(did, rid)
        if not record:
            raise LookupError("Registro não localizado.")
        identity = "cnpj:" + record["cnpj"] if record["cnpj"] else "record:" + did + ":" + rid
        with self.db.connect() as db:
            self.db.sql(
                db,
                "INSERT INTO record_holds VALUES (?,?,?) ON CONFLICT DO NOTHING",
                (owner, identity, now()),
            )

    def blocked(self, owner, contact):
        if contact["stage"] in ("nao_contatar", "perdido") or self.hold(owner, contact["id"]):
            return True
        if contact["source_dataset"]:
            if not self.db.dataset(contact["source_dataset"], owner):
                return True
            row = self.db.record(contact["source_dataset"], contact["source_record"])
            return (
                not row
                or row["stage"] == "nao_contatar"
                or self.source_blocked(owner, contact["source_dataset"], contact["source_record"])
            )
        return False

    def state(self, owner, contact):
        """Read-only snapshot from confirmed events. Never project raw notes or contact identifiers into the model."""
        hold = self.hold(owner, contact["id"])
        blocked = self.blocked(owner, contact)
        with self.db.connect() as db:
            event = self.db.sql(
                db,
                """SELECT e.stage,e.channel,e.objection,e.created_at
                FROM crm_events e JOIN crm_contacts c ON c.id=e.contact_id
                WHERE c.owner_id=? AND c.id=? ORDER BY e.created_at DESC,e.id LIMIT 1""",
                (owner, contact["id"]),
            ).fetchone()
        return {
            "stage": contact["stage"],
            "objection": contact["objection"],
            "service_id": contact["service_id"],
            "revision": contact["revision"],
            "followup_pending": bool(contact["due_at"]) and not blocked,
            "due_at": contact["due_at"],
            "blocked": blocked,
            "hold": hold,
            "last_event": dict(event) if event else None,
            "source": "confirmed_crm_events",
        }

    def create(self, owner, p: CRMCreate):
        stage = "contatado"
        if p.source_dataset:
            if not self.db.dataset(p.source_dataset, owner):
                raise LookupError("Origem não localizada.")
            row = self.db.record(p.source_dataset, p.source_record)
            if not row:
                raise LookupError("Origem não localizada.")
            if row["stage"] not in SOURCE_STAGES:
                raise ValueError("Origem deve ter contato já registrado.")
            stage = row["stage"]
        cid, t = str(uuid4()), now()
        fields = CRMInput.model_validate(
            p.model_dump(
                exclude={"initial_note", "initial_channel", "source_dataset", "source_record"}
            )
        ).model_dump()
        with self.db.connect() as db:
            self.db.sql(
                db,
                "INSERT INTO crm_contacts VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    cid,
                    owner,
                    p.source_dataset,
                    p.source_record,
                    stage,
                    "none",
                    "",
                    None,
                    j(fields),
                    t,
                    t,
                    0,
                ),
            )
            self.db.sql(
                db,
                "INSERT INTO crm_events VALUES (?,?,?,?,?,?,?,?)",
                (
                    str(uuid4()),
                    cid,
                    stage,
                    p.initial_channel,
                    p.initial_note,
                    "none",
                    t,
                    j({"next_action": "", "due_at": None}),
                ),
            )
            signal = classify_contact(p.initial_note + " " + p.profile.observation).signal
            self._place_hold(db, owner, cid, signal)
        return self.get(owner, cid)

    def update(self, owner, cid, p: CRMInput):
        with self.db.connect() as db:
            r = self.db.sql(
                db, "SELECT * FROM crm_contacts WHERE owner_id=? AND id=?", (owner, cid)
            ).fetchone()
            if not r:
                raise LookupError("Contato não encontrado.")
            old = self.row(r)
            if (old["stage"] == "nao_contatar" or self.hold(owner, cid)) and (
                p.profile.whatsapp_permission or p.profile.instagram_permission
            ):
                raise ValueError("Contato bloqueado.")
            changed = self.db.sql(
                db,
                "UPDATE crm_contacts SET payload=?,updated_at=?,revision=revision+1 WHERE owner_id=? AND id=? AND revision=?",
                (j(p.model_dump()), now(), owner, cid, old["revision"]),
            )
            if changed.rowcount != 1:
                raise ValueError("Contato atualizado em outra tela; recarregue.")
            signal = classify_contact(p.profile.observation).signal
            self._place_hold(db, owner, cid, signal)
        return self.get(owner, cid)

    def history(self, owner, cid):
        with self.db.connect() as db:
            return [
                dict(r)
                for r in self.db.sql(
                    db,
                    """SELECT e.id,e.stage,e.channel,e.note,e.objection,e.created_at,e.schedule
                FROM crm_events e JOIN crm_contacts c ON c.id=e.contact_id
                WHERE c.owner_id=? AND c.id=? ORDER BY e.created_at DESC,e.id""",
                    (owner, cid),
                ).fetchall()
            ]

    def event(self, owner, cid, p: CRMEvent):
        contact = self.get(owner, cid)
        if not contact:
            raise LookupError("Contato não encontrado.")
        eid = (
            str(uuid5(NAMESPACE_URL, j([owner, cid, p.idempotency_key])))
            if p.idempotency_key
            else str(uuid4())
        )
        digest = hashlib.sha256(j(p.model_dump(mode="json")).encode()).hexdigest()
        with self.db.connect() as db:
            prior = self.db.sql(
                db, "SELECT schedule FROM crm_events WHERE id=? AND contact_id=?", (eid, cid)
            ).fetchone()
        if prior:
            if json.loads(prior["schedule"]).get("request_hash") != digest:
                raise ValueError("Chave de idempotência reutilizada com conteúdo diferente.")
            return contact
        signal = classify_contact(p.note).signal
        if signal != "none" and p.stage != "nao_contatar":
            self.place_hold(owner, cid, signal)
            raise ValueError(
                "Sinal de recusa registrado. Revise o bloqueio ou marque Não contatar."
            )
        if self.hold(owner, cid) and p.stage != "nao_contatar":
            raise ValueError("Contato com bloqueio de revisão; resolva antes de avançar a etapa.")
        if contact["stage"] == "nao_contatar" and p.stage != "nao_contatar":
            raise ValueError("Não contatar é bloqueio permanente neste fluxo.")
        if self.blocked(owner, contact) and p.due_at:
            raise ValueError("Contato bloqueado ou encerrado; não agende novo retorno.")
        t = now()
        due = p.due_at.isoformat() if p.due_at else None
        fields = CRMInput.model_validate(
            {k: contact[k] for k in CRMInput.model_fields}
        ).model_dump()
        if p.stage == "nao_contatar":
            fields["profile"]["whatsapp_permission"] = False
            fields["profile"]["instagram_permission"] = False
        with self.db.connect() as db:
            updated = self.db.sql(
                db,
                """UPDATE crm_contacts SET stage=?,objection=?,next_action=?,due_at=?,payload=?,updated_at=?,revision=revision+1
                WHERE owner_id=? AND id=? AND revision=?""",
                (
                    p.stage,
                    p.objection,
                    p.next_action,
                    due,
                    j(fields),
                    t,
                    owner,
                    cid,
                    contact["revision"],
                ),
            )
            if updated.rowcount != 1:
                raise ValueError("Contato atualizado em outra tela; recarregue.")
            self.db.sql(
                db,
                "INSERT INTO crm_events VALUES (?,?,?,?,?,?,?,?)",
                (
                    eid,
                    cid,
                    p.stage,
                    p.channel,
                    p.note,
                    p.objection,
                    t,
                    j(
                        {
                            "next_action": p.next_action,
                            "due_at": due,
                            "event_type": p.event_type,
                            "occurred_at": p.occurred_at.isoformat() if p.occurred_at else None,
                            "confirmed_by": owner if p.event_type != "legacy" else None,
                            "request_hash": digest,
                        }
                    ),
                ),
            )
            if p.event_type != "legacy":
                self.db.sql(
                    db,
                    "INSERT INTO crm_confirmed_events VALUES (?,?,?,?,?,?)",
                    (eid, cid, p.channel, p.event_type, p.occurred_at.isoformat(), owner),
                )
        return self.get(owner, cid)

    def reminders(self, owner):
        # Compare canonical UTC timestamps; no automatic contact sending.
        t = now()
        return [
            c
            for c in self.list(owner)
            if c["due_at"] and c["due_at"] <= t and not self.blocked(owner, c)
        ]


OBJECTIONS = {
    "price": (
        "OBJ-02",
        "investimento percepção de valor alternativas escopo",
        "Entendo que o investimento precisa fazer sentido. O que pesa mais hoje: valor disponível, prazo ou o retorno esperado? Podemos avaliar um escopo menor sem comprometer o essencial.",
    ),
    "time": (
        "OBJ-03",
        "tempo implementação prioridade cronograma",
        "Entendo que sua agenda está cheia. Qual momento seria mais adequado para avaliarmos uma implantação por etapas?",
    ),
    "trust": (
        "OBJ-04",
        "confiança segurança titularidade evidência",
        "Faz sentido querer segurança antes de decidir. Posso explicar como definimos escopo, aprovação, acesso e entrega. Qual ponto você gostaria de verificar primeiro?",
    ),
    "provider": (
        "OBJ-05",
        "fornecedor atual comparação critérios",
        "Entendo que vocês já têm um fornecedor. Não quero substituir algo que funciona. Existe alguma necessidade complementar que ainda merece atenção?",
    ),
    "priority": (
        "OBJ-03",
        "prioridade decisão impacto",
        "Entendo que isso pode não ser prioridade agora. Prefere que encerremos por enquanto ou existe um momento adequado para retomar?",
    ),
}

STAGE_GUIDE = {
    "contatado": (
        "FUP-01",
        "retorno contextual abordagem consultiva",
        "Queria retomar nossa conversa e entender o que seria mais útil para vocês agora.",
    ),
    "qualificado": (
        "DIS-05",
        "qualificação objetivo critério de sucesso",
        "Qual seria um resultado concreto que faria esse projeto valer a pena para vocês?",
    ),
    "reuniao": (
        "FUP-02",
        "recapitulação reunião próximos passos",
        "Gostaria de confirmar os pontos conversados e alinhar o próximo passo. O que precisa ficar mais claro?",
    ),
    "proposta": (
        "FUP-03",
        "proposta escopo decisão sem pressão",
        "Você conseguiu avaliar a proposta? Posso esclarecer o escopo ou ajustar uma alternativa, se fizer sentido.",
    ),
    "ganho": (
        "FUP-05",
        "onboarding acompanhamento pós contratação",
        "Gostaria de alinhar o próximo passo da entrega e confirmar se há alguma dúvida sobre o trabalho combinado.",
    ),
}


def guide(contact, blocked):
    if blocked:
        return {
            "status": "blocked",
            "reason": "Contato encerrado ou bloqueado. Respeite a decisão e não prepare nova abordagem.",
        }
    service = SERVICES.get(contact["service_id"])
    anchor, topic, body = OBJECTIONS.get(contact["objection"], STAGE_GUIDE[contact["stage"]])
    context = contact["profile"]["observation"].lower()
    focus = ""
    for terms, label in (
        (("agenda", "agend"), "organização dos agendamentos"),
        (("criativo", "conteúdo", "post"), "clareza da comunicação visual"),
        (("whatsapp", "direct", "mensagem"), "organização das solicitações pelos canais"),
        (("site", "landing"), "apresentação da oferta e caminho de contato"),
        (("manual", "retrabalho", "automação"), "simplificação do processo"),
    ):
        if any(term in context for term in terms):
            focus = label
            break
    query = topic + " " + (service["name"] if service else "descoberta comercial") + " " + focus
    retrieved = KNOWLEDGE.search(query, k=5)
    index = {c["chunk_id"]: c for c in KNOWLEDGE.cards}
    ids = list(dict.fromkeys([anchor, "VAL-01", *(c["chunk_id"] for c in retrieved)]))[:7]
    sources = [
        {
            "id": i,
            "title": index[i]["title"],
            "principle": index[i]["principle"],
            "references": index[i]["reference_ids"],
        }
        for i in ids
        if i in index
    ]
    expert_cards = (
        select_experts(service["id"], topic + " " + service["name"], 1) if service else []
    )
    sources.extend(
        {
            "id": c["chunk_id"],
            "title": c["title"],
            "principle": c["principle"],
            "references": [
                EXPERT_REFERENCES[r]["author"] + " — " + EXPERT_REFERENCES[r]["title"]
                for r in c["reference_ids"]
            ],
        }
        for c in expert_cards
    )
    first = contact["name"].strip()[:90]
    intro = f"Olá, {first}! Sou da NÓRIA."
    linked = f" Sobre {service['name'].lower()} para {contact['company']}, " if service else " "
    # Service selection + stage/objection + named contact, with observation as private context.
    if service:
        linked += "a ideia é avaliar como podemos ajudar. "
    if focus and contact["objection"] == "none" and contact["stage"] != "ganho":
        linked += f"Faz sentido priorizarmos {focus}? "
    difference = {
        "MK-01": "Briefing e peças alinhadas ao objetivo, com formatos e revisões definidos.",
        "BR-01": "Diagnóstico com evidências e proposta de posicionamento sujeita à revisão.",
        "BR-02": "Direção original fundamentada na estratégia e escopo de aplicações confirmado.",
        "PD-01": "Site responsivo com caminho de contato e mensuração quando configurada.",
        "OI-01": "Mapeamento do processo, automação autorizada e teste antes da entrega.",
        "CD-02": "Pipeline, lembretes e critérios de acompanhamento claros.",
    }.get(
        contact["service_id"],
        "Diagnóstico, escopo acordado, critérios de aceitação e acompanhamento.",
    )
    return {
        "status": "review_required",
        "draft": intro + linked + body,
        "service": service,
        "differential": difference,
        "steps": index.get(anchor, {}).get("procedure", [])[:3]
        + ([expert_cards[0]["procedure"][0]] if expert_cards else []),
        "focus": focus,
        "context": contact["profile"]["observation"],
        "context_source": contact["profile"]["source"],
        "next_action": contact["next_action"]
        or "Confirme necessidade, prioridade e próximo passo de comum acordo.",
        "sources": sources,
        "mode": "rag_controlled_draft",
        "objection": contact["objection"],
        "caution": "Diferenciais são escopo proposto; confirme entregas e evidências antes de prometer resultados.",
    }


def link(contact, blocked, payload: SDROpenInput):
    if blocked:
        raise ValueError("Contato bloqueado ou encerrado.")
    return prepare_link({"stage": contact["stage"]}, contact["profile"], payload)
