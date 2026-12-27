"""Closed, typed query routes. Structured counts never use a language model."""

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4
import logging
import time
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .agent import guarded
from .query_analysis import analyze_query
from .storage import norm
from .governance import inventory, approved_ids, operating_mode
from .sales_chat import ChatInput, chat
from .crm import CRMStore
from .contact_policy import classify_contact


class QueryPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Literal[
        "count", "list", "commercial_advice", "relationship", "analytics", "clarification"
    ]
    routes: list[Literal["records", "knowledge", "relationship", "analytics"]] = Field(max_length=4)
    status: Literal["ready", "needs_clarification"]
    subqueries: list[str] = Field(default_factory=list, max_length=3)


class AdaptiveInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=600)
    dataset_id: str = Field(default="", max_length=80)
    contact_id: str = Field(default="", max_length=80)
    operation: Literal["auto", "count", "list", "knowledge", "relationship", "analytics"] = "auto"
    segment: str = Field(default="", max_length=160)
    city: str = Field(default="", max_length=160)
    cnpj: str = Field(default="", pattern=r"^(|[0-9]{14})$")
    search: str = Field(default="", max_length=160)
    start: datetime | None = None
    end: datetime | None = None
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=25, ge=1, le=100)

    @model_validator(mode="after")
    def check(self):
        if guarded(self.query) or any(guarded(x) for x in [self.segment, self.city, self.search]):
            raise ValueError("Entrada não permitida.")
        if (self.start is None) != (self.end is None):
            raise ValueError("Informe início e fim do período.")
        if self.start and self.end:
            if (
                self.start.utcoffset() is None
                or self.end.utcoffset() is None
                or self.start >= self.end
            ):
                raise ValueError("Período inválido: use datas com fuso e fim posterior ao início.")
        return self


def plan(p):
    q = norm(p.query)
    op = p.operation
    if op == "auto":
        if any(
            t in q
            for t in ("taxa de resposta", "envios confirmados", "metricas", "conversao por canal")
        ):
            op = "analytics"
        elif q.startswith(("quantas empresas", "quantos registros", "total da base")):
            op = "count"
        elif q.startswith(("liste ", "listar ", "buscar ", "quais empresas")):
            op = "list"
        elif p.contact_id:
            op = "relationship"
        elif any(t in q for t in ("este contato", "esse contato", "ultima interacao")):
            op = "relationship"
        else:
            op = "knowledge"
    routes = {
        "count": ["records"],
        "list": ["records"],
        "analytics": ["analytics"],
        "relationship": ["relationship", "knowledge"],
        "knowledge": ["knowledge"],
    }[op]
    ready = not (
        (op in ("count", "list") and not p.dataset_id)
        or (op == "relationship" and not p.contact_id)
        or (op == "analytics" and not p.start)
    )
    return QueryPlan(
        intent={"knowledge": "commercial_advice"}.get(op, op) if ready else "clarification",
        routes=routes,
        status="ready" if ready else "needs_clarification",
        subqueries=list(analyze_query(p.query).subqueries),
    )


def structured(db, owner, p):
    dataset = db.dataset(p.dataset_id, owner)
    if not dataset:
        raise LookupError("Base não encontrada.")
    filters = {"segment": p.segment, "city": p.city, "cnpj": p.cnpj}
    where = ["d.owner_id=?", "r.dataset_id=?"]
    args = [owner, p.dataset_id]
    for key, value in filters.items():
        if value:
            if not dataset["mapping"].get(key):
                raise ValueError("Campo de filtro não mapeado.")
            where.append("r." + key + "=?")
            args.append(value)
    if p.search:
        for token in norm(p.search).split()[:8]:
            where.append("r.search_text LIKE ? ESCAPE '!'")
            args.append("%" + token.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%")
    base = " FROM records r JOIN datasets d ON d.id=r.dataset_id WHERE " + " AND ".join(where)
    with db.connect() as conn:
        total = db.sql(conn, "SELECT COUNT(*) AS total" + base, args).fetchone()["total"]
        rows = db.sql(
            conn,
            "SELECT r.record_id,r.display_name,r.segment,r.city,r.cnpj"
            + base
            + " ORDER BY r.ordinal LIMIT ? OFFSET ?",
            [*args, p.limit, p.offset],
        ).fetchall()
    return {
        "total": total,
        "items": [dict(r) for r in rows],
        "dataset_id": p.dataset_id,
        "source": dataset["source"],
        "filters": {**filters, "search": p.search},
        "offset": p.offset,
        "limit": p.limit,
        "scope_note": "Somente a base selecionada; não representa todo o mercado.",
    }


def metrics(db, owner, start, end):
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    with db.connect() as conn:
        rows = db.sql(
            conn,
            """WITH sent AS (
            SELECT e.contact_id,e.channel,MIN(e.occurred_at) AS first_sent
            FROM crm_confirmed_events e JOIN crm_contacts c ON c.id=e.contact_id
            WHERE c.owner_id=? AND e.event_type='sent_confirmed' AND e.occurred_at>=? AND e.occurred_at<?
            GROUP BY e.contact_id,e.channel
            )
            SELECT s.channel,COUNT(*) AS sent_contacts,
            SUM(CASE WHEN EXISTS (
                SELECT 1 FROM crm_confirmed_events e
                WHERE e.contact_id=s.contact_id AND e.channel=s.channel AND e.event_type='response_confirmed'
                AND e.occurred_at>=s.first_sent AND e.occurred_at<?
            ) THEN 1 ELSE 0 END) AS responded_contacts
            FROM sent s GROUP BY s.channel ORDER BY s.channel""",
            (owner, start.isoformat(), end.isoformat(), end.isoformat()),
        ).fetchall()
    channels = [
        {
            **dict(r),
            "response_rate": r["responded_contacts"] / r["sent_contacts"]
            if r["sent_contacts"]
            else None,
        }
        for r in rows
    ]
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "cohort": "Contatos distintos por canal com envio confirmado e resposta posterior no mesmo período; não mede atribuição causal.",
        "channels": channels,
        "no_confirmed_sends": not channels,
    }


def execute(db, owner, p):
    begin = time.perf_counter()
    trace = uuid4().hex
    query_plan = plan(p)
    result = {"plan": query_plan.model_dump(), "trace_id": trace, "delivery": {"sent": False}}
    # Validate selected scopes before retrieval, even if a route does not use both.
    contact = None
    if p.dataset_id and not db.dataset(p.dataset_id, owner):
        raise LookupError("Base não encontrada.")
    store = CRMStore(db)
    if p.contact_id:
        contact = store.get(owner, p.contact_id)
        if not contact:
            raise LookupError("Contato não encontrado.")
    if query_plan.status != "ready":
        result["answer"] = "Selecione a base, o contato ou o período necessário para a consulta."
    elif "records" in query_plan.routes:
        if p.start or p.end:
            raise ValueError("Consulta de registros não tem filtro temporal definido.")
        # Natural-language filters must not be silently ignored: require structured filter or exact unfiltered request.
        if (
            p.operation == "auto"
            and not any((p.segment, p.city, p.cnpj, p.search))
            and norm(p.query).strip(" ?.")
        ):
            if norm(p.query).strip(" ?.") not in (
                "quantas empresas",
                "quantos registros",
                "total da base",
                "quantas empresas temos",
                "quantos registros na base",
                "liste empresas",
                "listar empresas",
                "quais empresas",
            ):
                result["plan"]["status"] = "needs_clarification"
                result["answer"] = "Confirme o filtro de segmento, cidade, CNPJ ou termo textual."
                return result
        data = structured(db, owner, p)
        if query_plan.intent == "count":
            data["items"] = []
        result.update(data)
        result["answer"] = f"{data['total']} registros na base selecionada."
    elif "analytics" in query_plan.routes:
        result["metrics"] = metrics(db, owner, p.start, p.end)
        result["answer"] = "Resultados de eventos explicitamente confirmados no período."
    else:
        if contact:
            signal = classify_contact(p.query).signal
            if signal != "none":
                store.place_hold(owner, contact["id"], signal)
        state = store.state(owner, contact) if contact else None
        result["commercial"] = chat(
            ChatInput(question=p.query, crm_contact_id=p.contact_id, llm_consent=False),
            contact,
            bool(state and state["blocked"]),
            state,
        )
        result["answer"] = result["commercial"]["answer"]
    logging.getLogger("noria.adaptive").info(
        "trace_id=%s stage=routing status=%s duration_ms=%.2f",
        trace,
        result["plan"]["status"],
        (time.perf_counter() - begin) * 1000,
    )
    return result


def corpus_status():
    return {
        "mode": operating_mode(),
        "collections": [
            {
                **{k: v for k, v in inventory(c).items() if k != "card_ids"},
                "approved_count": len(approved_ids(c)),
            }
            for c in ("sales", "branding", "specialists")
        ],
    }
