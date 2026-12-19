"""Read-only tools with explicit allowlists and sanitized outputs."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from .contracts import EmptyArgs, RetrievalArgs


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: type
    execute: Callable[[Any], list[dict[str, Any]]]

    def specification(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters.model_json_schema(),
        }


def registry(record: dict, question: str, catalog: list[dict], search: Callable) -> dict[str, Tool]:
    """Bind tools to an already authorized record; never accept a dataset or row ID from the LLM."""

    def evidence(_: EmptyArgs) -> list[dict[str, Any]]:
        ev = record.get("evidence") or {}
        status = ev.get("website_status")
        allowed = {
            "verified_cnpj",
            "corroborated_address",
            "candidate_brand",
            "not_confirmed",
        }
        return [
            {"id": "DB-01", "available": True},
            {
                "id": "WEB-01",
                "status": status if status in allowed else "not_researched",
                "available": bool(ev),
            },
        ]

    def knowledge(args: RetrievalArgs) -> list[dict[str, Any]]:
        q = question or "qualificação descoberta prospecção diagnóstico evidência"
        if args.variant == "decomposed":
            cards = search(q, 5, strategy="decomposed")
        else:
            cards = search(q, 5)
        return [
            {"id": c["chunk_id"], "principle": c["principle"], "title": c["title"]} for c in cards
        ]

    def services(_: EmptyArgs) -> list[dict[str, Any]]:
        return [{"id": c["id"], "name": c["name"], "problem": c["problem"]} for c in catalog]

    return {
        tool.name: tool
        for tool in (
            Tool(
                "lookup_evidence",
                "Verifica se evidência existe, sem conteúdo bruto ou URL.",
                EmptyArgs,
                evidence,
            ),
            Tool(
                "retrieve_knowledge",
                "Recupera conhecimento do corpus original aprovado.",
                RetrievalArgs,
                knowledge,
            ),
            Tool(
                "get_catalog",
                "Lista somente serviços permitidos para o contexto.",
                EmptyArgs,
                services,
            ),
        )
    }
