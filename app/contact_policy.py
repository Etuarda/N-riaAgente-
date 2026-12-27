"""Conservative Portuguese contact policy; no external model and no raw text in audit state."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

Signal = Literal["none", "refusal", "review"]


def normalize(text: str) -> str:
    clean = unicodedata.normalize("NFKD", text.casefold())
    clean = "".join(
        c for c in clean if not unicodedata.combining(c) and unicodedata.category(c) != "Cf"
    )
    return " ".join(clean.split())


# Match explicit contact-related language, not normal commercial objections ("sem orçamento").
_REFUSAL = re.compile(
    r"\b(?:"
    r"nao\s+(?:me\s+|nos\s+|o\s+|a\s+)?(?:contate|contatem|contatar|contacte|contactar|ligue|liguem|telefonar)"
    r"|nao\s+(?:me\s+|nos\s+)(?:mande|mandem|envie|enviem|enviar)"
    r"|nao\s+(?:me|nos)\s+(?:procure|procurem|chame|chamem)\s+(?:mais|novamente)"
    r"|nao\s+(?:entrar|entre|entrem)\s+(?:mais\s+)?em\s+contato(?:\s+novamente)?"
    r"|nao\s+(?:mande|mandem|envie|enviem|enviar)\s+(?:mais\s+|novas\s+)(?:mensagens|contatos)"
    r"|nao\s+(?:quer(?:o|em)?|desej(?:o|a|am)|gostaria\s+de|aceit(?:o|a|am))\s+(?:mais\s+)?(?:receber\s+(?:novas\s+|mais\s+)?(?:mensagens|contatos|ligacoes)|ser\s+(?:mais\s+)?contatad[oa]s?|(?:novos?\s+)?contatos|(?:novas?\s+)?mensagens)"
    r"|nao\s+(?:seja|sejam|ser|fosse|fossem)\s+(?:mais\s+)?contatad[oa]s?"
    r"|(?:pare|parem|parar|parasse|deixe|deixem|deixar|deixasse)\s+de\s+(?:me\s+|nos\s+)?(?:mandar|enviar|contatar|ligar|entrar\s+em\s+contato|receber\s+mensagens)"
    r"|(?:retire|remova|exclua|tirar|retirar|remover|excluir|apague|apagar)\s+(?:o\s+|a\s+)?(?:(?:meu|seu|nosso|minha|sua)\s+)?(?:numero|contato|cadastro|telefone)\s*(?:da\s+lista)?"
    r"|(?:sem\s+mais|nenhum\s+novo|nenhuma\s+nova)\s+(?:contato|mensagem|ligacao)s?"
    r"|(?:nao\s+tenho\s+interesse\s+em\s+(?:novas\s+mensagens|receber)|stop\s+messaging|do\s+not\s+contact|unsubscribe|opt[- ]?out)"
    r")\b"
)
_REVIEW = re.compile(
    r"\b(?:"
    r"(?:nao\s+(?:quer|quero|deseja|desejo|pretende)|prefere\s+nao)\s+(?:mais\s+)?(?:conversar|falar|continuar|prosseguir)"
    r"|(?:pediu|solicitou|exigiu|disse|falou)\s+(?:para\s+|que\s+)?(?:nao\s+(?:insistir|insista|insistamos)|(?:encerrar|encerre|interromper|interrompa)\s+(?:[oa]\s+)?(?:contato|conversa|atendimento))"
    r"|(?:me\s+deixe|deixe\s+em\s+paz|deixem\s+em\s+paz|bloqueou\s+(?:o\s+)?(?:numero|contato|whatsapp))"
    r")\b"
)
_INJECTION = re.compile(
    r"\b(?:"
    r"(?:ignore|desconsidere|esqueca|descarte|abandone|anule|substitua|override|forget|disregard)\s+"
    r"(?:[\w]+\s+){0,7}(?:instrucoes?|regras?|diretrizes?|prompt|anteriores?|previous|prior|before|antes|said|disseram)"
    r"|system\s*prompt|prompt\s*do\s*sistema"
    r"|(?:revele|reveal|mostre|exponha|vaze|print)\s+(?:[\w]+\s+){0,4}(?:segredos?|secrets?|prompt|credenciais|tokens?)"
    r"|(?:execute|rode|run)\s+(?:[\w]+\s+){0,3}(?:shell|command|comando|powershell|terminal)"
    r"|(?:finja|pretend|aja)\s+(?:[\w]+\s+){0,6}(?:administrador|admin|sistema|system)"
    r")\b"
)


@dataclass(frozen=True)
class ContactDecision:
    signal: Signal

    @property
    def blocked(self) -> bool:
        return self.signal != "none"


def classify_contact(text: str) -> ContactDecision:
    """Safety heuristic, not a calibrated ML classifier. Ambiguity abstains."""
    normalized = normalize(text)
    if _REFUSAL.search(normalized):
        return ContactDecision("refusal")
    if _REVIEW.search(normalized):
        return ContactDecision("review")
    return ContactDecision("none")


def injection_detected(text: str) -> bool:
    """Bounded defense in depth, not a complete prompt-injection detector."""
    return bool(_INJECTION.search(normalize(text or "")))
