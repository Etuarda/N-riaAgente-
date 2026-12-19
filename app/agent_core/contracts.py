"""Typed and bounded contracts for read-only agent tools."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

ToolName = Literal["lookup_evidence", "retrieve_knowledge", "get_catalog"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EmptyArgs(StrictModel):
    pass


class RetrievalArgs(StrictModel):
    variant: Literal["original", "decomposed"] = "original"


class Decision(StrictModel):
    service_ids: list[str] = Field(min_length=1, max_length=3)
    knowledge_ids: list[str] = Field(min_length=1, max_length=5)
    next_action: Literal["DISCOVERY", "REVIEW"]


class AgentAction(StrictModel):
    action: Literal["lookup_evidence", "retrieve_knowledge", "get_catalog", "finish", "stop"]
    arguments: dict[str, str] = Field(default_factory=dict)
    decision: Decision | None = None


class FinalAction(Decision):
    action: Literal["finish", "stop"]


class ToolTrace(StrictModel):
    tool: str
    arguments: dict[str, str]
    status: Literal["ok", "error", "rejected"]
    duration_ms: int
    result_count: int = 0


class InferenceTrace(StrictModel):
    step: int
    status: str
    duration_ms: int
    prompt_tokens: int | None = None
    output_tokens: int | None = None
