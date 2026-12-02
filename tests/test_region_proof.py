import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "audit_anchors.py"
SPEC = importlib.util.spec_from_file_location("audit_regions", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class RegionProofTests(unittest.TestCase):
    SOURCE = ("Methods. Ceramic A was tested at 2 kHz; conditions continue on page 2.\n"
              "The body cross-reference says ceramic B reached 8.0 dB and suggests scattering.\n"
              "Figure 1. Acoustic loss of panels\nunder dry loading. (a) Ceramic A reached 8.0 dB; "
              "the caption attributes this to damping. (b) Ceramic B reached 6.0 dB.\n"
              "Discussion. The layouts are compared in ordinary prose.\f"
              "Conditions: 23 °C and 40 % RH.\nFigure 2. Repeat test. (a) Ceramic A reached 7.9 dB.\n"
              "Conclusion. Repeatability was limited.")

    def audit(self, quote, proof=None):
        notes = {"claims": [{"claim_id": "c", "statement": quote, "evidence_ids": ["e"]}],
                 "evidence_ledger": [{"evidence_id": "e", "source_file": "paper.txt", "pdf_page": 1,
                                      "quote": quote, "supports": [{"type": "claim", "id": "c"}]}]}
        if proof is not None:
            notes["evidence_ledger"][0]["region_proof"] = proof
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "paper.txt").write_text(self.SOURCE, encoding="utf-8")
            (root / "notes.json").write_text(json.dumps(notes), encoding="utf-8")
            return MOD.audit(root / "notes.json", root)

    @staticmethod
    def figure_proof():
        return {"kind": "figure", "figure_label": "Figure 1", "panel_label": "(a)",
                "start_quote": "Figure 1. Acoustic loss of panels\nunder dry loading. (a)",
                "end_quote": "Discussion. The layouts are compared in ordinary prose."}

    def test_multiline_caption_and_panel_pass(self):
        self.assertTrue(self.audit("Ceramic A reached 8.0 dB", self.figure_proof())["ok"])

    def test_same_page_body_quote_fails_figure_scope(self):
        report = self.audit("ceramic B reached 8.0 dB", self.figure_proof())
        self.assertFalse(report["ok"])
        self.assertIn("QUOTE_NOT_IN_REGION", {x["code"] for x in report["findings"]})

    def test_unscoped_old_ledger_still_passes(self):
        self.assertTrue(self.audit("ceramic B reached 8.0 dB")["ok"])

    def test_duplicate_boundary_cannot_verify(self):
        proof = self.figure_proof()
        proof["end_quote"] = "8.0 dB"
        self.assertIn("UNCERTAIN_REGION_BOUNDARY",
                      {x["code"] for x in self.audit("Ceramic A reached 8.0 dB", proof)["findings"]})

    def test_body_region_control(self):
        proof = {"kind": "body", "start_quote": "Methods.", "end_quote": "suggests scattering."}
        self.assertTrue(self.audit("ceramic B reached 8.0 dB", proof)["ok"])

    def test_region_proof_requires_physical_page(self):
        proof = self.figure_proof()
        notes_quote = "Ceramic A reached 8.0 dB"
        notes = {"claims": [{"claim_id": "c", "statement": notes_quote, "evidence_ids": ["e"]}],
                 "evidence_ledger": [{"evidence_id": "e", "source_file": "paper.txt", "quote": notes_quote,
                                      "region_proof": proof, "supports": [{"type": "claim", "id": "c"}]}]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "paper.txt").write_text(self.SOURCE, encoding="utf-8")
            (root / "notes.json").write_text(json.dumps(notes), encoding="utf-8")
            codes = {x["code"] for x in MOD.audit(root / "notes.json", root)["findings"]}
        self.assertIn("REGION_PROOF_REQUIRES_SINGLE_PAGE", codes)

    def test_active_panel_not_earlier_panel(self):
        report = self.audit("Ceramic B reached 6.0 dB", self.figure_proof())
        self.assertIn("PANEL_NOT_ACTIVE_AT_QUOTE", {x["code"] for x in report["findings"]})

    def test_inline_see_figure_is_not_caption_boundary(self):
        source = "For context see Figure 10. Value was 5.0 dB.\nFigure 1. Real caption. (a) Value was 4.0 dB."
        proof = {"kind": "figure", "figure_label": "Figure 10", "panel_label": "",
                 "start_quote": "For context see Figure 10.", "end_quote": "Value was 5.0 dB."}
        self.assertIn("FIGURE_LABEL_NOT_AT_BOUNDARY",
                      {x["code"] for x in self.run_source(source, "Value was 5.0 dB", proof)["findings"]})

    def test_complete_figure_number_not_substring(self):
        source = "Figure 10. Large panel. (a) Value was 5.0 dB.\nDiscussion. Done."
        proof = {"kind": "figure", "figure_label": "Fig 1", "panel_label": "(a)",
                 "start_quote": "Figure 10. Large panel.", "end_quote": "Discussion. Done."}
        self.assertIn("FIGURE_LABEL_NOT_AT_BOUNDARY",
                      {x["code"] for x in self.run_source(source, "Value was 5.0 dB", proof)["findings"]})

    def test_body_scope_rejects_intervening_caption(self):
        proof = {"kind": "body", "start_quote": "Methods.",
                 "end_quote": "Discussion. The layouts are compared in ordinary prose."}
        report = self.audit("Ceramic A reached 8.0 dB", proof)
        self.assertIn("BODY_QUOTE_INSIDE_FIGURE", {x["code"] for x in report["findings"]})

    def test_body_scope_accepts_ordinary_prose(self):
        proof = {"kind": "body", "start_quote": "Methods.", "end_quote": "suggests scattering."}
        self.assertTrue(self.audit("ceramic B reached 8.0 dB", proof)["ok"])

    def run_source(self, source, quote, proof):
        notes = {"claims": [{"claim_id": "c", "statement": quote, "evidence_ids": ["e"]}],
                 "evidence_ledger": [{"evidence_id": "e", "source_file": "paper.txt", "pdf_page": 1,
                                      "quote": quote, "region_proof": proof,
                                      "supports": [{"type": "claim", "id": "c"}]}]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "paper.txt").write_text(source, encoding="utf-8")
            (root / "notes.json").write_text(json.dumps(notes), encoding="utf-8")
            return MOD.audit(root / "notes.json", root)


if __name__ == "__main__":
    unittest.main()
