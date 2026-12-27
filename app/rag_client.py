"""Fail-closed client for public-topic ranking (no private text is transmitted)."""

import os
from threading import Lock
from time import monotonic
from urllib.parse import urlparse

import httpx

from .collections import COLLECTIONS
from .rag_contract import SearchRequest, SearchResponse, fingerprint, fingerprints, fully_approved

_lock = Lock()
_retry_at = 0.0
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "rag"}


def configured():
    return bool(os.getenv("NORIA_RAG_URL", "").strip())


def settings():
    url = os.getenv("NORIA_RAG_URL", "").strip().rstrip("/")
    if "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    if (
        not parsed.hostname
        or not (
            parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTS)
        )
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError(
            "NORIA_RAG_URL exige HTTPS (HTTP apenas loopback/Compose rag), sem caminho."
        )
    try:
        _ = parsed.port
        timeout = float(os.getenv("NORIA_RAG_TIMEOUT", "5"))
    except ValueError:
        raise RuntimeError("Configuração de RAG inválida.") from None
    token = os.getenv("NORIA_RAG_TOKEN", "")
    if len(token) < 32 or not 0.2 <= timeout <= 10:
        raise RuntimeError("RAG exige token >=32 caracteres e timeout entre 0,2 e 10 s.")
    return url, token, timeout


def pause(seconds=15):
    global _retry_at
    with _lock:
        _retry_at = monotonic() + seconds if seconds else 0


def cooling():
    with _lock:
        return monotonic() < _retry_at


def search(request: SearchRequest, valid_ids: set[str]):
    """Return validated ranks only; a stale, unavailable or malformed reply is not evidence."""
    if cooling() or not fully_approved(request.collection):
        return None
    url, token, timeout = settings()
    try:
        with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False) as client:
            r = client.post(
                url + "/search",
                headers={"Authorization": "Bearer " + token},
                json=request.model_dump(),
            )
            r.raise_for_status()
            if len(r.content) > 16384:
                raise ValueError("Response too large")
            data = SearchResponse.model_validate_json(r.content)
        ids = [i.chunk_id for i in data.items]
        if (
            data.collection != request.collection
            or data.fingerprint != fingerprint(request.collection)
            or len(ids) > request.k
            or len(set(ids)) != len(ids)
            or not set(ids) <= valid_ids
            or [i.rank for i in data.items] != list(range(1, len(ids) + 1))
        ):
            raise ValueError("Invalid or stale remote ranks")
    except (httpx.HTTPError, ValueError, TypeError):
        pause()
        return None
    pause(0)
    return data


def status():
    """Authenticated, version-matched readiness. No input or contact data in this request."""
    unavailable = {"connected": False, "semantic": False, "collections": {}}
    if not configured() or cooling():
        return unavailable
    url, token, timeout = settings()
    try:
        with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False) as client:
            r = client.get(url + "/ready", headers={"Authorization": "Bearer " + token})
            r.raise_for_status()
            if len(r.content) > 16384:
                return unavailable
            data = r.json()
        if data["fingerprints"] != fingerprints():
            return unavailable
        cols = data["collections"]
        if set(cols) != set(COLLECTIONS) or not all(
            isinstance(v, dict)
            and type(v.get("semantic")) is bool
            and type(v.get("pgvector")) is bool
            for v in cols.values()
        ):
            return unavailable
        return {
            "connected": True,
            "semantic": all(v["semantic"] for v in cols.values()),
            "collections": {
                k: {"semantic": v["semantic"], "pgvector": v["pgvector"]} for k, v in cols.items()
            },
        }
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        pause()
        return unavailable
