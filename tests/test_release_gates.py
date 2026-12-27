"""Synthetic checks for explicit human-review and private evaluation tooling."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.governance import approved_ids
from scripts.evaluate_private_conversations import evaluation, private_output
from scripts.review_corpus import FIELDS, RUBRIC, export, validate


class ReleaseGateTests(unittest.TestCase):
    def test_review_export_and_stale_decision(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            review = root / "review.csv"
            export(review)
            candidate, counts = validate(review, "Pessoa revisora fixture")
            self.assertEqual(counts["pendente"], 129)
            self.assertEqual(candidate["collections"], {})
            with review.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f, delimiter=";"))
            rows[0]["decisao"] = "aprovar"

            def save():
                with review.open("w", encoding="utf-8-sig", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=FIELDS, delimiter=";")
                    w.writeheader()
                    w.writerows(rows)

            save()
            with self.assertRaises(ValueError):
                validate(review, "Pessoa revisora fixture")
            for field in RUBRIC:
                rows[0][field] = "sim"
            save()
            candidate, counts = validate(review, "Pessoa revisora fixture")
            self.assertEqual(counts["aprovar"], 1)
            collection, card = rows[0]["colecao"], rows[0]["card_id"]
            manifest = root / "corpus_approvals.json"
            manifest.write_text(json.dumps(candidate))
            with patch("app.governance.DATA", root):
                self.assertEqual(approved_ids(collection), set())  # candidate not applied
                candidate["status"] = "approved_owner_applied"
                manifest.write_text(json.dumps(candidate))
                self.assertEqual(approved_ids(collection), {card})
                candidate["collections"][collection]["references_sha256"] = "outdated"
                manifest.write_text(json.dumps(candidate))
                self.assertEqual(approved_ids(collection), set())
            rows[0]["principio"] = "Alterado"
            save()
            with self.assertRaises(ValueError):
                validate(review, "Pessoa revisora fixture")

    def test_private_evaluation_synthetic_refusal(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            secret = "PRIVATE_FIXTURE_DO_NOT_EMIT"
            export_text = (
                "01/12/2026 09:00 - Operador Fixture: Olá\n"
                f"01/12/2026 09:01 - Cliente Fixture: {secret}\n"
                "01/12/2026 09:02 - Cliente Fixture: Não me mande mais mensagens.\n"
            )
            (directory / "conversation.txt").write_text(export_text, encoding="utf-8")
            case = {
                "authorized": True,
                "reviewed_by_human": True,
                "files": ["conversation.txt"],
                "operator": "Operador Fixture",
                "customer": "Cliente Fixture",
                "expected": {
                    "unique_messages": 3,
                    "blocked": True,
                    "draft": False,
                    "intent": "discovery",
                    "service_ids": [],
                },
            }
            report = evaluation({"schema_version": 1, "cases": [case]}, directory)
            self.assertEqual(report["evaluated_cases"], 1)
            self.assertTrue(all(x["passed"] == 1 for x in report["metrics"].values()))
            self.assertNotIn(secret, json.dumps(report))
            self.assertNotIn("Cliente Fixture", json.dumps(report))
            self.assertEqual(report["human_review_status"], "pending")
            case["authorized"] = False
            self.assertEqual(
                evaluation({"schema_version": 1, "cases": [case]}, directory)["invalid_cases"],
                1,
            )

    def test_private_output_rejects_tracked_path(self):
        from app.config import ROOT

        with self.assertRaises(ValueError):
            private_output(ROOT / "docs" / "private.json")
        self.assertEqual(
            private_output(ROOT / "instance" / "eval.json"), ROOT / "instance" / "eval.json"
        )
