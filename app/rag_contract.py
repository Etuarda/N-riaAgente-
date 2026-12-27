"""Versioned, privacy-minimizing contract for an independently deployed RAG."""

from hashlib import sha256
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .collections import COLLECTIONS, reference_path
from .governance import approved_ids, inventory
from .semantic import MODEL_KEY, PASSAGE_VERSION
from .storage import norm

Collection = Literal["sales", "branding", "specialists"]
Strategy = Literal["baseline", "decomposed", "diverse"]
PROTOCOL = "noria-rag-topics-v1"
# Fixed vocabulary: raw user questions, names, values, addresses, CSV and conversation
# excerpts never cross this contract. Only fixed identifiers may enter the HTTP body.
TOPICS = {
    "prospeccao": (
        ("prospec", "captac", "captar", "abordagem", "lead"),
        "prospecção captação qualificação abordagem",
    ),
    "spin": (
        ("spin", "diagnostic", "qualific", "necessidad", "descoberta"),
        "diagnóstico SPIN situação problema implicação necessidade",
    ),
    "objecao": (
        ("objec", "caro", "preco", "orcamento", "investimento", "desconto"),
        "objeção preço investimento valor negociação",
    ),
    "retorno": (
        ("follow", "retorno", "acompanh", "responde", "recorrencia", "fideliz"),
        "follow-up acompanhamento recorrência fidelização",
    ),
    "fechamento": (
        ("fech", "proposta", "contrato", "decis", "negoci"),
        "proposta negociação fechamento decisão",
    ),
    "privacidade": (
        ("consent", "recusa", "privacidade", "lgpd", "bloque", "nao contatar"),
        "consentimento recusa privacidade limites",
    ),
    "marca": (
        ("brand", "marca", "identidade", "posicionamento", "visual", "logo"),
        "branding posicionamento identidade visual diferenciação",
    ),
    "conteudo": (
        ("conteudo", "criativo", "instagram", "midia", "post", "marketing", "copy"),
        "marketing conteúdo criativos Instagram copy posicionamento",
    ),
    "web": (
        ("site", "landing", "pagina", "web", "seo", "google"),
        "site landing page SEO presença digital conversão",
    ),
    "automacao": (
        ("automac", "whatsapp", "bot", "crm", "atendimento", "funil"),
        "automação CRM WhatsApp atendimento funil conversão",
    ),
    "software": (
        ("software", "sistema", "integrac", "api", "inteligencia artificial"),
        "sistemas integração software inteligência artificial",
    ),
    "contabilidade": (
        ("contab", "declaracao", "imposto", "fiscal", "contador"),
        "contabilidade declaração de renda encaminhamento profissional",
    ),
    "trafego": (
        ("trafego", "anuncio", "ads", "campanha", "publicidade", "roas"),
        "tráfego pago anúncios campanhas conversão mensuração",
    ),
    "evidencia": (
        ("evidenc", "rubrica", "auditoria", "pesquisa", "fonte", "referencia"),
        "evidência auditoria rubrica pesquisa fontes diagnóstico",
    ),
}


def topics_for(query: str) -> list[str]:
    text = norm(query)
    matches = [
        (sum(term in text for term in triggers), key) for key, (triggers, _) in TOPICS.items()
    ]
    return [key for score, key in sorted(matches, key=lambda pair: -pair[0]) if score][:5]


def fingerprint(collection: Collection) -> str:
    value = {
        "protocol": PROTOCOL,
        "model": MODEL_KEY,
        "passage": PASSAGE_VERSION,
        "corpus": inventory(collection)["sha256"],
        "references": sha256(reference_path(collection).read_bytes()).hexdigest(),
        "approved": sorted(approved_ids(collection)),
        "topics": TOPICS,
    }
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def fully_approved(collection: Collection) -> bool:
    return set(inventory(collection)["card_ids"]) == approved_ids(collection)


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    collection: Collection
    topics: list[str] = Field(min_length=1, max_length=5)
    k: int = Field(ge=1, le=20)
    strategy: Strategy = "baseline"

    @field_validator("topics")
    @classmethod
    def known_topics(cls, value):
        if len(set(value)) != len(value) or any(t not in TOPICS for t in value):
            raise ValueError("Unknown or duplicate public topic")
        return value

    def query(self):
        return " ".join(TOPICS[t][1] for t in self.topics)


class RankedItem(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    chunk_id: str = Field(min_length=1, max_length=80)
    rank: int = Field(ge=1, le=20)


class SearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    protocol: Literal["noria-rag-topics-v1"]
    collection: Collection
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    mode: str = Field(
        pattern=r"^(mmr_)?(decomposed_rerank_)?(hybrid_rrf_(pgvector_e5|local_e5|local_e5_pg_unavailable)|bm25_tfidf_rrf(_semantic_unavailable)?|no_hits)$"
    )
    items: list[RankedItem] = Field(max_length=20)


def fingerprints():
    return {c: fingerprint(c) for c in COLLECTIONS}
