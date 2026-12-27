"""Private, local multilingual E5 embeddings. No query or CSV leaves the server."""

from functools import lru_cache
from pathlib import Path
from threading import RLock
import hashlib, json, os
from .config import ROOT
from .collections import corpus_path, index_paths

MODEL_ID = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
MODEL_VARIANT = "onnx/model_qint8_avx512_vnni.onnx"
MODEL_FILES = {
    "model.onnx": (
        MODEL_VARIANT,
        "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
    ),
    "tokenizer.json": (
        "onnx/tokenizer.json",
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
}
DIM = 384
MODEL_KEY = f"{MODEL_ID}@{MODEL_REVISION}:onnx-int8-v1"
PASSAGE_VERSION = "title-principle-procedure-guardrails-example-v1"
INDEX, MANIFEST = index_paths()
LOCK = RLock()


def corpus_hash(collection="sales"):
    return hashlib.sha256(corpus_path(collection).read_bytes()).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def model_dir():
    return Path(
        os.getenv(
            "NORIA_E5_MODEL_DIR",
            str(ROOT / "instance" / "models" / "multilingual-e5-small"),
        )
    )


def configured():
    return os.getenv("NORIA_SEMANTIC_ENABLED", "1") == "1" and all(
        (model_dir() / n).is_file() for n in MODEL_FILES
    )


def passage(card):
    return "\n".join(
        [
            card["title"],
            card["principle"],
            " ".join(card.get("procedure", [])),
            card.get("guardrails", ""),
            card.get("example", ""),
        ]
    )


@lru_cache(maxsize=2)
def load_model(path):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    p = Path(path)
    # Verify downloaded artifacts before loading. Cache is keyed by the resolved directory.
    for name, (_, expected) in MODEL_FILES.items():
        if sha256_file(p / name) != expected:
            raise ValueError("Arquivo do modelo local não confere com o hash fixado.")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = min(4, max(1, int(os.getenv("NORIA_EMBEDDING_THREADS", "2"))))
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(p / "model.onnx"), sess_options=opts, providers=["CPUExecutionProvider"]
    )
    tokenizer = Tokenizer.from_file(str(p / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    return tokenizer, session


def embed(texts, kind="query"):
    """Encode with E5 query/passages, attention-masked mean pooling, L2 normalization."""
    import numpy as np

    if kind not in ("query", "passage") or not configured():
        raise RuntimeError("Embeddings locais ainda não preparados.")
    if not texts:
        return np.empty((0, DIM), dtype=np.float32)
    tokenizer, session = load_model(str(model_dir().resolve()))
    outputs = []
    for start in range(0, len(texts), 8):
        with LOCK:
            enc = tokenizer.encode_batch([kind + ": " + str(x) for x in texts[start : start + 8]])
            attrs = {
                "input_ids": "ids",
                "attention_mask": "attention_mask",
                "token_type_ids": "type_ids",
            }
            inputs = {
                i.name: np.asarray([getattr(e, attrs[i.name]) for e in enc], dtype=np.int64)
                for i in session.get_inputs()
            }
            hidden = session.run(None, inputs)[0]
        mask = inputs["attention_mask"][..., None].astype(np.float32)
        pooled = (hidden * mask).sum(1) / np.maximum(mask.sum(1), 1)
        sizes = np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.isfinite(pooled).all() or (sizes <= 0).any() or pooled.shape[1] != DIM:
            raise ValueError("Invalid embedding.")
        outputs.append((pooled / sizes).astype(np.float32))
    return np.vstack(outputs)


def build_local_index(collection="sales"):
    import numpy as np

    index, manifest_path = index_paths(collection)
    index.parent.mkdir(parents=True, exist_ok=True)
    cards = [
        json.loads(l) for l in corpus_path(collection).read_text(encoding="utf-8").splitlines() if l
    ]
    passages = [passage(c) for c in cards]
    hashes = {
        c["chunk_id"]: hashlib.sha256(t.encode("utf-8")).hexdigest()
        for c, t in zip(cards, passages)
    }
    # Only reuse a complete, checksum-verified cache from the exact same model/passage revision.
    cache = {}
    try:
        old = json.loads(manifest_path.read_text())
        if (
            old.get("model"),
            old.get("passage_version"),
            old.get("collection"),
            old.get("index_sha256"),
        ) == (MODEL_KEY, PASSAGE_VERSION, collection, sha256_file(index)):
            with np.load(index, allow_pickle=False) as f:
                ids = f["ids"].tolist()
                previous = f["vectors"]
                if (
                    previous.shape == (len(ids), DIM)
                    and np.isfinite(previous).all()
                    and np.allclose(np.linalg.norm(previous, axis=1), 1, atol=1e-4)
                ):
                    cache = {
                        cid: previous[i]
                        for i, cid in enumerate(ids)
                        if old.get("passage_hashes", {}).get(cid) == hashes.get(cid)
                        and cid in hashes
                    }
    except (OSError, ValueError, KeyError, TypeError):
        pass
    missing = [i for i, c in enumerate(cards) if c["chunk_id"] not in cache]
    if missing:
        fresh = embed([passages[i] for i in missing], "passage")
        cache.update({cards[i]["chunk_id"]: v for i, v in zip(missing, fresh)})
    vectors = np.asarray([cache[c["chunk_id"]] for c in cards], dtype=np.float32)
    if (
        vectors.shape != (len(cards), DIM)
        or not np.isfinite(vectors).all()
        or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)
    ):
        raise ValueError("Vetores novos inválidos; índice anterior preservado.")
    tmp = index.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, ids=np.asarray([c["chunk_id"] for c in cards]), vectors=vectors)
    tmp.replace(index)
    manifest = {
        "model": MODEL_KEY,
        "model_files": {k: v[1] for k, v in MODEL_FILES.items()},
        "corpus_sha256": corpus_hash(collection),
        "collection": collection,
        "passage_version": PASSAGE_VERSION,
        "dimension": DIM,
        "passage_hashes": hashes,
        "reembedded_count": len(missing),
        "records": len(cards),
        "index_sha256": sha256_file(index),
        "local_only": True,
    }
    manifest_tmp = manifest_path.with_suffix(".tmp.json")
    manifest_tmp.write_text(json.dumps(manifest, indent=2) + "\n")
    manifest_tmp.replace(manifest_path)
    load_index.cache_clear()
    return len(cards), DIM


@lru_cache(maxsize=2)
def load_index(index_hash, corpus, collection="sales"):
    import numpy as np

    index, manifest_path = index_paths(collection)
    m = json.loads(manifest_path.read_text())
    if m.get("collection", "sales") != collection:
        raise ValueError("Índice de outra coleção.")
    if (
        m.get("model"),
        m.get("corpus_sha256"),
        m.get("passage_version"),
        m.get("index_sha256"),
    ) != (MODEL_KEY, corpus, PASSAGE_VERSION, index_hash):
        raise ValueError("Índice incompatível; reindexe o corpus.")
    with np.load(index, allow_pickle=False) as f:
        ids = f["ids"].tolist()
        vectors = f["vectors"].astype(np.float32)
    expected_ids = [
        json.loads(line)["chunk_id"]
        for line in corpus_path(collection).read_text(encoding="utf-8").splitlines()
        if line
    ]
    if (
        ids != expected_ids
        or vectors.shape != (len(ids), DIM)
        or not np.isfinite(vectors).all()
        or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)
    ):
        raise ValueError("Índice corrompido.")
    return ids, vectors


def index_ready(collection="sales"):
    try:
        load_index(sha256_file(index_paths(collection)[0]), corpus_hash(collection), collection)
        return True
    except (OSError, ValueError, ImportError, KeyError):
        return False


def vector_literal(v):
    return "[" + ",".join(format(float(x), ".9g") for x in v) + "]"


def build_pg_index(url=None, collection="sales"):
    """Exact cosine index. 60 chunks do not benefit from approximate HNSW."""
    import psycopg

    url = url or os.getenv("DATABASE_URL", "")
    if not url:
        raise RuntimeError("Configure DATABASE_URL.")
    ids, vectors = load_index(
        sha256_file(index_paths(collection)[0]), corpus_hash(collection), collection
    )
    with psycopg.connect(url, connect_timeout=5) as c:
        c.execute("CREATE EXTENSION IF NOT EXISTS vector")
        c.execute(
            "CREATE TABLE IF NOT EXISTS knowledge_embeddings_v2 (chunk_id TEXT NOT NULL, model_revision TEXT NOT NULL, corpus_sha TEXT NOT NULL, embedding vector(384) NOT NULL, PRIMARY KEY(chunk_id,model_revision,corpus_sha))"
        )
        with c.cursor() as cur:
            cur.executemany(
                "INSERT INTO knowledge_embeddings_v2 VALUES (%s,%s,%s,%s::vector) ON CONFLICT(chunk_id,model_revision,corpus_sha) DO UPDATE SET embedding=excluded.embedding",
                [
                    (i, MODEL_KEY, corpus_hash(collection), vector_literal(v))
                    for i, v in zip(ids, vectors)
                ],
            )
    return len(ids), DIM


def pg_rank(vector, url, limit=15, collection="sales"):
    import psycopg

    with psycopg.connect(url, connect_timeout=3) as c:
        rows = c.execute(
            "SELECT chunk_id, 1-(embedding <=> %s::vector) AS similarity FROM knowledge_embeddings_v2 WHERE model_revision=%s AND corpus_sha=%s ORDER BY embedding <=> %s::vector,chunk_id LIMIT %s",
            (
                vector_literal(vector),
                MODEL_KEY,
                corpus_hash(collection),
                vector_literal(vector),
                limit,
            ),
        ).fetchall()
    return [(a, float(b)) for a, b in rows]


def rank(query, limit=15, use_pg=True, collection="sales"):
    """Return ranks and actual backend; fallback is explicit, never silently remote."""
    if not configured() or not index_ready(collection):
        return [], "semantic_unavailable"
    ids, vectors = load_index(
        sha256_file(index_paths(collection)[0]), corpus_hash(collection), collection
    )
    q = embed([query], "query")[0]
    url = os.getenv("DATABASE_URL", "")
    if use_pg and url:
        import psycopg

        try:
            ranked = pg_rank(q, url, limit, collection)
            if ranked:
                return ranked, "pgvector_e5"
        except psycopg.Error:
            pass
    similarity = vectors @ q
    ranks = sorted(range(len(ids)), key=lambda i: (-float(similarity[i]), ids[i]))[:limit]
    return [
        (ids[i], float(similarity[i])) for i in ranks
    ], "local_e5" if not url else "local_e5_pg_unavailable"
