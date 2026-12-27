"""Human corpus review: export cards, validate decisions, produce a candidate manifest.

The command never modifies the tracked approval manifest; applying a candidate is a separate,
explicit owner decision. Review evidence remains private, outside Git.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from app.collections import COLLECTIONS, corpus_path, reference_path
from app.governance import inventory

RUBRIC = ("fonte_conferida", "escopo_correto", "seguro_e_etico", "claro_e_aplicavel")
DECISIONS = ("decisao", *RUBRIC, "observacoes")
FIELDS = (
    "colecao",
    "card_id",
    "versao",
    "corpus_sha256",
    "referencias_sha256",
    "titulo",
    "dominio",
    "estagio",
    "servico",
    "principio",
    "procedimento",
    "guardrails",
    "exemplo",
    "pergunta",
    "referencias",
    *DECISIONS,
)


def rows():
    for name in COLLECTIONS:
        info = inventory(name)
        ref_bytes = reference_path(name).read_bytes()
        refs = json.loads(ref_bytes)
        refs = refs["references"] if isinstance(refs, dict) else refs
        index = {r["reference_id"]: r for r in refs}
        ref_hash = hashlib.sha256(ref_bytes).hexdigest()
        for line in corpus_path(name).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            c = json.loads(line)
            yield {
                "colecao": name,
                "card_id": c["chunk_id"],
                "versao": c["version"],
                "corpus_sha256": info["sha256"],
                "referencias_sha256": ref_hash,
                "titulo": c["title"],
                "dominio": c["domain"],
                "estagio": c["stage"],
                "servico": c.get("service_id", ""),
                "principio": c["principle"],
                "procedimento": " | ".join(c["procedure"]),
                "guardrails": " | ".join(c.get("guardrails", [])),
                "exemplo": json.dumps(c.get("example", ""), ensure_ascii=False),
                "pergunta": c.get("question", ""),
                "referencias": " | ".join(
                    f"{r['reference_id']}: {r['author']} — {r['title']}; "
                    f"{r.get('url', '') or 'link/edição a verificar'}; {r.get('basis', '')}"
                    for r in (index[k] for k in c["reference_ids"])
                ),
                **dict.fromkeys(DECISIONS, ""),
            }


def export(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS, delimiter=";")
        writer.writeheader()
        writer.writerows(rows())


def validate(path, reviewer):
    if not reviewer.strip() or len(reviewer.strip()) > 120:
        raise ValueError("Identifique a pessoa responsável pela revisão.")
    current = {(r["colecao"], r["card_id"]): r for r in rows()}
    seen = set()
    approved = {c: [] for c in COLLECTIONS}
    counts = {"aprovar": 0, "revisar": 0, "rejeitar": 0, "pendente": 0}
    with path.open(encoding="utf-8-sig", newline="") as inp:
        reader = csv.DictReader(inp, delimiter=";")
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Estrutura da revisão alterada.")
        for row in reader:
            key = (row["colecao"], row["card_id"])
            if key in seen or key not in current:
                raise ValueError("Card desconhecido ou duplicado.")
            seen.add(key)
            # Reject edited card content, stale corpora or references, and malformed decisions.
            if any(row.get(f) != current[key][f] for f in FIELDS if f not in DECISIONS):
                raise ValueError(f"Conteúdo/versão alterado: {key[1]}. Gere nova revisão.")
            decision = (row["decisao"] or "").strip().lower() or "pendente"
            if decision not in counts:
                raise ValueError(f"Decisão inválida: {key[1]}.")
            answers = [(row[field] or "").strip().lower() for field in RUBRIC]
            if any(a not in ("", "sim", "nao", "não") for a in answers):
                raise ValueError(f"Rubrica inválida: {key[1]}.")
            if decision == "aprovar":
                if answers != ["sim"] * len(RUBRIC):
                    raise ValueError(f"Aprovação requer todos os critérios SIM: {key[1]}.")
                approved[key[0]].append(key[1])
            if decision in ("revisar", "rejeitar") and not (row["observacoes"] or "").strip():
                raise ValueError(f"Registre justificativa da decisão: {key[1]}.")
            counts[decision] += 1
    if seen != set(current):
        raise ValueError("A revisão precisa preservar todos os cards; deixe pendentes em branco.")
    stamp = datetime.now(timezone.utc).isoformat()
    manifest = {
        "schema_version": 2,
        "status": "candidate_pending_explicit_owner_application",
        "collections": {
            c: {
                "sha256": inventory(c)["sha256"],
                "references_sha256": hashlib.sha256(reference_path(c).read_bytes()).hexdigest(),
                "approved_by": reviewer.strip(),
                "approved_at": stamp,
                "card_ids": sorted(ids),
            }
            for c, ids in approved.items()
            if ids
        },
    }
    return manifest, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export")
    exp.add_argument("--output", required=True, type=Path)
    check = sub.add_parser("validate")
    check.add_argument("--review", required=True, type=Path)
    check.add_argument("--reviewer", required=True)
    check.add_argument("--candidate", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.output)
        print(f"Exportados {sum(1 for _ in rows())} cards, decisões em branco.")
    else:
        # Refuse tracked production manifest or any in-place overwrite.
        if args.candidate.resolve().name == "corpus_approvals.json":
            raise ValueError("Use um arquivo candidato distinto, fora do manifesto ativo.")
        manifest, counts = validate(args.review, args.reviewer)
        args.candidate.parent.mkdir(parents=True, exist_ok=True)
        with args.candidate.open("x", encoding="utf-8") as out:
            json.dump(manifest, out, ensure_ascii=False, indent=2)
        print(json.dumps(counts, ensure_ascii=False))
        print("Candidato criado; nenhum card promovido.")


if __name__ == "__main__":
    main()
