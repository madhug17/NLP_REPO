import re
import unittest

from src.ingestion import clean_text, split_clauses
from src.labels import RISK_CATEGORIES
from src.pipeline import Auditor
from src.report import to_html, to_json
from src.samples import DEMO_TRAP_PACK, LOAN_APP_POLICY


class PipelineTests(unittest.TestCase):
    def test_clean_text_removes_page_numbers_and_wrapped_lines(self):
        raw = "Page 1\nThis is a bro-\nken line.\n\nSection 1.1 We may act."
        cleaned = clean_text(raw)
        self.assertNotIn("Page 1", cleaned)
        self.assertIn("broken line", cleaned)

    def test_page_markers_are_assigned_to_clauses(self):
        raw = (
            "[[PAGE 1]]\n1.1 We may terminate the agreement without prior notice.\n"
            "[[PAGE 2]]\n2.1 We reserve the right to change these terms at any time."
        )
        clauses = split_clauses(raw)
        self.assertEqual([clause.page for clause in clauses], [1, 2])

    def test_split_clauses_finds_numbered_sections(self):
        clauses = split_clauses(LOAN_APP_POLICY)
        self.assertGreater(len(clauses), 10)
        self.assertTrue(any(clause.section.startswith("6.") for clause in clauses))

    def test_rule_engine_flags_high_risk_phrases(self):
        audit = Auditor(engine="rules").audit_text(LOAN_APP_POLICY, "loan app")
        flagged = [result for result in audit.results if result.flagged]
        self.assertTrue(flagged)
        self.assertTrue(any(result.category == "unilateral_termination" for result in flagged))
        self.assertTrue(any(result.category == "forced_arbitration" for result in flagged))
        self.assertTrue(all(result.risk_score >= 30 for result in flagged))
        self.assertTrue(
            all(len(re.split(r"(?<=[.!?])\s+", result.explanation)) == 2 for result in flagged)
        )

    def test_all_trap_demo_covers_every_risk_category(self):
        audit = Auditor(engine="rules").audit_text(DEMO_TRAP_PACK, "all-trap demo")
        found = {result.category for result in audit.flagged}
        self.assertTrue(set(RISK_CATEGORIES).issubset(found))

    def test_broad_mode_flags_review_terms(self):
        clause = "15. Irrevocable: This Trust is declared irrevocable."
        strict = Auditor(engine="rules").audit_text(clause)
        broad = Auditor(engine="rules", broad=True).audit_text(clause)
        self.assertEqual(strict.flagged, [])
        self.assertEqual(broad.flagged[0].category, "data_ownership")

    def test_safe_clause_is_not_flagged(self):
        audit = Auditor(engine="rules").audit_text("7.1 We welcome suggestions and feedback about the service.")
        self.assertEqual(audit.results[0].category, "safe")
        self.assertEqual(len(audit.flagged), 0)

    def test_reports_contain_escaped_content(self):
        audit = Auditor(engine="rules").audit_text("<script>At our sole discretion we may terminate.</script>")
        payload = to_json(audit).decode("utf-8")
        report = to_html(audit).decode("utf-8")
        self.assertIn("safety_score", payload)
        self.assertNotIn("<script>", report)
        self.assertIn("&lt;script&gt;", report)

    def test_reports_include_page_labels_and_extraction_notes(self):
        raw = "[[PAGE 2]]\n4. At our sole discretion we may terminate your access."
        audit = Auditor(engine="rules").audit_text(raw, "paged document", "OCR was used for at least one page.")
        payload = to_json(audit).decode("utf-8")
        report = to_html(audit).decode("utf-8")
        self.assertIn("p.2", report)
        self.assertIn("OCR was used for at least one page.", report)
        self.assertIn("OCR was used for at least one page.", payload)


if __name__ == "__main__":
    unittest.main()
