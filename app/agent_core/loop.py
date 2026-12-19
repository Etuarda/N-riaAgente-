"""Bounded model → tool → observation → model loop; no side effects."""

from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Callable
import json
import logging
from pydantic import ValidationError
from .contracts import Decision, ToolTrace, InferenceTrace
from .provider import request_action
from .tools import Tool

LOGGER = logging.getLogger("noria.agent")


class UnsafeToolContent(ValueError):
    """Tool response was identified as an instruction injection."""


MAX_STEPS = 5
DEADLINE_SECONDS = 65


@dataclass
class LoopResult:
    decision: Decision | None = None
    status: str = "max_steps"
    tools: list[ToolTrace] = field(default_factory=list)
    inference: list[InferenceTrace] = field(default_factory=list)
    observations: dict[str, list[dict[str, Any]]] = field(default_factory=dict)

    def telemetry(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "max_steps": MAX_STEPS,
            "calls": [x.model_dump() for x in self.tools],
            "inference": [x.model_dump() for x in self.inference],
            "api_cost_brl": 0,
            "local_compute_cost_brl": None,
        }


def run_loop(
    config: tuple[str, str],
    context: dict[str, Any],
    tools: dict[str, Tool],
    guarded: Callable[[str], bool],
    request: Callable = request_action,
) -> LoopResult:
    """A model chooses each action, receives only validated projections, and stops at a bounded limit."""
    result = LoopResult()
    deadline = monotonic() + DEADLINE_SECONDS
    for step in range(1, MAX_STEPS + 1):
        remaining = deadline - monotonic()
        if remaining <= 1:
            result.status = "deadline"
            break
        action, inference = request(
            *config,
            {
                **context,
                "tools": [
                    t.specification()
                    for name, t in tools.items()
                    if name not in result.observations
                ],
                "observations": result.observations,
                "remaining_steps": MAX_STEPS - step + 1,
            },
            step,
            min(20.0, remaining),
        )
        result.inference.append(inference)
        if action is None:
            result.status = inference.status
            break
        if action.action == "stop":
            result.status = (
                "model_stopped"
                if not action.arguments and action.decision is None
                else "rejected_output"
            )
            break
        if action.action == "finish":
            dec = action.decision
            allowed = {x["id"] for x in result.observations.get("get_catalog", [])}
            cited = {x["id"] for x in result.observations.get("retrieve_knowledge", [])}
            if (
                action.arguments
                or not dec
                or set(result.observations) != set(tools)
                or not set(dec.service_ids) <= allowed
                or not set(dec.knowledge_ids) <= cited
                or len(set(dec.service_ids)) != len(dec.service_ids)
                or len(set(dec.knowledge_ids)) != len(dec.knowledge_ids)
            ):
                result.status = "rejected_output"
            else:
                result.status = "llm_validated"
                result.decision = dec
            break
        name = action.action
        start = monotonic()
        status = "ok"
        items: list[dict[str, Any]] = []
        args: dict[str, str] = {}
        try:
            if name not in tools or name in result.observations or action.decision is not None:
                raise ValueError("invalid action")
            tool = tools[name]
            parsed = tool.parameters.model_validate(action.arguments)
            args = parsed.model_dump()
            items = tool.execute(parsed)
            # Tool output is untrusted data. Reject suspicious corpus content before reinjecting it.
            if guarded(json.dumps(items, ensure_ascii=False)):
                raise UnsafeToolContent("unsafe tool content")
            result.observations[name] = items
        except UnsafeToolContent:
            status = "rejected"
            result.status = "unsafe_tool_content"
        except (ValidationError, ValueError, KeyError, TypeError):
            status = "rejected"
            result.status = "tool_rejected"
        except Exception:
            # Never include the exception or file/record content in telemetry or the prompt.
            status = "error"
            result.status = "tool_error"
        trace = ToolTrace(
            tool=name,
            arguments=args,
            status=status,
            duration_ms=round((monotonic() - start) * 1000),
            result_count=len(items) if status == "ok" else 0,
        )
        result.tools.append(trace)
        LOGGER.info(
            "tool_action=%s status=%s duration_ms=%d result_count=%d",
            trace.tool,
            trace.status,
            trace.duration_ms,
            trace.result_count,
        )
        if status != "ok":
            break
    return result
