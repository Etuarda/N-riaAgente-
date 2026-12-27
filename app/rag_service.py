"""Standalone RAG: authorial corpus only, no API/CRM imports or free-text HTTP input."""

from contextlib import asynccontextmanager
import logging
import os
import secrets
from threading import BoundedSemaphore

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .collections import COLLECTIONS
from .governance import approved_ids
from .rag_contract import (
    PROTOCOL,
    RankedItem,
    SearchRequest,
    SearchResponse,
    fingerprint,
    fingerprints,
    fully_approved,
)
from .retrieval import Knowledge
from .semantic import build_pg_index, configured, embed, index_ready

LOG = logging.getLogger("uvicorn.error")
KNOWLEDGE = {c: Knowledge(c) for c in COLLECTIONS}
INDEX_STATUS = {c: {"semantic": False, "pgvector": False} for c in COLLECTIONS}
SLOT = BoundedSemaphore(2)


@asynccontextmanager
async def lifespan(_app):
    if len(os.getenv("NORIA_RAG_TOKEN", "")) < 32 or os.getenv("NORIA_RAG_URL"):
        raise RuntimeError("RAG independente exige token forte e não pode apontar para outro RAG.")
    if os.getenv("NORIA_SEMANTIC_REQUIRED", "0") == "1" and not configured():
        raise RuntimeError("Modelo E5 obrigatório nesta imagem.")
    if configured():
        try:
            embed(["aquecimento"])
        except Exception:
            LOG.warning("E5 warm-up failed; lexical fallback")
        else:
            for collection in COLLECTIONS:
                ready = index_ready(collection)
                INDEX_STATUS[collection] = {"semantic": ready, "pgvector": False}
                if ready and os.getenv("DATABASE_URL"):
                    try:
                        count, _ = build_pg_index(collection=collection)
                        INDEX_STATUS[collection]["pgvector"] = count == len(
                            KNOWLEDGE[collection].cards
                        )
                    except Exception as exc:
                        LOG.warning("PG vector initialization failed (%s)", type(exc).__name__)
    if os.getenv("NORIA_SEMANTIC_REQUIRED", "0") == "1" and not all(
        v["semantic"] for v in INDEX_STATUS.values()
    ):
        raise RuntimeError("Indices E5 incompletos.")
    yield


app = FastAPI(title="NÓRIA RAG", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            body.extend(event.get("body", b""))
            if len(body) > 4096:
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


app.add_middleware(BodyLimit)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, _exc: RequestValidationError):
    return JSONResponse({"detail": "Contrato RAG inválido."}, status_code=422)


def auth(authorization: str | None = Header(default=None)):
    token = os.getenv("NORIA_RAG_TOKEN", "")
    if len(token) < 32 or not secrets.compare_digest(
        (authorization or "").encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(401, "Token de serviço obrigatório.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready", dependencies=[Depends(auth)])
def ready():
    approved = all(fully_approved(c) for c in COLLECTIONS)
    return JSONResponse(
        {"fingerprints": fingerprints(), "collections": INDEX_STATUS},
        status_code=200 if approved else 503,
    )


@app.post("/search", dependencies=[Depends(auth)], response_model=SearchResponse)
def search(payload: SearchRequest):
    collection = payload.collection
    if not fully_approved(collection):
        raise HTTPException(503, "Corpus aguarda aprovação.")
    if not SLOT.acquire(blocking=False):
        raise HTTPException(429, "Capacidade de consulta atingida.")
    try:
        # This process cannot invoke a remote RAG client; only predetermined topics become text.
        cards = KNOWLEDGE[collection].search(
            payload.query(),
            k=payload.k,
            strategy=payload.strategy,
            semantic=INDEX_STATUS[collection]["semantic"],
        )
        approved = approved_ids(collection)
        cards = [c for c in cards if c["chunk_id"] in approved]
        mode = cards[0]["retrieval_mode"] if cards else "no_hits"
        return SearchResponse(
            protocol=PROTOCOL,
            collection=collection,
            fingerprint=fingerprint(collection),
            mode=mode,
            items=[RankedItem(chunk_id=c["chunk_id"], rank=i) for i, c in enumerate(cards, 1)],
        )
    finally:
        SLOT.release()
