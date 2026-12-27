"""Local, human-reviewed SDR preparation. Never sends or fetches external messages."""

from typing import Literal
from urllib.parse import quote, urlparse
import re
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .agent import guarded, run_diagnosis, KNOWLEDGE
from .storage import norm
from .contact_policy import classify_contact

Channel = Literal["whatsapp", "instagram"]
Purpose = Literal["initial", "qualification", "followup", "objection"]


def phone(value: str) -> str:
    s = value.strip()
    if not s:
        return ""
    if not re.fullmatch(r"\+?[\d\s().-]+", s):
        raise ValueError("Informe número comercial; DDI e DDD obrigatórios.")
    digits = re.sub(r"\D", "", s)
    if not s.startswith("+") and len(digits) in (10, 11):
        digits = "55" + digits
    if not re.fullmatch(r"[1-9][0-9]{7,14}", digits):
        raise ValueError("Número fora do formato internacional.")
    if digits.startswith("55") and len(digits) not in (12, 13):
        raise ValueError("Número brasileiro exige DDD e 8 ou 9 dígitos locais.")
    return digits


def handle(value: str) -> str:
    s = value.strip()
    if not s:
        return ""
    if "://" in s:
        u = urlparse(s)
        if (
            u.scheme != "https"
            or u.netloc.lower() not in ("instagram.com", "www.instagram.com")
            or u.query
            or u.fragment
        ):
            raise ValueError("Use @usuario ou URL oficial de perfil do Instagram.")
        s = u.path.strip("/")
    s = s.removeprefix("@").lower()
    if not re.fullmatch(r"[a-z0-9._]{1,30}", s) or s in {
        "p",
        "reel",
        "reels",
        "stories",
        "explore",
        "accounts",
        "direct",
    }:
        raise ValueError("Usuário de Instagram inválido.")
    return s


class SDRProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    whatsapp: str = Field(default="", max_length=40)
    instagram: str = Field(default="", max_length=150)
    observation: str = Field(default="", max_length=400)
    source: str = Field(default="", max_length=300)
    whatsapp_permission: bool = False
    instagram_permission: bool = False
    permission_source: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def check(self):
        self.whatsapp = phone(self.whatsapp)
        self.instagram = handle(self.instagram)
        if self.observation and not self.source:
            raise ValueError("Informe a origem da observação comercial.")
        if (self.whatsapp_permission or self.instagram_permission) and not self.permission_source:
            raise ValueError("Registre a origem da autorização de contato.")
        if (self.whatsapp_permission and not self.whatsapp) or (
            self.instagram_permission and not self.instagram
        ):
            raise ValueError("O contato autorizado deve estar preenchido.")
        if any(guarded(x) for x in (self.observation, self.source, self.permission_source)):
            raise ValueError("Entrada rejeitada pelo guardrail.")
        return self


class SDRPlanInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purpose: Purpose = "initial"
    channel: Channel = "whatsapp"
    llm_consent: bool = False


class SDROpenInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    channel: Channel
    message: str = Field(min_length=1, max_length=1200)
    reviewed: bool


PURPOSES = {
    "initial": (
        "prospecção abordagem inicial baseada em evidência rapport pergunta de contexto",
        ("PRO-04", "COM-06", "DIS-02"),
    ),
    "qualification": (
        "descoberta consultiva perguntas de situação problema prioridade decisão qualificação",
        ("DIS-02", "DIS-03", "DIS-06"),
    ),
    "followup": (
        "follow up retorno contextual sem pressão cadência autorização",
        ("FUP-01", "COM-06"),
    ),
    "objection": ("objeções escuta confirmação recusa respeito sem pressão", ("OBJ-01", "OBJ-06")),
}


def imported_profile(record: dict, mapping: dict) -> dict:
    raw = record.get("raw", {})

    def get(key, limit):
        return str(raw.get(mapping.get(key, ""), "") or "").strip()[:limit]

    # CSV values are candidate data only. Never import consent as a fact.
    return {
        "whatsapp": get("whatsapp", 40),
        "instagram": get("instagram", 150),
        "observation": get("sdr_observation", 400),
        "source": get("sdr_source", 300),
        "whatsapp_permission": False,
        "instagram_permission": False,
        "permission_source": "",
    }


def draft_plan(record: dict, profile: dict, request: SDRPlanInput) -> dict:
    if (
        record["stage"] == "nao_contatar"
        or classify_contact(str(profile.get("observation", ""))).blocked
        or guarded(record["display_name"])
        or any(guarded(str(profile.get(k, ""))) for k in ("observation", "source"))
    ):
        return {"status": "blocked", "reason": "Registro bloqueado ou conteúdo não autorizado."}
    if request.purpose in ("followup", "objection") and record["stage"] not in (
        "contatado",
        "reuniao",
        "proposta",
        "qualificado",
    ):
        return {
            "status": "blocked",
            "reason": "Registre uma interação real antes de preparar retorno ou tratar objeção.",
        }
    sector = norm(record.get("segment", ""))
    therapeutic = any(x in sector for x in ("psic", "terap", "acupunt", "saude", "clinica"))
    focus = (
        "agendamentos e atendimento"
        if therapeutic
        else "recepção e acompanhamento de solicitações comerciais"
    )
    observation = profile.get("observation", "").strip()
    # A declared observation can refine a question, never establish a deficiency.
    evidence_terms = norm(observation) if profile.get("source", "").strip() else ""
    if "agend" in evidence_terms or "agenda" in evidence_terms:
        focus = "organização dos agendamentos"
    elif any(term in evidence_terms for term in ("instagram", "redes socia", "direct")):
        focus = "acompanhamento das solicitações pelas redes sociais"
    elif "online" in evidence_terms and therapeutic:
        focus = "agendamentos de atendimento online"
    elif "whatsapp" in evidence_terms:
        focus = "organização do atendimento pelo WhatsApp"
    elif any(term in evidence_terms for term in ("site", "pagina")):
        focus = "recepção de solicitações pelo site"
    question, anchors = PURPOSES[request.purpose]
    # No contact data or manually entered observations leave the stored record.
    diagnosis = run_diagnosis(record, question + " " + focus, {}, request.llm_consent)
    if diagnosis["status"] == "blocked":
        return {"status": "blocked", "reason": diagnosis["reason"]}
    # Retrieve meaningful cards for the specific sales stage and retain explicit governance anchors.
    by_id = {c["chunk_id"]: c for c in KNOWLEDGE.cards}
    selected = list(dict.fromkeys([*anchors, *(c["id"] for c in diagnosis["sources"])]))[:7]
    sources = [
        {
            "id": i,
            "title": by_id[i]["title"],
            "principle": by_id[i]["principle"],
            "references": by_id[i]["reference_ids"],
        }
        for i in selected
        if i in by_id
    ]
    name = " ".join(record["display_name"].split())[:90]
    opening = f"Olá, equipe de {name}! Sou da NÓRIA."
    # Evidence remains a separately displayed operator declaration, not an independently verified claim.
    if request.purpose == "initial":
        body = f"Trabalhamos com soluções digitais para organizar {focus}. Como vocês lidam com esse processo hoje? Se fizer sentido, podemos conversar brevemente."
    elif request.purpose == "qualification":
        body = f"Gostaria de entender melhor como vocês organizam {focus}. Existe alguma etapa que desejam simplificar?"
    elif request.purpose == "followup":
        body = "Retomo apenas para saber se conversar sobre a organização do atendimento ainda faz sentido neste momento. Se não for prioridade, tudo bem."
    else:
        body = "Quero entender melhor sua dúvida antes de sugerir qualquer solução. Qual aspecto gostaria de esclarecer? Se preferir encerrar por aqui, tudo bem."
    return {
        "status": "review_required",
        "mode": diagnosis["mode"],
        "channel": request.channel,
        "purpose": request.purpose,
        "focus": focus,
        "observation": observation,
        "source": profile.get("source", ""),
        "draft": f"{opening} {body}",
        "sources": sources,
        "services": diagnosis["service_options"],
        "next_action": diagnosis["next_action"],
        "trace": diagnosis["trace"],
    }


def prepare_link(record: dict, profile: dict, request: SDROpenInput) -> str:
    if (
        record["stage"] == "nao_contatar"
        or classify_contact(str(profile.get("observation", ""))).blocked
    ):
        raise ValueError("Registro marcado não contatar.")
    if not request.reviewed or not request.message.strip() or guarded(request.message):
        raise ValueError("Revise a mensagem antes de abrir o canal.")
    saved = SDRProfile.model_validate(profile)
    if request.channel == "whatsapp" and saved.whatsapp_permission and saved.whatsapp:
        return "https://wa.me/" + saved.whatsapp + "?text=" + quote(request.message, safe="")
    if request.channel == "instagram" and saved.instagram_permission and saved.instagram:
        return "https://www.instagram.com/" + saved.instagram + "/"
    raise ValueError("Canal sem número/perfil e autorização confirmados.")
