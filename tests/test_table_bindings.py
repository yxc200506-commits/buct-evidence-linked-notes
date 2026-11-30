"""Contract and regression cases for the physical-row/column checker."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from check_table_bindings import audit

HEAD = "Sample\tCondition\tRate\tCapacity"
TABLE = "\n".join((HEAD, "A\tdry\t4 mV\t≈ 8 mV", "B\twet\t≈ 8 mV\t≈ 8 mV", "B\tdry\t4 mV\t−2 mV"))


def binding(**changes):
    row = {"claim_id": "C1", "page": 1, "header_line": 1, "row_line": 2,
           "object": {"column": "Sample", "value": "A"},
           "condition": {"column": "Condition", "value": "dry"},
           "result": {"column": "Capacity", "value": "≈ 8 mV"}}
    row.update(changes)
    return row


def run(source=TABLE, **changes):
    manifest = {"source_file": "table.txt", "bindings": [binding(**changes)]}
    return audit(source, manifest, "table.txt")["checks"][0]


class BindingTests(unittest.TestCase):
    def test_tsv_exact_row(self):
        out = run()
        self.assertEqual(out['status'], 'verified')
        self.assertEqual(out['cells']['result']['column_number'], 4)

    def test_markdown_and_physical_page(self):
        text = 'intro\fTable 2\n| Sample | Condition | Capacity |\n| :--- | --- | ---: |\n| A | dry | ≈ 8 mV |\f'
        self.assertEqual(run(text, page=2, header_line=2, row_line=4)['status'], 'verified')

    def test_adjacent_row_with_identical_result(self):
        out = run(row_line=3)
        self.assertEqual(out['status'], 'mismatch')
        self.assertEqual(out['mismatched_roles'], ['object', 'condition'])

    def test_cross_row_condition_with_same_object(self):
        out = run(row_line=3, object={'column':'Sample','value':'B'})
        self.assertEqual(out['mismatched_roles'], ['condition'])

    def test_adjacent_column_has_expected_value(self):
        out = run(result={'column':'Rate', 'value':'≈ 8 mV'})
        self.assertEqual(out['mismatched_roles'], ['result'])

    def test_wrong_sample_and_column_rejected_despite_value_elsewhere(self):
        out = run(object={'column':'Sample','value':'B'},
                  result={'column':'Rate','value':'≈ 8 mV'})
        self.assertEqual(out['status'], 'mismatch')
        self.assertEqual(out['mismatched_roles'], ['object', 'result'])

    def test_equality_is_not_approximation(self):
        self.assertEqual(run(result={'column':'Capacity','value':'= 8 mV'})['mismatched_roles'], ['result'])

    def test_inequality_direction_and_inclusivity(self):
        for expected in ('< 8 mV', '≥ 8 mV'):
            with self.subTest(expected=expected):
                self.assertEqual(run(TABLE.replace('≈', '≤'), result={'column':'Capacity','value':expected})['status'], 'mismatch')

    def test_sign_matters(self):
        out = run(row_line=4, object={'column':'Sample','value':'B'}, result={'column':'Capacity','value':'+2 mV'})
        self.assertEqual(out['mismatched_roles'], ['result'])

    def test_unit_and_exponent_matter(self):
        for expected in ('≈ 8 V','≈ 8 mV⁻¹','≈ 8'):
            with self.subTest(expected=expected):
                self.assertEqual(run(result={'column':'Capacity','value':expected})['status'], 'mismatch')

    def test_scanned_or_space_only_layout(self):
        self.assertEqual(run(TABLE.replace('\t', '    '))['status'], 'review')

    def test_merged_cell_requires_review(self):
        self.assertEqual(run(TABLE.replace('A\tdry','A\t'))['reason'], 'empty_cell')

    def test_inherited_condition_requires_review(self):
        self.assertEqual(run(TABLE.replace('A\tdry', 'A\t〃'), condition={'column':'Condition','value':'〃'})['status'], 'review')

    def test_unit_in_column_header_is_part_of_metric(self):
        source = TABLE.replace('Rate\tCapacity', 'Rate\tCapacity (mV)')
        self.assertEqual(run(source, result={'column':'Capacity (V)','value':'≈ 8 mV'})['status'], 'review')

    def test_duplicate_header_requires_review(self):
        self.assertEqual(run(TABLE.replace('Rate\tCapacity', 'Capacity\tCapacity'))['reason'], 'unresolved_header')

    def test_missing_column_requires_review(self):
        self.assertEqual(run(result={'column':'Velocity','value':'≈ 8 mV'})['reason'], 'column_unresolved')

    def test_interrupted_table_requires_review(self):
        self.assertEqual(run(TABLE.replace('\nA\t','\n\nA\t'),row_line=3)['status'], 'review')

    def test_wrong_page_does_not_search_elsewhere(self):
        self.assertEqual(run('intro\f'+TABLE)['status'], 'review')

    def test_missing_page_or_line(self):
        self.assertEqual(run(page=2)['reason'], 'page_out_of_range')
        self.assertEqual(run(row_line=8)['reason'], 'line_out_of_range')

    def test_invalid_bindings_refused(self):
        for invalid in (binding(page=True), binding(header_line=2), binding(claim_id=''),
                        binding(result={'column':'Sample','value':'8'})):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                audit(TABLE, {'source_file':'table.txt','bindings':[invalid]}, 'table.txt')

    def test_wrong_source_refused(self):
        with self.assertRaises(ValueError):
            audit(TABLE, {'source_file':'other.txt','bindings':[binding()]}, 'table.txt')

    def test_duplicate_claim_id_refused(self):
        with self.assertRaises(ValueError):
            audit(TABLE, {'source_file':'table.txt','bindings':[binding(),binding()]}, 'table.txt')

    def test_no_binding_or_source_refused(self):
        for text, rows in ((TABLE, []), (' ', [binding()])):
            with self.subTest(text=text), self.assertRaises(ValueError):
                audit(text, {'source_file':'table.txt','bindings':rows}, 'table.txt')

    def test_review_rolls_up_to_partial(self):
        out = audit(TABLE, {'source_file':'table.txt','bindings':[binding(page=2)]}, 'table.txt')
        self.assertEqual(out['status'],'partial')

    def test_cli_reports_input_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = str(Path(folder) / 'missing.tsv')
            result = subprocess.run([sys.executable, str(BASE/'scripts'/'check_table_bindings.py'), '--source',missing,
                                     '--claims',missing], capture_output=True, text=True)
        self.assertEqual(result.returncode,2)
        self.assertEqual(json.loads(result.stderr)['status'],'invalid_input')

    def test_bundled_example_via_cli(self):
        result = subprocess.run([sys.executable, str(BASE/'scripts'/'check_table_bindings.py'),
                                 '--source',str(BASE/'examples'/'table-binding-source.txt'),
                                 '--claims',str(BASE/'examples'/'table-binding-claims.json')], capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'],'verified')


if __name__ == '__main__':
    unittest.main()
