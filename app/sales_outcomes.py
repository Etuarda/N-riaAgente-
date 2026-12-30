"""Contextual objections about business outcomes, distinct from contact follow-up.

Authored guidance grounded in approved sales cards. Signals describe what to
investigate, never a measured client fact or a promised conversion.
"""

from dataclasses import dataclass
import re


# A customer replying late is not a product failing to generate returns.
CONTACT_RETURN = re.compile(
    r"\b(?:follow[- ]?up|retomar (?:a |o )?(?:conversa|contato|proposta)|visualizou|sem resposta|nao respondeu|"
    r"mensagem de retorno|retorno (?:ao|do) (?:cliente|contato|lead)|"
    r"(?:cliente|contato|lead|pessoa) (?:ainda )?nao (?:(?:deu|da|dar) (?:nenhum )?retorno|retornou|respondeu)\b)"
)
OUTCOME = re.compile(
    r"\b(?:nao (?:da|dar|deu|traz|trouxe|gera|gerou|tem|teve|vou ter|vai (?:dar|gerar|trazer)|"
    r"consigo ver|vejo|vi)(?:\s+\w+){0,5}\s+(?:retorno|resultados?|leads?|clientes?|vendas?|"
    r"orcamentos?|conversoes?|contatos?)|sem (?:retorno|resultados?|vendas?|leads?)|"
    r"retorno (?:do|sobre o) investimento|retorno financeiro|"
    r"nao (?:funciona|funcionou|compensa|vale a pena)|"
    r"vale a pena|roi|roas|nao (?:tive|temos|consegui)(?:\s+\w+){0,5}\s+(?:resultado|retorno|venda)s?)\b"
)
COMMERCIAL_OUTCOME = re.compile(
    r"\b(?:investimento|financeiro|roi|roas|resultados?|vendas?|leads?|conversoes?|"
    r"objecao|compensa|vale a pena)\b"
)


def is_contact_return(text: str) -> bool:
    return bool(CONTACT_RETURN.search(text))


def is_outcome_objection(text: str, service_id: str = "") -> bool:
    """Text is already normalized. An explicit contact-action cue wins."""
    return (
        not is_contact_return(text)
        and bool(OUTCOME.search(text))
        and bool(service_id or COMMERCIAL_OUTCOME.search(text))
    )


@dataclass(frozen=True)
class OutcomeProfile:
    subject: str
    goal: str
    measurement: str
    hypotheses: str
    question: str


DEFAULT = OutcomeProfile(
    "a solução",
    "um resultado que faça sentido para o negócio",
    "situação atual, volume e resultados no período",
    "adequação da solução, processo e acompanhamento",
    "Qual resultado você esperava perceber?",
)
WEB = OutcomeProfile(
    "o site",
    "apresentar a oferta e facilitar pedidos de orçamento",
    "visitas, cliques no WhatsApp/formulário, contatos qualificados e propostas",
    "origem do tráfego, clareza da oferta, usabilidade e atendimento dos contatos",
    "O site recebe visitas e não gera contatos, ou quase ninguém chega até ele?",
)
ARCHITECTURE_WEB = OutcomeProfile(
    "o site",
    "apresentar o portfólio e facilitar pedidos de orçamento de projetos",
    "visitas ao portfólio, cliques no WhatsApp/formulário, briefings e propostas",
    "origem das visitas, clareza do portfólio, facilidade de contato e resposta aos briefings",
    "Quem chega ao portfólio consegue pedir um orçamento com facilidade, ou o site recebe poucas visitas?",
)
CAMPAIGNS = OutcomeProfile(
    "os anúncios",
    "atrair contatos compatíveis com a oferta",
    "investimento, leads, contatos qualificados e propostas no período",
    "segmentação, criativo, página de destino, mensuração e acompanhamento dos leads",
    "O maior problema tem sido o custo dos contatos ou a qualidade e conversão deles?",
)
CONTENT = OutcomeProfile(
    "o conteúdo",
    "conectar a comunicação a uma ação comercial relevante",
    "alcance qualificado, cliques, conversas iniciadas e contatos por conteúdo",
    "público, mensagem, frequência, chamada para ação e jornada após o conteúdo",
    "O conteúdo chega às pessoas certas ou as pessoas veem mas não entram em contato?",
)
BRAND = OutcomeProfile(
    "a marca",
    "tornar a oferta compreensível e reconhecível pelo público",
    "compreensão da oferta, reconhecimento e qualidade das consultas",
    "clareza do posicionamento, consistência visual e canais de descoberta",
    "O desafio é ser encontrado ou fazer o público entender por que escolher você?",
)
PROCESS = OutcomeProfile(
    "a solução de organização",
    "reduzir esforço manual e facilitar o acompanhamento",
    "tempo por tarefa, erros, pendências e volume processado",
    "processo atual, adoção, integração, qualidade dos dados e responsabilidades",
    "Qual tarefa hoje consome mais tempo ou gera mais retrabalho?",
)
DISCOVERY = OutcomeProfile(
    "a captação digital",
    "facilitar descoberta e contato por pessoas relevantes",
    "origem dos contatos, pedidos qualificados e avanço no funil",
    "visibilidade, oferta, canal de contato e acompanhamento",
    "Os contatos não estão chegando ou chegam e não avançam?",
)

_PROFILES = {
    "PD-01": WEB,
    "PD-02": DISCOVERY,
    "PM-01": CAMPAIGNS,
    "PM-02": CAMPAIGNS,
    "MK-01": CONTENT,
    "MK-02": CONTENT,
    "BR-01": BRAND,
    "BR-02": BRAND,
    "CD-01": DISCOVERY,
    "CD-02": PROCESS,
    "OI-01": PROCESS,
    "OI-02": PROCESS,
    "OI-03": PROCESS,
}


def profile_for(service_id: str, sector: str = "") -> OutcomeProfile:
    if service_id == "PD-01" and sector == "architecture":
        return ARCHITECTURE_WEB
    return _PROFILES.get(service_id, DEFAULT)


@dataclass(frozen=True)
class OutcomeGuidance:
    answer: str
    recommendations: tuple[tuple[str, str], ...]
    draft: str
    draft_ids: tuple[str, ...]
    next_question: str


def compose_outcome(
    intent: str, service_id: str, sector: str, tone: str, prior_outcome: bool
) -> OutcomeGuidance | None:
    """Provide actionable output instead of reciting the grounding card."""
    if intent not in {"results", "price"} or (intent == "price" and not service_id):
        return None
    # Accounting is a referral, never an NÓRIA outcome or tax advisory.
    if service_id == "AC-01":
        return None
    p = profile_for(service_id, sector)
    if intent == "results":
        answer = (
            f"A objeção é sobre o retorno de {p.subject.removeprefix('o ').removeprefix('a ')}, "
            "não sobre a falta de resposta de um contato. Acolha a preocupação e não prometa vendas. "
            f"Primeiro, descubra se o objetivo é {p.goal} e se existe alguma medição anterior."
        )
        recommendations = (
            (
                "OBJ-01",
                "Valide o receio e pergunte o que a pessoa considera retorno; não assuma que já houve uma experiência ruim.",
            ),
            ("DIS-05", f"Combine um critério de sucesso e uma linha de base: {p.measurement}."),
            ("VAL-02", f"Investigue hipóteses antes de oferecer uma solução: {p.hypotheses}."),
            (
                "VAL-04",
                "Se houver um gargalo confirmado, apresente uma entrega delimitada e explique o que depende de terceiros; não garanta resultado.",
            ),
        )
        draft = (
            f"Entendo sua preocupação. Ter {p.subject.removeprefix('o ').removeprefix('a ')} por si só não garante resultado. "
            f"A ideia é {p.goal}. Antes de investir, faz sentido entender onde está a dificuldade. {p.question}"
        )
        if tone == "informal":
            draft = (
                f"Faz sentido você pensar nisso! Só ter {p.subject.removeprefix('o ').removeprefix('a ')} não garante resultado. "
                f"A ideia é {p.goal}. Me conta: {p.question[0].lower() + p.question[1:]}"
            )
        return OutcomeGuidance(answer, recommendations, draft, ("OBJ-01", "DIS-05"), p.question)
    concern = (
        " A preocupação anterior com retorno merece ser tratada junto com o preço, sem presumir um orçamento."
        if prior_outcome
        else ""
    )
    answer = (
        f"Valide a preocupação com o preço de {p.subject.removeprefix('o ').removeprefix('a ')}. "
        f"Separe investimento disponível, valor percebido e escopo da entrega.{concern} "
        f"Retome o objetivo: {p.goal}."
    )
    recommendations = (
        (
            "OBJ-02",
            "Descubra se o valor está acima do orçamento ou se faltou clareza sobre o benefício e a entrega.",
        ),
        (
            "DIS-05",
            f"Conecte o investimento ao objetivo confirmado e ao que pode ser acompanhado: {p.measurement}.",
        ),
        (
            "VAL-04",
            "Explique entregáveis, exclusões e alternativas de escopo que realmente existam; não invente desconto ou prometa retorno.",
        ),
    )
    draft = (
        f"Entendo sua preocupação com o investimento. A ideia de {p.subject.removeprefix('o ').removeprefix('a ')} é {p.goal}. "
        "Podemos alinhar o que está incluído e o que faz sentido priorizar, sem prometer um resultado que depende de outros fatores. "
        "O valor ficou fora do seu orçamento ou você ainda tem dúvidas sobre o benefício?"
    )
    if tone == "informal":
        draft = (
            f"Entendo! O investimento precisa fazer sentido pra você. A ideia é {p.goal}. "
            + (
                "Se a preocupação também é o retorno, podemos definir como acompanhar esse resultado. "
                if prior_outcome
                else ""
            )
            + "O valor ficou fora do que você tinha em mente ou faltou entender o que a entrega pode ajudar a melhorar?"
        )
    elif prior_outcome:
        draft = draft.replace(
            "Podemos alinhar",
            "Se a preocupação também é o retorno, podemos definir como acompanhar esse resultado. Podemos alinhar",
        )
    return OutcomeGuidance(
        answer,
        recommendations,
        draft,
        ("OBJ-02", "VAL-04"),
        "O preço está fora do orçamento ou a pessoa ainda não percebeu o valor da entrega?",
    )
