"""HTTP request contracts for the FastAPI boundary."""

from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from .config import MAX_UPLOAD


class CSVInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=MAX_UPLOAD)


class ImportInput(CSVInput):
    name: str = Field(min_length=1, max_length=120)
    source: str = Field(default="Arquivo CSV fornecido pelo operador", max_length=300)
    mapping: dict[str, str | None] = Field(default_factory=dict)


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: float | None = Field(default=None, ge=0, le=1)
    evidence: str = Field(default="", max_length=400)


class DiagnoseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(default="", max_length=800)
    observations: dict[str, Observation] = Field(default_factory=dict)
    llm_consent: bool = False


class LeadInput(BaseModel):
    stage: Literal[
        "novo",
        "pesquisa",
        "qualificado",
        "contatado",
        "reuniao",
        "proposta",
        "ganho",
        "perdido",
        "nao_contatar",
    ]
    note: str = Field(min_length=1, max_length=1000)


class AskInput(BaseModel):
    query: str = Field(min_length=1, max_length=600)
    mode: Literal["auto", "summary", "search", "profile"] = "auto"
    column: str | None = None


class WebInput(BaseModel):
    query: str = Field(min_length=3, max_length=300)
    consent: bool
