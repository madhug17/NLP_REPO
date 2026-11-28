import os
import tempfile
import unittest
from pathlib import Path

import pymupdf

from src.annotated_pdf import to_annotated_pdf
from src.compare import compare_audits
from src.context import AuditContext
from src.pipeline import Auditor
from src.qa import answer_question
from src.report import to_html, to_json
from src.samples import DEMO_TRAP_PACK, HINDI_LOAN_TOS
from src import storage


class FeatureTests(unittest.TestCase):
    def test_empty_document_has_no_score(self):
        audit = Auditor(engine="rules").audit_text("", "empty")
        self.assertEqual(audit.safety_score, 0)
        self.assertEqual(audit.score_display, "N/A")
        self.assertFalse(audit.has_results)

    def test_context_changes_risk(self):
        clause = "9.1 You hereby assign all work product, code, and inventions to the company."
        relaxed = Auditor(engine="rules", context={"risk_tolerance": "relaxed"}).audit_text(clause)
        strict = Auditor(
            engine="rules",
            context={"document_type": "employment", "user_role": "employee", "risk_tolerance": "strict"},
        ).audit_text(clause)
        self.assertGreater(strict.flagged[0].risk_score, relaxed.flagged[0].risk_score)

    def test_broad_only_flags_need_review(self):
        clause = "1.1 The parties may terminate the agreement after giving notice."
        audit = Auditor(engine="rules", broad=True, context={"risk_tolerance": "strict"}).audit_text(clause)
        self.assertTrue(audit.flagged)
        self.assertTrue(all(result.needs_review for result in audit.flagged))

    def test_redlines_and_citations_are_attached(self):
        audit = Auditor(engine="rules").audit_text(DEMO_TRAP_PACK, "all-trap")
        self.assertTrue(all(result.redline for result in audit.flagged))
        self.assertTrue(all(result.citations for result in audit.flagged))
        report = to_html(audit).decode("utf-8")
        self.assertIn("Suggested rewrite", report)
        self.assertIn("Verify before relying", report)

    def test_integrity_is_in_json_report(self):
        audit = Auditor(engine="rules").audit_text("1.1 We may terminate without prior notice.")
        payload = to_json(audit).decode("utf-8")
        self.assertIn("integrity_sha256", payload)
        self.assertIn("needs_review_count", payload)

    def test_question_answer_cites_clause(self):
        audit = Auditor(engine="rules").audit_text(DEMO_TRAP_PACK, "all-trap")
        answer = answer_question(audit, "Where can they terminate without notice?")
        self.assertTrue(answer.evidence)
        self.assertTrue(any(item.category == "unilateral_termination" for item in answer.evidence))

    def test_compare_identifies_added_flags(self):
        old = Auditor(engine="rules").audit_text("1.1 We will send a receipt after payment.")
        new = Auditor(engine="rules").audit_text(
            "1.1 We may terminate your account at our sole discretion without prior notice."
        )
        comparison = compare_audits(old, new)
        self.assertEqual(len(comparison.added_flags), 1)
        self.assertEqual(len(comparison.removed_flags), 0)

    def test_annotated_pdf_contains_pdf_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.pdf"
            document = pymupdf.open()
            page = document.new_page()
            page.insert_text((72, 72), "We may terminate without prior notice.")
            document.save(path)
            document.close()
            data = path.read_bytes()
            from src.ingestion import read_source_detailed

            text, _ = read_source_detailed(data, "sample.pdf")
            audit = Auditor(engine="rules").audit_text(text, "sample.pdf", source_kind="file")
            output = to_annotated_pdf(audit, data)
            self.assertTrue(output.startswith(b"%PDF"))
            self.assertGreater(len(output), 1000)

    def test_feedback_storage_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            os.environ["CLAUSELENS_DB"] = str(Path(directory) / "test.db")
            try:
                storage.init_db()
                audit = Auditor(engine="rules").audit_text("1.1 We may terminate without prior notice.")
                result = audit.flagged[0]
                storage.add_review(audit, result, "accept", "confirmed")
                rows = storage.list_reviews()
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["decision"], "accept")
                self.assertIn("confirm", storage.export_feedback_jsonl().decode("utf-8"))
                self.assertEqual(result.review_decision, "accept")
            finally:
                os.environ.pop("CLAUSELENS_DB", None)

    def test_hindi_rules_flag_local_language_terms(self):
        audit = Auditor(engine="rules", language="Hindi").audit_text(HINDI_LOAN_TOS, "hindi terms")
        self.assertTrue(audit.flagged)
        self.assertTrue(any("मध्यस्थता" in result.clause.text for result in audit.flagged))

    def test_context_defaults_are_hashable(self):
        context = AuditContext()
        self.assertEqual(len({context, AuditContext()}), 1)


if __name__ == "__main__":
    unittest.main()
