"""Hybrid retrieval with two independently ranked lexical indexes; optional semantic vectors."""

import math, re, collections, json, os
from .collections import corpus_path
from .storage import norm
from .query_analysis import analyze_query


def tokens(t):
    return re.findall(r"[a-z0-9]{2,}", norm(t))


class Knowledge:
    def __init__(self, collection="sales"):
        self.collection = collection
        self.cards = [
            json.loads(l)
            for l in corpus_path(collection).read_text(encoding="utf-8").splitlines()
            if l.strip()
        ]
        self.docs = [tokens(c["title"] + " " + c["text"]) for c in self.cards]
        self.N = len(self.docs)
        self.freq = [collections.Counter(x) for x in self.docs]
        self.df = collections.Counter(k for d in self.freq for k in d)
        self.avg = sum(map(len, self.docs)) / self.N
        self.vecs = [self.vector(f) for f in self.freq]

    def vector(self, f):
        v = {
            k: (1 + math.log(n)) * math.log((1 + self.N) / (1 + self.df.get(k, 0)) + 1)
            for k, n in f.items()
        }
        mag = math.sqrt(sum(x * x for x in v.values())) or 1
        return {k: x / mag for k, x in v.items()}

    def search(self, q, k=5, semantic=True, semantic_only=False, strategy="baseline"):
        from . import rag_client

        if semantic and not semantic_only and rag_client.configured():
            return self.remote(q, k, strategy)
        if strategy == "decomposed":
            return self.decomposed(q, k, semantic)
        if strategy == "diverse":
            return self.diverse(q, k, semantic)
        if strategy != "baseline":
            raise ValueError("Unknown retrieval strategy")
        ts = tokens(q)
        v = self.vector(collections.Counter(ts))
        bm = []
        cos = []
        for i, d in enumerate(self.freq):
            score = 0
            for t in set(ts):
                n = d[t]
                if n:
                    score += (
                        math.log(1 + (self.N - self.df[t] + 0.5) / (self.df[t] + 0.5))
                        * n
                        * 2.2
                        / (n + 1.2 * (0.25 + 0.75 * len(self.docs[i]) / self.avg))
                    )
            bm.append((score, i))
            cos.append((sum(x * self.vecs[i].get(t, 0) for t, x in v.items()), i))
        scores = collections.defaultdict(float)
        for ranklist in (bm, cos):
            for rank, (score, i) in enumerate(sorted(ranklist, key=lambda x: (-x[0], x[1])), 1):
                if score > 0 and not semantic_only:
                    scores[i] += 0.5 / (60 + rank)
        mode = "bm25_tfidf_rrf"
        if semantic:
            from .semantic import rank

            try:
                results, backend = rank(q, limit=20, collection=self.collection)
                idx = {c["chunk_id"]: i for i, c in enumerate(self.cards)}
                if results:
                    for rank_pos, (cid, similarity) in enumerate(results, 1):
                        if cid in idx:
                            scores[idx[cid]] += 1 / (60 + rank_pos)
                    mode = backend if semantic_only else "hybrid_rrf_" + backend
                else:
                    mode = "bm25_tfidf_rrf_semantic_unavailable"
            except Exception:
                mode = "bm25_tfidf_rrf_semantic_unavailable"
        order = sorted(scores, key=lambda i: (-scores[i], i))[:k]
        return [
            {
                **self.cards[i],
                "rank": n + 1,
                "rrf": round(scores[i], 6),
                "retrieval_mode": mode,
            }
            for n, i in enumerate(order)
        ]

    def remote(self, q, k, strategy):
        """Fuse private lexical context locally with remote, public-topic ranks."""
        from . import rag_client
        from .rag_contract import SearchRequest, topics_for
        from .governance import approved_ids

        lexical = self.search(q, k=min(max(k, 20), self.N), semantic=False, strategy=strategy)
        topics = topics_for(q)
        if not topics or k <= 0:
            return [
                {**c, "retrieval_mode": c["retrieval_mode"] + "_remote_no_topic"}
                for c in lexical[:k]
            ]
        result = rag_client.search(
            SearchRequest(
                collection=self.collection, topics=topics, k=min(20, max(1, k)), strategy=strategy
            ),
            approved_ids(self.collection),
        )
        if result is None:
            return [
                {**c, "retrieval_mode": c["retrieval_mode"] + "_rag_unavailable"}
                for c in lexical[:k]
            ]
        # Consume only verified IDs/ranks, never server-provided text or scores.
        by_id = {c["chunk_id"]: c for c in self.cards}
        scores = collections.defaultdict(float)
        for pos, card in enumerate(lexical, 1):
            scores[card["chunk_id"]] += 1.0 / (60 + pos)
        for item in result.items:
            scores[item.chunk_id] += 1.0 / (60 + item.rank)
        ordered = sorted(scores, key=lambda cid: (-scores[cid], cid))[:k]
        return [
            {
                **by_id[cid],
                "rank": pos,
                "rrf": round(scores[cid], 6),
                "retrieval_mode": "remote_topic_fused_" + result.mode,
            }
            for pos, cid in enumerate(ordered, 1)
        ]

    def decomposed(self, query, k=5, semantic=True):
        """Fuse the original and explicit subqueries; rerank with transparent title/principle overlap."""
        analysis = analyze_query(query)
        original = self.search(analysis.original, 20, semantic=semantic)
        lists = [original] + [self.search(q, 20, semantic=semantic) for q in analysis.subqueries]
        candidates = {}
        fused = collections.defaultdict(float)
        for position, items in enumerate(lists):
            weight = 1.0 if position == 0 else 0.35 / max(1, len(lists) - 1)
            for rank, card in enumerate(items, 1):
                cid = card["chunk_id"]
                candidates[cid] = card
                fused[cid] += weight / (60 + rank)
        query_terms = set(tokens(analysis.original))

        def rerank(cid):
            card = candidates[cid]
            terms = set(tokens(card["title"] + " " + card["principle"]))
            coverage = sum(
                math.log(1 + (self.N - self.df.get(t, 0) + 0.5) / (self.df.get(t, 0) + 0.5))
                for t in terms & query_terms
            )
            denominator = (
                sum(
                    math.log(1 + (self.N - self.df.get(t, 0) + 0.5) / (self.df.get(t, 0) + 0.5))
                    for t in query_terms
                )
                or 1
            )
            return fused[cid] + 0.0015 * (coverage / denominator)

        order = sorted(candidates, key=lambda cid: (-rerank(cid), cid))[:k]
        backend = original[0]["retrieval_mode"] if original else "no_hits"
        return [
            {
                **candidates[cid],
                "rank": i + 1,
                "rrf": round(fused[cid], 6),
                "rerank_score": round(rerank(cid), 6),
                "retrieval_mode": "decomposed_rerank_" + backend,
                "query_intent": analysis.intent,
                "subquery_count": len(analysis.subqueries),
            }
            for i, cid in enumerate(order)
        ]

    def diverse(self, query, k=5, semantic=True):
        """Experimental MMR over bounded multi-query candidates; no additional model or network."""
        candidates = self.decomposed(query, min(20, self.N), semantic)
        if not candidates or k <= 0:
            return []
        by_id = {c["chunk_id"]: i for i, c in enumerate(self.cards)}
        vectors = {c["chunk_id"]: self.vecs[by_id[c["chunk_id"]]] for c in candidates}
        relevance = {
            c["chunk_id"]: (len(candidates) - i) / len(candidates) for i, c in enumerate(candidates)
        }
        chosen = []
        result = []
        remaining = {c["chunk_id"]: c for c in candidates}

        def similarity(a, b):
            return sum(v * vectors[b].get(t, 0) for t, v in vectors[a].items())

        while remaining and len(chosen) < k:

            def mmr(cid):
                redundancy = max((similarity(cid, item) for item in chosen), default=0.0)
                return 0.8 * relevance[cid] - 0.2 * redundancy

            cid = min(remaining, key=lambda key: (-mmr(key), key))
            score = mmr(cid)
            card = remaining.pop(cid)
            chosen.append(cid)
            result.append(
                {
                    **card,
                    "rank": len(chosen),
                    "retrieval_mode": "mmr_" + card["retrieval_mode"],
                    "mmr_score": round(score, 6),
                }
            )
        return result
