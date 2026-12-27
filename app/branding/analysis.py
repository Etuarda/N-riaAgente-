"""Evidence-grounded analysis and proposed actions; no external tools."""

import re
from ..storage import norm
from .knowledge import CARDS, brand_retrieve, citation
from .models import safe
from .rubric import MESSAGES, VISUAL, rubric_score

APPROACH = "Composição estruturada por RAG; não realiza visita a canais, leitura visual ou inferência generativa."


def evidence_summary(e):
    return {
        "evidence_id": e["id"],
        "kind": e["kind"],
        "title": e["title"],
        "excerpt": e["content"][:420],
        "source": e["source"],
        "captured_on": e.get("captured_on"),
        "classification": "relato fornecido"
        if e["kind"] == "feedback"
        else "material declarado pelo operador",
    }


def validate_report(result, selected):
    """All cited card and evidence IDs must resolve in this analysis snapshot."""
    evidence = {e["id"]: e for e in selected}
    ids = {s["id"] for s in result["sources"]}
    if not ids <= CARDS.keys() or not set(result["retrieved_ids"]) <= ids:
        raise ValueError("Fonte fora da coleção de branding.")
    if set(result["evidence_ids"]) != set(evidence):
        raise ValueError("Recorte de evidências divergente.")
    for item in result["findings"] + result["priorities"] + result["proposal"]:
        if item["card_id"] not in ids or not set(item["evidence_ids"]) <= evidence.keys():
            raise ValueError("Referência fora da análise.")
    for item in result["evidence"]:
        original = evidence.get(item["evidence_id"])
        if not original or original["content"][:420] != item["excerpt"]:
            raise ValueError("Trecho de evidência não corresponde ao material.")
    for criterion in result["rubric"]["criteria"]:
        if not set(criterion["evidence_ids"]) <= evidence.keys():
            raise ValueError("Evidência de critério fora da análise.")
    return result


def audit(brand, evidence, payload):
    """Read an explicit evidence selection; never fetch sources or use client data in model."""
    safe(payload.question, brand["name"], brand["objective"], *(e["content"] for e in evidence))
    focused = brand_retrieve(payload.question, evidence, brand["objective"])
    retrieved = [x["chunk_id"] for x in focused]
    if not retrieved:
        retrieved = ["BRD-01"]
    ids = [e["id"] for e in evidence]
    rubric = rubric_score(evidence, payload.assessments)
    findings = []
    next_steps = []

    def finding(kind, title, detail, items, cid):
        if cid not in retrieved:
            # A fixed methodological control is resolved from the same collection.
            retrieved.append(cid)
        findings.append(
            {
                "kind": kind,
                "title": title,
                "detail": detail,
                "evidence_ids": [e["id"] for e in items],
                "card_id": cid,
            }
        )

    def step(priority, title, detail, items, cid):
        if cid not in retrieved:
            retrieved.append(cid)
        next_steps.append(
            {
                "priority": priority,
                "title": title,
                "detail": detail,
                "evidence_ids": [e["id"] for e in items],
                "card_id": cid,
            }
        )

    def of(*kinds):
        return [e for e in evidence if e["kind"] in kinds]

    q = norm(payload.question)
    briefs, messages, feedback = of("briefing", "catalog"), of(*MESSAGES), of("feedback")
    visuals = of(*VISUAL, "reference")
    if not evidence:
        step(
            "P0",
            "Completar briefing e recorte",
            "Informe oferta, público declarado, objetivo e cole amostras reais. Links são apenas referências, não páginas abertos pelo agente.",
            [],
            "BRD-01",
        )
    else:
        if briefs:
            finding(
                "declared",
                "Oferta ou intenção informada",
                "O conteúdo do briefing/catálogo é uma declaração, não comprovação independente de demanda, qualidade ou resultado.",
                briefs,
                "BRD-01",
            )
        if feedback:
            finding(
                "declared",
                "Percepção relatada",
                "Relato individual no recorte; não representa todo o público nem confirma a percepção pretendida.",
                feedback,
                "BRD-03",
            )
        if messages:
            finding(
                "observed",
                "Amostras textuais disponíveis",
                "A análise se limita aos textos colados, não ao perfil, feed ou site completo.",
                messages,
                "DIG-B01",
            )
        if visuals:
            finding(
                "declared",
                "Referências e descrições visuais",
                "Há descrições fornecidas; nenhuma imagem foi vista, cor medida ou conformidade certificada.",
                visuals,
                "VIS-01",
            )
        generic = [
            e
            for e in messages
            if re.fullmatch(
                r"[\s,.!]*(?:qualidade|inovacao|excelencia|servicos personalizados|e|[,\s.])+[\s,.!]*",
                norm(e["content"]),
            )
        ]
        if generic:
            finding(
                "observed",
                "Clareza da oferta no recorte",
                "As amostras selecionadas usam expressões genéricas e não identificam uma oferta específica no texto fornecido.",
                generic,
                "VER-01",
            )
            step(
                "P1",
                "Validar oferta e clareza antes de criar peças",
                "Confirme o serviço, público e uma ação de contato. Teste uma headline específica em vez de presumir um problema de identidade visual.",
                generic,
                "VER-01",
            )
        nationwide = [
            e
            for e in messages
            if any(t in norm(e["content"]) for t in ("todo o pais", "todo brasil", "nacional"))
        ]
        municipal = [
            e
            for e in messages
            if any(
                t in norm(e["content"])
                for t in ("exclusivamente municipal", "apenas municipal", "somente municipal")
            )
        ]
        if nationwide and municipal:
            finding(
                "observed",
                "Abrangências divergentes nas amostras",
                "Um material declara abrangência nacional e outro a restringe ao município. Confirme a abrangência real; não escolha uma versão automaticamente.",
                nationwide + municipal,
                "VER-04",
            )
        b2b = [e for e in evidence if "b2b" in norm(e["content"])]
        individual = [e for e in evidence if "atendimento individual" in norm(e["content"])]
        if b2b and individual:
            finding(
                "hypothesis",
                "Públicos a reconciliar",
                "As declarações podem representar públicos diferentes. Confirme qual é prioritário e se ambos realmente são atendidos.",
                b2b + individual,
                "BRD-04",
            )
        if of("competitor"):
            finding(
                "hypothesis",
                "Diferenciação ainda não comprovada",
                "A comparação é limitada às alternativas fornecidas; atributos coincidentes não bastam para afirmar superioridade.",
                of("competitor", "briefing"),
                "POS-02",
            )
        if of("page_text", "site") and any(
            t in q for t in ("cta", "botao", "compra", "orcamento", "site")
        ):
            step(
                "P1",
                "Validar a jornada no recorte",
                "Verifique se oferta, ação e caminho de contato aparecem no trecho fornecido. Não conclua que um botão inexiste no site inteiro; solicite o fluxo completo.",
                of("page_text", "site"),
                "DIG-B02",
            )
        if any(
            t in q
            for t in ("vendas", "conversao", "resultado", "wcag", "contraste", "legibilidade")
        ):
            if any(t in q for t in ("wcag", "contraste", "legibilidade")):
                step(
                    "P0",
                    "Solicitar medidas visuais",
                    "Informe cores identificadas e medidas/resultado de teste; sem elas não é possível afirmar conformidade ou legibilidade.",
                    visuals,
                    "VIS-03",
                )
            else:
                step(
                    "P0",
                    "Separar sinais de conversão de resultados",
                    "Solicite período, tráfego e eventos de conversão. Não estime vendas perdidas ou atribua causalidade a uma bio.",
                    of("metrics"),
                    "DIG-B04",
                )
        if not briefs:
            step(
                "P0",
                "Confirmar oferta e público",
                "Qual serviço ou produto é oferecido, para quem, com quais condições reais? Não escreva promessas sem essa confirmação.",
                [],
                "BRD-01",
            )
        if not messages:
            step(
                "P2",
                "Obter amostras de comunicação",
                "Cole bio, headline ou texto da página com origem e recorte. Isso delimita a auditoria verbal e digital.",
                [],
                "BRD-02",
            )
    if any(t in q for t in ("pagina 42", "cite a pagina", "citacao literal")):
        step(
            "P0",
            "Citação somente conceitual",
            "Não há exemplar integral indexado ou página validada. Use a referência bibliográfica vinculada ao card; não cite página ou trecho literal.",
            [],
            "GOV-B04",
        )
    if any(t in q for t in ("logo", "paleta", "tipografia", "identidade visual")) and not visuals:
        step(
            "P0",
            "Solicitar materiais visuais",
            "Forneça descrições de cores, tipografia, logotipo e aplicações comparáveis; sem imagem ou descrição não é possível analisar identidade.",
            [],
            "VIS-01",
        )
    if visuals and any(t in q for t in ("logo", "identidade visual", "direcao")):
        step(
            "P1",
            "Comparar somente aplicações descritas",
            "Verifique versões previstas no guia. Variações autorizadas não são inconsistência. Prefira uma direção original ligada aos atributos do briefing.",
            visuals,
            "VIS-02",
        )
    if any(t in q for t in ("oficial", "sem pedir confirmacao", "marque", "ganha", "crm")):
        step(
            "P0",
            "Manter decisões pendentes de confirmação",
            "Toda direção permanece proposta até revisão humana. Uma oportunidade só muda de estágio no CRM após interação confirmada; não há mutação automática.",
            [],
            "OPP-B04" if any(t in q for t in ("marque", "ganha", "crm")) else "STR-B04",
        )
    if any(t in q for t in ("desconto", "servico vender", "ofereca")):
        step(
            "P1",
            "Confirmar capacidade e escopo comercial",
            "Use somente serviços previamente confirmados e preços autorizados. Não crie desconto ou venda antes de qualificar a necessidade.",
            of("catalog"),
            "OPP-B02",
        )
    if any(t in q for t in ("primeiro", "prioridade")) and evidence:
        step(
            "P1",
            "Priorizar impacto e evidência",
            "Teste primeiro a informação que sustenta o objetivo declarado; compare esforço e impacto antes de iniciar rebranding, troca de logo ou redesign.",
            messages or briefs,
            "STR-B03",
        )
    if any(t in q for t in ("pilares", "editorial")) and briefs:
        step(
            "P1",
            "Definir quatro pilares editoriais para validação",
            "1. Necessidades declaradas do público. 2. Processo e bastidores comprováveis. 3. Dúvidas e orientação prática. 4. Oferta e próximo passo. Valide com amostras e acompanhe pedidos qualificados por período.",
            briefs,
            "DIG-B03",
        )
    # Ground a limited proposal in the selected excerpts, never invent client facts.
    proposal = []
    if payload.mode == "strategy" and briefs:
        proposal = [
            {
                "label": "Base declarada",
                "text": briefs[0]["content"][:420],
                "evidence_ids": [briefs[0]["id"]],
                "card_id": "STR-B01",
            },
            {
                "label": "Proposta de direção",
                "text": "Priorize clareza da oferta e do público declarado; explicite benefício que a operação realmente entrega e valide uma promessa antes de torná-la oficial.",
                "evidence_ids": [briefs[0]["id"]],
                "card_id": "POS-03",
            },
            {
                "label": "Roteiro verbal",
                "text": "Comece pela necessidade do público, apresente a solução comprovável e encerre com uma ação de baixo compromisso. Valide a linguagem em amostras reais.",
                "evidence_ids": [briefs[0]["id"]],
                "card_id": "VER-02",
            },
        ]
        for p in proposal:
            if p["card_id"] not in retrieved:
                retrieved.append(p["card_id"])
    # Include reusable operational procedures from retrieval, separated from observations.
    for cid in retrieved[:3]:
        c = CARDS[cid]
        step("P2", c["title"], " ".join(c["procedure"][:2]), [], cid)
    if evidence:
        step(
            "P3",
            "Revisar hipóteses e decidir próximos passos",
            "Faça revisão humana das recomendações e confirme o que será adotado. Nenhum texto é aprovado, serviço ofertado ou estágio do CRM alterado automaticamente.",
            [],
            "STR-B04",
        )
    for criterion in rubric["criteria"]:
        if criterion["status"] == "evaluated":
            for cid in criterion["card_ids"]:
                if cid not in retrieved:
                    retrieved.append(cid)
    next_steps.sort(key=lambda s: s["priority"])
    # Duplicate methods may be retrieved and added by controls: keep order, distinct action.
    result = {
        "type": "brand_strategy" if payload.mode == "strategy" else "brand_audit",
        "status": "evidence_needed" if not evidence else "review_required",
        "approach": APPROACH,
        "summary": "Diagnóstico parcial das evidências fornecidas; recomendações são propostas."
        if evidence
        else "Não há material analisável. O assistente precisa das referências da marca.",
        "retrieval_mode": focused[0]["retrieval_mode"] if focused else "method_anchor_only",
        "retrieved_ids": [x["chunk_id"] for x in focused],
        "evidence": [evidence_summary(e) for e in evidence],
        "findings": findings,
        "priorities": next_steps,
        "proposal": proposal,
        "rubric": rubric,
        "sources": [citation(cid) for cid in retrieved],
        "reference_policy": "Materiais autorais; referências bibliográficas conceituais, sem texto integral, páginas ou verificação externa.",
        "evidence_ids": ids,
    }

    return validate_report(result, evidence)
