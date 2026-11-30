import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "audit_anchors.py"
SPEC = importlib.util.spec_from_file_location("audit_anchors", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class AnchorAuditTests(unittest.TestCase):
    def run_case(self, source, notes, extra=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.txt").write_text(source, encoding="utf-8")
            for name, value in (extra or {}).items():
                (root / name).write_text(value, encoding="utf-8")
            note_path = root / "notes.json"
            note_path.write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
            return MOD.audit(note_path, root)

    @staticmethod
    def base(statement="发芽率在 20 °C 时为 72 %。", quote=None):
        quote = quote or statement
        return {
            "claims": [{"claim_id": "c1", "statement": statement, "evidence_ids": ["e1"]}],
            "evidence_ledger": [{"evidence_id": "e1", "source_file": "source.txt", "pdf_page": 1, "locator": {"occurrence": 1}, "quote": quote, "supports": [{"type": "claim", "id": "c1"}]}],
            "run_status": {"status": "success"}
        }

    def test_boolean_page_is_not_a_real_page(self):
        notes = self.base()
        notes["evidence_ledger"][0]["pdf_page"] = True
        result = self.run_case(notes["claims"][0]["statement"], notes)
        self.assertIn("PAGE_OUT_OF_RANGE", {item["code"] for item in result["findings"]})

    def test_numeric_claim_needs_at_least_one_source(self):
        notes = self.base()
        notes["claims"].append({"claim_id": "unbound", "statement": "漂移为 4 nm。", "evidence_ids": []})
        result = self.run_case(notes["claims"][0]["statement"], notes)
        self.assertIn("UNBOUND_NUMERIC_RECORD", {item["code"] for item in result["findings"]})

    def test_empty_evidence_fails(self):
        report = self.run_case("text", {"evidence_ledger": []})
        self.assertFalse(report["ok"])
        self.assertIn("EMPTY_EVIDENCE_LEDGER", {x["code"] for x in report["findings"]})

    def test_cross_page_quote_rejected(self):
        notes = self.base(statement="alpha beta", quote="alpha beta")
        report = self.run_case("alpha\f beta", notes)
        self.assertIn("CROSS_PAGE_QUOTE", {x["code"] for x in report["findings"]})

    def test_repeated_quote_needs_machine_checkable_disambiguation(self):
        notes = self.base()
        notes["evidence_ledger"][0]["locator"] = "第二段"
        report = self.run_case("发芽率在 20 °C 时为 72 %。\n发芽率在 20 °C 时为 72 %。", notes)
        self.assertFalse(report["ok"])
        self.assertIn("AMBIGUOUS_REPEATED_QUOTE", {x["code"] for x in report["findings"]})

    def test_multi_evidence_quantity_union(self):
        notes = {
            "claims": [{"claim_id": "c1", "statement": "A 为 2.0 mg，B 为 3.0 mg。", "evidence_ids": ["e1", "e2"]}],
            "evidence_ledger": [
                {"evidence_id": "e1", "source_file": "source.txt", "pdf_page": 1, "quote": "A 为 2.0 mg。", "supports": []},
                {"evidence_id": "e2", "source_file": "source.txt", "pdf_page": 1, "quote": "B 为 3.0 mg。", "supports": []}
            ]
        }
        report = self.run_case("A 为 2.0 mg。B 为 3.0 mg。", notes)
        self.assertNotIn("QUANTITY_NOT_IN_LINKED_EVIDENCE", {x["code"] for x in report["findings"]})

    def test_dangling_section_and_knowledge_references(self):
        notes = self.base()
        notes["sections"] = [{"section_id": "s1", "anchors": ["missing"]}]
        notes["knowledge_entries"] = [{"entry_id": "k1", "statement": "条目", "evidence_ids": ["missing2"]}]
        report = self.run_case(notes["claims"][0]["statement"], notes)
        dangling = [x for x in report["findings"] if x["code"] == "DANGLING_EVIDENCE_REFERENCE"]
        self.assertEqual({x["record_type"] for x in dangling}, {"section", "knowledge"})

    def test_si_quantity_warning_is_scoped_to_record(self):
        notes = self.base(statement="浓度为 5 × 10−3 mol L−1。", quote="浓度为 4 × 10−3 mol L−1。")
        report = self.run_case("浓度为 4 × 10−3 mol L−1。", notes)
        warning = next(x for x in report["findings"] if x["code"] == "QUANTITY_NOT_IN_LINKED_EVIDENCE")
        self.assertEqual(warning["record_id"], "c1")

    def test_path_escape_rejected(self):
        notes = self.base()
        notes["evidence_ledger"][0]["source_file"] = "../outside.txt"
        report = self.run_case("unused", notes)
        self.assertIn("SOURCE_OUTSIDE_ROOT", {x["code"] for x in report["findings"]})


if __name__ == "__main__":
    unittest.main()
