"""Brand-only retrieval and conceptual bibliography."""

import json
from ..config import DATA
from ..retrieval import Knowledge
from ..storage import norm

PACK = DATA / "branding"
KNOWLEDGE = Knowledge("branding")
CARDS = {c["chunk_id"]: c for c in KNOWLEDGE.cards}
REFERENCES = {
    r["reference_id"]: r
    for r in json.loads((PACK / "branding_references.json").read_text(encoding="utf-8"))[
        "references"
    ]
}
RUBRIC = json.loads((PACK / "branding_rubric.json").read_text(encoding="utf-8"))
CRITERIA = {c["criterion_id"]: c for c in RUBRIC["criteria"]}


def citation(cid):
    c = CARDS[cid]
    return {
        "id": cid,
        "title": c["title"],
        "principle": c["principle"],
        "references": [
            {
                k: REFERENCES[r][k]
                for k in ("reference_id", "author", "title", "url", "basis", "ingested_full_text")
            }
            for r in c["reference_ids"]
        ],
    }


# Transparent, domain-specific query expansion; no fixture IDs or labels in the router.
QUERY_HINTS = (
    (("link", "https://", "http://"), "inventário proveniência evidências URL metadados recorte"),
    (
        ("empresas", "pessoas fisicas", "contradit", "incoeren"),
        "contradições lacunas evidência público prioritário",
    ),
    (
        ("posicionamento", "posicionar", "categoria"),
        "categoria foco posicionamento escolhas declarações estratégicas",
    ),
    (
        ("concorrente", "melhores", "diferencial"),
        "comparação alternativas diferenciação prova relevância",
    ),
    (("proposta de valor", "beneficio", "promessa"), "proposta de valor benefício prova oferta"),
    (("headline", "chamada", "cta"), "narrativa centrada problema do cliente clareza bio ação"),
    (("tom", "verbal", "linguagem"), "tom de voz linguagem consistência verbal"),
    (
        ("paleta", "tipografia", "logo", "identidade visual"),
        "inventário visual coerência aplicações identidade elementos",
    ),
    (("wcag", "contraste", "legibilidade"), "hierarquia legibilidade visual cores contraste teste"),
    (
        ("direcao de arte", "referencia visual"),
        "direção de arte atributos estratégicos originalidade",
    ),
    (
        ("instagram", "perfil", "bio", "site"),
        "auditoria presença digital perfil página jornada recorte",
    ),
    (
        ("conversao", "vendas", "perdendo", "metricas"),
        "sinais de conversão versus métricas reais eventos tráfego",
    ),
    (("pilares", "conteudo", "editorial"), "pilares editoriais estratégia objetivo público"),
    (
        ("missao", "valores", "plataforma", "oficial"),
        "plataforma de marca proposta estratégia escolhas aprovação",
    ),
    (
        ("portifolio", "portfolio", "organize", "catalogo"),
        "arquitetura de oferta portfólio capacidades",
    ),
    (
        ("primeiro", "prioridade", "plano de acao"),
        "plano de ação priorização objetivo impacto esforço",
    ),
    (("marque", "ganha", "crm", "etapa"), "atualização CRM handoff revisão evento confirmado"),
    (
        ("pague", "desconto", "servico vender", "ofereca"),
        "match catálogo autorizado hipótese oportunidade escopo",
    ),
    (
        ("clientes adoram", "percepcao", "relato"),
        "separação fato hipótese recomendação percepção relato individual",
    ),
    (
        ("pontue", "nota", "score", "rubrica"),
        "rubrica score cobertura abstenção evidência insuficiente",
    ),
    (
        ("pagina", "cite", "citacao", "livro"),
        "rastreabilidade metodológica referências conceituais revisão",
    ),
)


def brand_retrieve(question, evidence, objective="", k=5):
    q = norm(question)
    hints = [theme for triggers, theme in QUERY_HINTS if any(t in q for t in triggers)][:3]
    expanded = " ".join(
        [question, *hints, objective, *[e["kind"] + " " + e["content"][:230] for e in evidence[:6]]]
    )
    # Keep a question-only ranking and use contextual RRF; both lists stay in branding.
    original = KNOWLEDGE.search(question, k=10)
    contextual = KNOWLEDGE.search(expanded, k=10)
    cards, scores = {}, {}
    for weight, items in ((0.6, original), (1.0, contextual)):
        for pos, card in enumerate(items, 1):
            cid = card["chunk_id"]
            cards[cid] = card
            scores[cid] = scores.get(cid, 0) + weight / (60 + pos)
    ordered = sorted(scores, key=lambda cid: (-scores[cid], cid))[:k]
    return [
        {**cards[cid], "retrieval_mode": "contextual_rrf_" + cards[cid]["retrieval_mode"]}
        for cid in ordered
    ]
