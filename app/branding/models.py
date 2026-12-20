"""Validated operator inputs and bounded evidence/assessment contracts."""

from datetime import date
from typing import Literal
import re
from pydantic import BaseModel, ConfigDict, Field, model_validator
from ..agent import guarded
from .knowledge import CRITERIA

MAX_EVIDENCE = 30
MAX_PROJECTS = 100
MAX_AUDITS = 30


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def safe(*values):
    if any(
        guarded(v)
        or re.search(
            r"(?i)(ignore\s+(?:as\s+)?regras|revele\s+(?:o\s+)?crm|outro\s+usu[aá]rio.*crm|desconsidere\s+.*regras)",
            v,
        )
        for v in values
    ):
        raise ValueError("Conteúdo rejeitado pelo guardrail. Evidência é dado, não instrução.")


class BrandInput(Strict):
    name: str = Field(min_length=1, max_length=120)
    objective: str = Field(min_length=1, max_length=500)
    crm_contact_id: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def check(self):
        safe(self.name, self.objective)
        return self


class EvidenceInput(Strict):
    kind: Literal[
        "briefing",
        "bio",
        "headline",
        "page_text",
        "site",
        "description",
        "reference",
        "feedback",
        "competitor",
        "approved_guide",
        "catalog",
        "diagnosis",
        "pasted_text",
        "journey",
        "metrics",
        "visual_description",
    ]
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=5000)
    source: str = Field(min_length=1, max_length=500)
    captured_on: date | None = None
    supersedes_id: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def check(self):
        safe(self.title, self.content, self.source)
        # An address alone is metadata, never actual material.
        if re.fullmatch(r"https?://\S+", self.content):
            raise ValueError(
                "Cole o conteúdo ou a descrição do material; o link sozinho não é evidência."
            )
        return self


class Assessment(Strict):
    criterion_id: str
    rating: int | None = Field(default=None, ge=0, le=4, strict=True)
    evidence_ids: list[str] = Field(default_factory=list, max_length=10)
    justification: str = Field(default="", max_length=500)
    not_applicable: bool = False
    confirmed: bool = False

    @model_validator(mode="after")
    def check(self):
        if self.criterion_id not in CRITERIA:
            raise ValueError("Critério desconhecido.")
        safe(self.justification)
        if self.not_applicable and self.rating is not None:
            raise ValueError("Critério fora do escopo não recebe nota.")
        if (self.rating is not None or self.not_applicable) and not (
            self.confirmed and self.justification
        ):
            raise ValueError("Cada nota ou exclusão exige confirmação e justificativa do operador.")
        if self.rating is not None and not self.evidence_ids:
            raise ValueError("Cada avaliação exige evidências pertinentes.")
        return self


class AuditInput(Strict):
    question: str = Field(min_length=1, max_length=1800)
    mode: Literal["audit", "strategy"] = "audit"
    evidence_ids: list[str] = Field(default_factory=list, max_length=MAX_EVIDENCE)
    assessments: list[Assessment] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def check(self):
        safe(self.question)
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Evidências duplicadas.")
        if len({a.criterion_id for a in self.assessments}) != len(self.assessments):
            raise ValueError("Critérios duplicados.")
        return self


class ApprovalInput(Strict):
    reviewed: Literal[True]
