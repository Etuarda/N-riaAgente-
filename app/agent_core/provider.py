"""Local Ollama transport with strict schema, deadlines, and no proxy."""

from pathlib import Path
from time import monotonic
from typing import Any
import json
import httpx
from pydantic import ValidationError
from .contracts import AgentAction, Decision, FinalAction, InferenceTrace

PROMPT = (Path(__file__).parent / "prompts" / "action_v1.txt").read_text(encoding="utf-8")


def request_action(
    url: str, model: str, context: dict[str, Any], step: int, timeout: float
) -> tuple[AgentAction | None, InferenceTrace]:
    started = monotonic()
    status = "provider_unavailable"
    action = None
    data: dict[str, Any] = {}
    # Restrict the structured action schema to remaining tools; still revalidate in the loop.
    remaining = [tool["name"] for tool in context.get("tools", [])]
    prompt = PROMPT
    if remaining:
        schema = AgentAction.model_json_schema()
        schema["properties"]["action"]["enum"] = remaining + ["stop"]
    else:
        observed = context.get("observations", {})
        ids = [x["id"] for x in observed.get("get_catalog", [])]
        knowledge_ids = [x["id"] for x in observed.get("retrieve_knowledge", [])]
        if not ids or not knowledge_ids:
            return AgentAction(action="stop"), InferenceTrace(
                step=step, status="insufficient_context", duration_ms=0
            )
        schema = FinalAction.model_json_schema()
        schema["properties"]["service_ids"]["items"]["enum"] = ids
        schema["properties"]["knowledge_ids"]["items"]["enum"] = knowledge_ids
        prompt = (Path(__file__).parent / "prompts" / "finish_v1.txt").read_text(encoding="utf-8")
    try:
        with httpx.Client(trust_env=False, timeout=httpx.Timeout(timeout)) as client:
            response = client.post(
                url + "/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "format": schema,
                    "options": {"temperature": 0, "num_predict": 256, "num_ctx": 4096},
                    "messages": [
                        {"role": "system", "content": prompt},
                        {
                            "role": "user",
                            "content": json.dumps(context, ensure_ascii=False),
                        },
                    ],
                },
            )
            response.raise_for_status()
        data = response.json()
        if remaining:
            action = AgentAction.model_validate_json(data["message"]["content"])
        else:
            final = FinalAction.model_validate_json(data["message"]["content"])
            action = AgentAction(
                action=final.action,
                decision=Decision.model_validate(final.model_dump(exclude={"action"}))
                if final.action == "finish"
                else None,
            )
        status = "ok"
    except (KeyError, TypeError, ValueError, ValidationError):
        status = "rejected_output"
    except httpx.HTTPError:
        pass

    def count(key: str) -> int | None:
        value = data.get(key) if isinstance(data, dict) else None
        return value if isinstance(value, int) and value >= 0 else None

    return action, InferenceTrace(
        step=step,
        status=status,
        duration_ms=round((monotonic() - started) * 1000),
        prompt_tokens=count("prompt_eval_count"),
        output_tokens=count("eval_count"),
    )
