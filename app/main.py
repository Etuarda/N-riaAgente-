from contextlib import asynccontextmanager
import csv, os, json, secrets, re, collections, contextvars, time, threading
from pathlib import Path
from urllib.parse import urlparse
import httpx
from fastapi import FastAPI, HTTPException, Header, Query, Request, Depends
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.staticfiles import StaticFiles
from .api_models import CSVInput, ImportInput, DiagnoseInput, LeadInput, AskInput, WebInput
from typing import Literal
from .config import MAX_UPLOAD, ROOT
from .storage import Database, norm
from .ingestion import parse_csv, mapping_suggestions, profile, ALIASES
from .agent import (
    run_diagnosis,
    guarded,
    CATALOG,
    SEGMENTS,
    WEIGHTS,
    KNOWLEDGE,
    ollama_config,
    ollama_ready,
)
from .semantic import configured as semantic_configured, index_ready
from .crm import (
    CRMStore,
    CRMCreate,
    CRMInput,
    CRMEvent,
    HoldReview,
    SERVICES,
    guide as crm_guide,
    link as crm_link,
)
from .sales_chat import ChatInput, chat as sales_chat, input_safe
from .contact_policy import classify_contact
from .discovery import DiscoveryInput, DiscoveryStore, analyze as analyze_discovery
from .adaptive import AdaptiveInput, execute as execute_adaptive, corpus_status
from .governance import operating_mode, approved_ids, inventory, eligible
from . import specialists, rag_client
from .branding.knowledge import KNOWLEDGE as BRAND_KNOWLEDGE
from .conversation import (
    ConversationStore,
    ExportInput as ConversationExport,
    ImportInput as ConversationImport,
    AdviceInput as ConversationAdvice,
    OpenInput as ConversationOpen,
    DeleteInput as ConversationDelete,
)
from .branding import BrandStore, BrandInput, EvidenceInput, AuditInput, ApprovalInput, RUBRIC
from .sdr import SDRProfile, SDRPlanInput, SDROpenInput, imported_profile, draft_plan, prepare_link

DB = Database()
WORKSPACE = contextvars.ContextVar("workspace", default="local")


def configured_tokens():
    raw = os.getenv("NORIA_WORKSPACE_TOKENS_JSON", "")
    if not raw:
        return {}
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or any(
            not isinstance(k, str) or not isinstance(v, str) or not k or len(v) < 16
            for k, v in data.items()
        )
        or len(set(data.values())) != len(data)
    ):
        raise RuntimeError("Invalid workspace tokens; use unique tokens of at least 16 chars.")
    return data


@asynccontextmanager
async def lifespan(app):
    tokens = configured_tokens()
    if rag_client.configured():
        _, rag_token, _ = rag_client.settings()
        if rag_token in {*tokens.values(), os.getenv("NORIA_API_TOKEN", "")}:
            raise RuntimeError("Token RAG deve ser distinto dos tokens de acesso ao CRM.")

    if os.getenv("NORIA_PUBLIC", "") == "1":
        if not DB.url:
            raise RuntimeError("PostgreSQL obrigatório no modo produção.")
        if not tokens and len(os.getenv("NORIA_API_TOKEN", "")) < 32:
            raise RuntimeError("Token de pelo menos 32 caracteres obrigatório.")
        if any(len(t) < 32 for t in tokens.values()):
            raise RuntimeError("Tokens de produção exigem 32 caracteres.")
    DB.init()
    yield


app = FastAPI(
    title="NÓRIA Intelligence",
    version="0.11.0",
    lifespan=lifespan,
    docs_url=None if os.getenv("NORIA_PUBLIC") == "1" else "/docs",
    redoc_url=None if os.getenv("NORIA_PUBLIC") == "1" else "/redoc",
    openapi_url=None if os.getenv("NORIA_PUBLIC") == "1" else "/openapi.json",
)


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError):
    if "/conversation/" in request.url.path:
        # Pydantic's default detail can echo imported chat content/base64 on invalid requests.
        return JSONResponse(
            {
                "detail": "Dados da conversa inválidos. Confira arquivo, participantes e confirmação."
            },
            status_code=422,
        )
    return await request_validation_exception_handler(request, exc)


class BodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in (
            "POST",
            "PUT",
            "PATCH",
        ):
            return await self.app(scope, receive, send)
        limit = MAX_UPLOAD * 2
        try:
            size = int(dict(scope.get("headers", [])).get(b"content-length", b"0"))
        except ValueError:
            size = -1
        if size < 0 or size > limit:
            return await JSONResponse(
                {"detail": "Tamanho inválido ou acima do limite"}, status_code=413
            )(scope, receive, send)
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            body.extend(event.get("body", b""))
            if len(body) > limit:
                return await JSONResponse({"detail": "Payload acima do limite"}, status_code=413)(
                    scope, receive, send
                )
            if not event.get("more_body", False):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


app.add_middleware(BodyLimitMiddleware)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path not in ("/docs", "/redoc"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
    response.headers["Cache-Control"] = (
        "no-store" if request.url.path.startswith("/api") else "no-cache"
    )
    return response


def cors_origins():
    origins = [o.strip() for o in os.getenv("NORIA_CORS_ORIGINS", "").split(",") if o.strip()]
    for origin in origins:
        p = urlparse(origin)
        if (
            "*" in origin
            or p.scheme not in ("https", "http")
            or not p.hostname
            or p.username
            or p.password
            or p.path
            or p.query
            or p.fragment
            or (p.scheme == "http" and p.hostname not in ("localhost", "127.0.0.1", "::1"))
        ):
            raise RuntimeError("CORS exige origens exatas HTTPS (HTTP somente loopback).")
        try:
            _ = p.port
        except ValueError:
            raise RuntimeError("Porta CORS inválida.") from None
    return origins


if cors_origins():
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )


RATE_LOCK = threading.Lock()
RATE = {}


async def auth(request: Request, authorization: str | None = Header(default=None)):
    token = os.getenv("NORIA_API_TOKEN", "")
    tokens = configured_tokens()
    owner = "local"
    if tokens:
        owner = next(
            (
                k
                for k, v in tokens.items()
                if secrets.compare_digest(authorization or "", f"Bearer {v}")
            ),
            None,
        )
        if not owner:
            raise HTTPException(401, "Token de acesso exigido.")
    elif token and not secrets.compare_digest(authorization or "", f"Bearer {token}"):
        raise HTTPException(401, "Token de acesso exigido.")
    if os.getenv("NORIA_PUBLIC", "") == "1":
        minute = int(time.monotonic() // 60)
        with RATE_LOCK:
            for key in list(RATE):
                if key[1] != minute:
                    del RATE[key]
            key = (owner, minute)
            RATE[key] = RATE.get(key, 0) + 1
            if RATE[key] > int(os.getenv("NORIA_RATE_LIMIT", "120")):
                raise HTTPException(429, "Limite de consultas atingido.")
    if operating_mode() == "pilot":
        path = request.url.path
        collection = "branding" if "/audits" in path else "sales"
        if path.endswith("/knowledge") and request.query_params.get("collection") in (
            "sales",
            "branding",
            "specialists",
        ):
            collection = request.query_params["collection"]
        gated = path.endswith(
            ("/diagnose", "/guide", "/sdr/plan", "/assistant/chat", "/knowledge")
        ) or (request.method == "POST" and "/audits" in path)
        if gated and set(inventory(collection)["card_ids"]) != approved_ids(collection):
            raise HTTPException(503, "Corpus aguarda revisão e aprovação de versão.")
    handle = WORKSPACE.set(owner)
    try:
        yield owner
    finally:
        WORKSPACE.reset(handle)


def ds(did):
    d = DB.dataset(did, WORKSPACE.get())
    if not d:
        raise HTTPException(404, "Base não encontrada.")
    return d


def rec(did, rid):
    ds(did)
    r = DB.record(did, rid)
    if not r:
        raise HTTPException(404, "Registro não encontrado na base.")
    return r


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": app.version,
        "branding_semantic_configured": semantic_configured() and index_ready("branding"),
        "llm_configured": bool(ollama_config()),
        "web_configured": os.getenv("NORIA_WEB_ENABLED", "0") == "1"
        and bool(os.getenv("BRAVE_SEARCH_API_KEY")),
        "database": "postgresql" if DB.url else "sqlite",
        "workspace_mode": "token_isolated" if configured_tokens() else "single_operator",
        "semantic_configured": semantic_configured() and index_ready(),
        "knowledge_mode": operating_mode(),
        "rag": "remote" if rag_client.configured() else "embedded",
    }


@app.get("/api/readiness", dependencies=[Depends(auth)])
def readiness():
    with DB.connect() as conn:
        DB.sql(conn, "SELECT 1")
    embeddings_available = semantic_configured() and index_ready()
    remote = rag_client.status() if rag_client.configured() else None
    llm_enabled = os.getenv("NORIA_LLM_ENABLED", "0") == "1"
    model_available = ollama_ready() if llm_enabled else False
    # Lexical retrieval and controlled drafting are supported without optional models.
    knowledge_ready = operating_mode() == "lab" or all(
        set(inventory(c)["card_ids"]) == approved_ids(c)
        for c in ("sales", "branding", "specialists")
    )
    ready = (not llm_enabled or model_available) and knowledge_ready
    return JSONResponse(
        {
            "status": "ready" if ready else "degraded",
            "database": True,
            "local_embeddings": embeddings_available,
            "retrieval_mode": (
                "remote_hybrid"
                if remote["semantic"]
                else "remote_lexical"
                if remote["connected"]
                else "lexical_rag_unavailable"
            )
            if remote is not None
            else ("hybrid" if embeddings_available else "lexical"),
            "rag": remote,
            "llm_enabled": llm_enabled,
            "knowledge_mode": operating_mode(),
            "knowledge_ready": knowledge_ready,
            "ollama_model": model_available,
        },
        status_code=200 if ready else 503,
    )


@app.get("/api/datasets", dependencies=[Depends(auth)])
def datasets():
    return DB.datasets(WORKSPACE.get())


@app.post("/api/datasets/preview", dependencies=[Depends(auth)])
def preview(data: CSVInput):
    try:
        h, r, skipped = parse_csv(data.content)
    except (ValueError, csv.Error) as e:
        raise HTTPException(422, str(e))
    return {
        "headers": h,
        "rows_count": len(r),
        "blank_rows_skipped": skipped,
        "mapping": mapping_suggestions(h),
        "preview": r[:5],
        "profile": profile(h, r),
    }


@app.post("/api/datasets", status_code=201, dependencies=[Depends(auth)])
def upload(data: ImportInput):
    try:
        h, r, _ = parse_csv(data.content)
    except (ValueError, csv.Error) as e:
        raise HTTPException(422, str(e))
    mapping = {k: v for k, v in data.mapping.items() if v is not None}
    if set(mapping) - set(ALIASES) or any(v not in h for v in mapping.values()):
        raise HTTPException(422, "Mapeamento inválido.")
    return DB.ingest(
        data.name.strip(),
        h,
        r,
        mapping,
        data.source.strip() or "CSV fornecido pelo operador",
        owner_id=WORKSPACE.get(),
    )


@app.get("/api/datasets/{did}/stats", dependencies=[Depends(auth)])
def stats(did: str):
    ds(did)
    return DB.stats(did)


@app.get("/api/datasets/{did}/records", dependencies=[Depends(auth)])
def records(
    did: str,
    q: str = Query("", max_length=200),
    segment: str = Query("", max_length=200),
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
):
    ds(did)
    return DB.list_rows(did, q, segment, offset, limit)


@app.get("/api/datasets/{did}/records/{rid}", dependencies=[Depends(auth)])
def get_record(did: str, rid: str):
    return rec(did, rid)


@app.get("/api/datasets/{did}/records/{rid}/history", dependencies=[Depends(auth)])
def history(did: str, rid: str):
    rec(did, rid)
    return DB.history(did, rid)


@app.post("/api/datasets/{did}/records/{rid}/lead", dependencies=[Depends(auth)])
def lead(did: str, rid: str, payload: LeadInput):
    rec(did, rid)
    if not payload.note.strip():
        raise HTTPException(422, "Descreva o evento real.")
    try:
        return DB.update_lead(did, rid, payload.stage, payload.note.strip())
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/datasets/{did}/records/{rid}/diagnose", dependencies=[Depends(auth)])
def diagnose(did: str, rid: str, payload: DiagnoseInput):
    r = rec(did, rid)
    if set(payload.observations) - set(WEIGHTS):
        raise HTTPException(422, "Dimensão de score inválida.")
    obs = {k: v.model_dump() for k, v in payload.observations.items()}
    for v in obs.values():
        if v["rating"] is not None and not v["evidence"].strip():
            raise HTTPException(422, "Cada avaliação exige evidência declarada.")
    if CRMStore(DB).source_blocked(WORKSPACE.get(), did, rid):
        r = {**r, "stage": "nao_contatar"}
    result = run_diagnosis(r, payload.question, obs, payload.llm_consent)
    if result["status"] != "blocked":
        DB.save_analysis(did, rid, result)
    return result


def sdr_profile_for(did, rid, record):
    saved = DB.sdr_profile(did, rid)
    return saved if saved is not None else imported_profile(record, ds(did)["mapping"])


@app.get("/api/datasets/{did}/records/{rid}/sdr", dependencies=[Depends(auth)])
def get_sdr(did: str, rid: str):
    record = rec(did, rid)
    return sdr_profile_for(did, rid, record)


@app.post("/api/datasets/{did}/records/{rid}/sdr", dependencies=[Depends(auth)])
def save_sdr(did: str, rid: str, payload: SDRProfile):
    rec(did, rid)
    return DB.save_sdr_profile(did, rid, payload.model_dump())


@app.post("/api/datasets/{did}/records/{rid}/sdr/plan", dependencies=[Depends(auth)])
def plan_sdr(did: str, rid: str, payload: SDRPlanInput):
    record = rec(did, rid)
    if CRMStore(DB).source_blocked(WORKSPACE.get(), did, rid):
        return {"status": "blocked", "reason": "Há bloqueio de contato no CRM vinculado."}
    result = draft_plan(record, sdr_profile_for(did, rid, record), payload)
    if result["status"] != "blocked":
        DB.save_analysis(did, rid, result)
    return result


@app.post("/api/datasets/{did}/records/{rid}/sdr/open", dependencies=[Depends(auth)])
def open_sdr(did: str, rid: str, payload: SDROpenInput):
    record = rec(did, rid)
    if CRMStore(DB).source_blocked(WORKSPACE.get(), did, rid):
        raise HTTPException(422, "Há bloqueio de contato no CRM vinculado.")
    try:
        link = prepare_link(record, sdr_profile_for(did, rid, record), payload)
    except ValueError as e:
        raise HTTPException(
            422, "Canal não autorizado, registro bloqueado ou mensagem ainda não revisada."
        ) from e
    return {"url": link, "sent": False}


# CRM is workspace-scoped, independent of prospecting dataset selection.
def crm_contact(cid):
    store = CRMStore(DB)
    contact = store.get(WORKSPACE.get(), cid)
    if contact is None:
        raise HTTPException(404, "Contato não encontrado.")
    return store, contact


def crm_write(fn, *args):
    try:
        return fn(*args)
    except LookupError as exc:
        raise HTTPException(404, "Contato ou origem não encontrado.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/crm/contacts", dependencies=[Depends(auth)])
def crm_contacts():
    return CRMStore(DB).list(WORKSPACE.get())


@app.get("/api/crm/candidates", dependencies=[Depends(auth)])
def crm_candidates():
    return CRMStore(DB).candidates(WORKSPACE.get())


@app.get("/api/crm/services", dependencies=[Depends(auth)])
def crm_services():
    return list(SERVICES.values())


@app.get("/api/crm/reminders", dependencies=[Depends(auth)])
def crm_reminders():
    return CRMStore(DB).reminders(WORKSPACE.get())


@app.post("/api/crm/contacts", dependencies=[Depends(auth)])
def crm_create(payload: CRMCreate):
    return crm_write(CRMStore(DB).create, WORKSPACE.get(), payload)


@app.get("/api/crm/contacts/{cid}", dependencies=[Depends(auth)])
def crm_get(cid: str):
    _, contact = crm_contact(cid)
    return contact


@app.post("/api/crm/contacts/{cid}", dependencies=[Depends(auth)])
def crm_edit(cid: str, payload: CRMInput):
    return crm_write(CRMStore(DB).update, WORKSPACE.get(), cid, payload)


@app.get("/api/crm/contacts/{cid}/history", dependencies=[Depends(auth)])
def crm_history(cid: str):
    store, _ = crm_contact(cid)
    return store.history(WORKSPACE.get(), cid)


@app.post("/api/crm/contacts/{cid}/events", dependencies=[Depends(auth)])
def crm_event(cid: str, payload: CRMEvent):
    return crm_write(CRMStore(DB).event, WORKSPACE.get(), cid, payload)


@app.get("/api/crm/contacts/{cid}/state", dependencies=[Depends(auth)])
def crm_state(cid: str):
    store, contact = crm_contact(cid)
    return store.state(WORKSPACE.get(), contact)


@app.post("/api/crm/contacts/{cid}/hold/review", dependencies=[Depends(auth)])
def crm_hold_review(cid: str, payload: HoldReview):
    store, _ = crm_contact(cid)
    return crm_write(store.resolve_review, WORKSPACE.get(), cid)


@app.post("/api/crm/contacts/{cid}/guide", dependencies=[Depends(auth)])
def crm_prepare_guide(cid: str):
    store, contact = crm_contact(cid)
    return crm_guide(contact, store.blocked(WORKSPACE.get(), contact))


@app.post("/api/crm/contacts/{cid}/open", dependencies=[Depends(auth)])
def crm_open(cid: str, payload: SDROpenInput):
    store, contact = crm_contact(cid)
    url = crm_write(crm_link, contact, store.blocked(WORKSPACE.get(), contact), payload)
    return {"url": url, "sent": False}


# Private conversation exports; authenticated workspace/contact scope, never external model.
@app.get("/api/crm/contacts/{cid}/conversation", dependencies=[Depends(auth)])
def conversation_status(cid: str):
    crm_contact(cid)
    return crm_write(ConversationStore(DB).status, WORKSPACE.get(), cid)


@app.post("/api/crm/contacts/{cid}/conversation/preview", dependencies=[Depends(auth)])
def conversation_preview(cid: str, payload: ConversationExport):
    crm_contact(cid)
    return crm_write(ConversationStore(DB).preview, WORKSPACE.get(), cid, payload)


@app.post("/api/crm/contacts/{cid}/conversation/import", dependencies=[Depends(auth)])
def conversation_import(cid: str, payload: ConversationImport):
    crm_contact(cid)
    return crm_write(ConversationStore(DB).ingest, WORKSPACE.get(), cid, payload)


@app.get("/api/crm/contacts/{cid}/conversation/messages", dependencies=[Depends(auth)])
def conversation_messages(
    cid: str, limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0, le=100000)
):
    crm_contact(cid)
    return crm_write(ConversationStore(DB).timeline, WORKSPACE.get(), cid, limit, offset)


@app.post("/api/crm/contacts/{cid}/conversation/advice", dependencies=[Depends(auth)])
def conversation_advice(cid: str, payload: ConversationAdvice):
    crm_contact(cid)
    return crm_write(ConversationStore(DB).advice, WORKSPACE.get(), cid, payload)


@app.post("/api/crm/contacts/{cid}/conversation/open", dependencies=[Depends(auth)])
def conversation_open(cid: str, payload: ConversationOpen):
    crm_contact(cid)
    return crm_write(ConversationStore(DB).prepare, WORKSPACE.get(), cid, payload)


@app.post("/api/crm/contacts/{cid}/conversation/delete", dependencies=[Depends(auth)])
def conversation_delete(cid: str, payload: ConversationDelete):
    crm_contact(cid)
    return crm_write(ConversationStore(DB).delete, WORKSPACE.get(), cid)


# Discovery snapshots are explicitly saved by the operator; never change CRM stage.
@app.get("/api/crm/contacts/{cid}/discovery", dependencies=[Depends(auth)])
def get_crm_discovery(cid: str):
    store, contact = crm_contact(cid)
    snapshot, stamp = DiscoveryStore(DB).get(WORKSPACE.get(), "crm", cid, cid)
    return analyze_discovery(snapshot, store.blocked(WORKSPACE.get(), contact), stamp)


@app.post("/api/crm/contacts/{cid}/discovery", dependencies=[Depends(auth)])
def save_crm_discovery(cid: str, payload: DiscoveryInput):
    store, contact = crm_contact(cid)
    signal = payload.contact_signal()
    if signal != "none":
        store.place_hold(WORKSPACE.get(), cid, signal)
    snapshot, stamp = crm_write(DiscoveryStore(DB).save, WORKSPACE.get(), "crm", cid, cid, payload)
    return analyze_discovery(snapshot, store.blocked(WORKSPACE.get(), contact), stamp)


@app.get("/api/datasets/{did}/records/{rid}/discovery", dependencies=[Depends(auth)])
def get_record_discovery(did: str, rid: str):
    record = rec(did, rid)
    snapshot, stamp = DiscoveryStore(DB).get(WORKSPACE.get(), "record", did, rid)
    return analyze_discovery(
        snapshot,
        record["stage"] == "nao_contatar" or CRMStore(DB).source_blocked(WORKSPACE.get(), did, rid),
        stamp,
    )


@app.post("/api/datasets/{did}/records/{rid}/discovery", dependencies=[Depends(auth)])
def save_record_discovery(did: str, rid: str, payload: DiscoveryInput):
    record = rec(did, rid)
    if payload.contact_signal() != "none":
        CRMStore(DB).place_record_hold(WORKSPACE.get(), did, rid)
    snapshot, stamp = crm_write(
        DiscoveryStore(DB).save, WORKSPACE.get(), "record", did, rid, payload
    )
    return analyze_discovery(
        snapshot,
        record["stage"] == "nao_contatar" or CRMStore(DB).source_blocked(WORKSPACE.get(), did, rid),
        stamp,
    )


# Brand intelligence: explicit workspace/project scope, no external search.
def brand_write(fn, *args):
    try:
        return fn(*args)
    except LookupError as exc:
        raise HTTPException(404, "Marca, evidência ou análise não encontrada.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def brand_contact_check(payload):
    if payload.crm_contact_id:
        crm_contact(payload.crm_contact_id)


@app.get("/api/brands", dependencies=[Depends(auth)])
def brands_list():
    return BrandStore(DB).list(WORKSPACE.get())


@app.get("/api/branding/rubric", dependencies=[Depends(auth)])
def branding_rubric():
    return RUBRIC


@app.post("/api/brands", dependencies=[Depends(auth)])
def brand_create(payload: BrandInput):
    brand_contact_check(payload)
    return brand_write(BrandStore(DB).create, WORKSPACE.get(), payload)


@app.get("/api/brands/{bid}", dependencies=[Depends(auth)])
def brand_detail(bid: str):
    return brand_write(BrandStore(DB).detail, WORKSPACE.get(), bid)


@app.put("/api/brands/{bid}", dependencies=[Depends(auth)])
def brand_update(bid: str, payload: BrandInput):
    brand_contact_check(payload)
    return brand_write(BrandStore(DB).update, WORKSPACE.get(), bid, payload)


@app.delete("/api/brands/{bid}", dependencies=[Depends(auth)])
def brand_delete(bid: str):
    return brand_write(BrandStore(DB).delete, WORKSPACE.get(), bid)


@app.post("/api/brands/{bid}/evidence", dependencies=[Depends(auth)])
def brand_evidence_create(bid: str, payload: EvidenceInput):
    return brand_write(BrandStore(DB).add_evidence, WORKSPACE.get(), bid, payload)


@app.delete("/api/brands/{bid}/evidence/{eid}", dependencies=[Depends(auth)])
def brand_evidence_delete(bid: str, eid: str):
    return brand_write(BrandStore(DB).delete_evidence, WORKSPACE.get(), bid, eid)


@app.post("/api/brands/{bid}/audits", dependencies=[Depends(auth)])
def brand_audit(bid: str, payload: AuditInput):
    return brand_write(BrandStore(DB).run, WORKSPACE.get(), bid, payload)


@app.delete("/api/brands/{bid}/audits/{aid}", dependencies=[Depends(auth)])
def brand_audit_delete(bid: str, aid: str):
    return brand_write(BrandStore(DB).delete_audit, WORKSPACE.get(), bid, aid)


@app.post("/api/brands/{bid}/audits/{aid}/approve", dependencies=[Depends(auth)])
def brand_approve(bid: str, aid: str, payload: ApprovalInput):
    return brand_write(BrandStore(DB).approve, WORKSPACE.get(), bid, aid)


@app.post("/api/brands/{bid}/audits/{aid}/handoff", dependencies=[Depends(auth)])
def brand_handoff(bid: str, aid: str, payload: ApprovalInput):
    context = brand_write(BrandStore(DB).handoff, WORKSPACE.get(), bid, aid)
    if context["crm_contact_id"]:
        store, contact = crm_contact(context["crm_contact_id"])
        if store.blocked(WORKSPACE.get(), contact):
            raise HTTPException(422, "Contato bloqueado; não preparar abordagem comercial.")
    return context


@app.get("/api/knowledge/status", dependencies=[Depends(auth)])
def knowledge_status():
    return corpus_status()


@app.get("/api/datasets/{did}/manifest", dependencies=[Depends(auth)])
def dataset_manifest(did: str):
    ds(did)
    with DB.connect() as conn:
        row = DB.sql(
            conn, "SELECT payload FROM dataset_manifests WHERE dataset_id=?", (did,)
        ).fetchone()
    return json.loads(row["payload"]) if row else {"status": "legacy_no_manifest"}


@app.post("/api/assistant/adaptive", dependencies=[Depends(auth)])
def adaptive_assistant(payload: AdaptiveInput):
    return crm_write(execute_adaptive, DB, WORKSPACE.get(), payload)


@app.post("/api/assistant/chat", dependencies=[Depends(auth)])
def assistant_chat(payload: ChatInput):
    contact = None
    blocked = False
    state = None
    try:
        if not input_safe(payload):
            raise ValueError("Entrada bloqueada ou histórico inválido.")
        if payload.crm_contact_id:
            store, contact = crm_contact(payload.crm_contact_id)
            # A contact-linked operator report triggers a safety hold, not an autonomous
            # stage transition. Only a separate reviewed event confirms the CRM status.
            signal = classify_contact(" ".join([*payload.history, payload.question])).signal
            if signal != "none":
                store.place_hold(WORKSPACE.get(), contact["id"], signal)
            state = store.state(WORKSPACE.get(), contact)
            blocked = state["blocked"]
            if payload.channel == "whatsapp" and payload.use_conversation:
                memory = ConversationStore(DB)
                if memory.status(WORKSPACE.get(), contact["id"])["total"]:
                    goal = (
                        "followup"
                        if any(
                            t in norm(payload.question)
                            for t in ("follow-up", "follow up", "retomar", "retorno")
                        )
                        else "reply"
                    )
                    return memory.advice(
                        WORKSPACE.get(),
                        contact["id"],
                        ConversationAdvice(goal=goal, question=payload.question[:600]),
                    )
        result = sales_chat(payload, contact, blocked, state)
        if contact and result.get("intent") == "discovery":
            snapshot, stamp = DiscoveryStore(DB).get(
                WORKSPACE.get(), "crm", contact["id"], contact["id"]
            )
            if stamp:
                discovery = analyze_discovery(snapshot, blocked, stamp)
                result["discovery"] = discovery
                result["draft"] = discovery["draft"]
                result["next_question"] = discovery["next_question"]
                result["answer"] = (
                    "Diagnóstico consultivo: "
                    + discovery["stage"]
                    + ". Confira o inventário e as evidências registradas."
                )
                result["sources"] = discovery["sources"]
                result["draft_card_ids"] = (
                    [s["id"] for s in discovery["sources"]] if discovery["draft"] else []
                )
                result["recommendations"] = []
                result["status"] = discovery["status"]
        return result
    except ValueError as exc:
        raise HTTPException(422, "Entrada bloqueada ou inválida. Revise a solicitação.") from exc


@app.post("/api/datasets/{did}/ask", dependencies=[Depends(auth)])
def ask(did: str, payload: AskInput):
    dataset = ds(did)
    q = payload.query.strip()
    if guarded(q):
        raise HTTPException(422, "Entrada rejeitada pelo guardrail.")
    normalized = norm(q)
    mode = payload.mode
    if mode == "auto":
        mode = (
            "summary"
            if re.fullmatch(
                r"(?:qual e o )?(?:quantos registros|quantas empresas|resumo(?: da base)?|total da base|distribuicao por segmento|estatisticas|quantidade de registros)(?: (?:ha|existem|temos|na base|nesta base))*[? .]*",
                normalized,
            )
            else "search"
        )
    if mode == "summary":
        s = DB.stats(did)
        return {
            "mode": "summary",
            "answer": f"A base selecionada contém {s['total']} registros. Os totais são calculados somente neste arquivo, não representam o mercado completo.",
            "stats": s,
            "source": dataset["source"],
            "trace": ["dataset_summary"],
        }
    if mode == "profile":
        if not payload.column or payload.column not in dataset["headers"]:
            raise HTTPException(422, "Selecione uma coluna da base.")
        with DB.connect() as c:
            rs = DB.sql(c, "SELECT raw FROM records WHERE dataset_id=?", (did,)).fetchall()
        vals = [json.loads(r["raw"]).get(payload.column, "") for r in rs]
        c = collections.Counter(v for v in vals if v)
        return {
            "mode": "profile",
            "answer": f"{payload.column}: {sum(c.values())} registros preenchidos, {len(c)} valores distintos.",
            "values": [{"name": v, "count": n} for v, n in c.most_common(20)],
            "source": dataset["source"],
            "trace": ["column_profile"],
        }
    # Search is deliberately literal lexical retrieval, not free-form SQL.
    clean = re.sub(
        r"^(buscar|busque|procure|listar|liste|encontre|quantas empresas|quantos registros)\s+((por|empresas|registros|com|de|da|do|em)\s+)*",
        "",
        q,
        flags=re.I,
    ).strip(" ?")
    if not clean:
        raise HTTPException(422, "Informe o termo de busca.")
    result = DB.list_rows(did, clean, "", 0, 25)
    return {
        "mode": "search",
        "answer": f"{result['total']} registros correspondem aos termos “{clean}” na base selecionada. A busca é textual, não uma classificação automática.",
        "items": result["items"],
        "total": result["total"],
        "source": dataset["source"],
        "trace": ["search_selected_dataset"],
    }


@app.get("/api/catalog", dependencies=[Depends(auth)])
def catalog():
    return list(SERVICES.values())


@app.get("/api/segments", dependencies=[Depends(auth)])
def segments():
    return SEGMENTS


@app.get("/api/knowledge", dependencies=[Depends(auth)])
def knowledge(
    q: str = Query("qualificação prospecção", min_length=1, max_length=200),
    strategy: Literal["baseline", "decomposed"] = "baseline",
    collection: Literal["sales", "branding", "specialists"] = "sales",
):
    if guarded(q):
        raise HTTPException(422, "Entrada bloqueada.")
    return [
        {
            "chunk_id": c["chunk_id"],
            "title": c["title"],
            "principle": c["principle"],
            "reference_ids": c["reference_ids"],
            "retrieval_mode": c["retrieval_mode"],
        }
        for c in {
            "sales": KNOWLEDGE,
            "branding": BRAND_KNOWLEDGE,
            "specialists": specialists.KNOWLEDGE,
        }[collection].search(
            q, 8, strategy=strategy, semantic=collection != "specialists" or rag_client.configured()
        )
        if eligible(collection, c["chunk_id"])
    ]


@app.post("/api/web/search", dependencies=[Depends(auth)])
def external_search(payload: WebInput):
    if not payload.consent:
        raise HTTPException(400, "Confirme o envio desta consulta ao provedor externo.")
    if guarded(payload.query):
        raise HTTPException(422, "Entrada bloqueada.")
    # Explicit operator query only: do not transmit any raw dataset rows or hidden fields.
    if os.getenv("NORIA_WEB_ENABLED", "0") != "1":
        raise HTTPException(503, "Busca externa desativada. Utilize a base local.")
    key = os.getenv("BRAVE_SEARCH_API_KEY")
    if not key:
        raise HTTPException(
            503,
            "Busca externa ainda não configurada. A consulta local continua disponível.",
        )
    try:
        r = httpx.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={
                "q": payload.query,
                "count": 5,
                "country": "BR",
                "search_lang": "pt",
            },
            headers={"X-Subscription-Token": key, "Accept": "application/json"},
            timeout=15,
        )
        r.raise_for_status()
        out = []
        for x in r.json().get("web", {}).get("results", [])[:5]:
            u = x.get("url", "")
            if urlparse(u).scheme in ("http", "https") and urlparse(u).netloc:
                out.append(
                    {
                        "title": str(x.get("title", ""))[:200],
                        "url": u,
                        "description": str(x.get("description", ""))[:450],
                        "status": "candidate_not_verified",
                    }
                )
        return {
            "items": out,
            "provider": "Brave Search",
            "notice": "Resultados candidatos; confirme identidade e vínculo antes de incorporar à base.",
        }
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Busca externa indisponível; tente novamente.")


dist = ROOT / "frontend" / "dist"
if dist.exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(dist / "index.html")
else:

    @app.get("/", include_in_schema=False)
    def index():
        return {"message": "Compile o frontend: cd frontend && npm ci && npm run build"}
