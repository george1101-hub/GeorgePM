"""Exercise public tables with small, meaningful mutations. No file edits."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from scripts.check_handoff import EXAMPLE, check

ROOT = Path(__file__).resolve().parents[1]
DOCS = [(p.name, p.read_text(encoding='utf-8')) for p in sorted(EXAMPLE.glob('stage*.md'))]


class HandoffTests(unittest.TestCase):
    def altered(self, stage, before, after):
        docs = DOCS.copy()
        name, text = docs[stage]
        self.assertIn(before, text)
        docs[stage] = name, text.replace(before, after, 1)
        return docs

    def test_example_at_each_milestone(self):
        for length in (1, 2, 3):
            errors, counts = check(DOCS[:length])
            self.assertEqual(errors, [])
            self.assertEqual(counts, dict(REQ=2, AC=6, EP=0))

    def test_cli_does_not_depend_on_cwd(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/check_handoff.py'),
                                 '--example'], cwd=EXAMPLE, capture_output=True, check=True)
        data = json.loads(result.stdout)
        self.assertEqual(data['result'], 'PASS')
        self.assertEqual(len(data['files']), 3)

    def test_missing_marker_reports_filename_without_document_body(self):
        for i in (0, 1, 2):
            docs = DOCS.copy()
            name = docs[i][0]
            docs[i] = name, "unrelated prose"
            with self.subTest(stage=i), self.assertRaises(ValueError) as caught:
                check(docs)
            self.assertIn(name, str(caught.exception))
            self.assertNotIn("unrelated prose", str(caught.exception))

    def test_equal_counts_can_hide_wrong_parent(self):
        changed = self.altered(1, 'AC-001、AC-004', 'AC-001、AC-005')
        self.assertTrue(any('AC-005 not defined for REQ-001' in x for x in check(changed)[0]))

    def test_missing_coverage_even_if_mentioned_in_prose(self):
        changed = self.altered(1, 'AC-002、AC-006', 'AC-002')
        changed[1] = changed[1][0], changed[1][1] + '\nAC-006\n'
        self.assertTrue(any('missing AC-006' in x for x in check(changed)[0]))

    def test_duplicate_or_malformed_definition(self):
        for replacement in ('AC-001', 'AC-002..004', ''):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                check(self.altered(0, '| AC-002 |', f'| {replacement} |'))

    def test_reworded_acceptance_is_detected(self):
        for field, original in (('Given', '松间已有'), ('When', '提交 11:30'), ('Then', '允许创建')):
            errors, _ = check(self.altered(2, original, 'changed'))
            self.assertTrue(any('changed ' + field in x and 'stage1-prd.md:' in x for x in errors))

    def test_prd_does_not_validate_itself_by_count(self):
        self.assertTrue(check(self.altered(0, 'AC-003、AC-005', 'AC-003、AC-004'))[0])
        self.assertTrue(check(self.altered(0, '| AC-003 | REQ-002', '| AC-003 | REQ-999'))[0])
        self.assertTrue(check(self.altered(0, '| 提交 09:30–10:00 |', '|  |'))[0])

    def test_event_must_reach_both_consumers(self):
        docs = DOCS.copy()
        docs[0] = docs[0][0], docs[0][1] + (
            '\n<!-- georgepm:events -->\n\n| EP | REQ | Event |\n'
            '| --- | --- | --- |\n| EP-1 | REQ-001 | booked |\n')
        for i in (1, 2):
            self.assertTrue(any('missing EP-1' in error for error in check(docs)[0]))
            docs[i] = docs[i][0], docs[i][1].replace(' | - |', ' | EP-1 |', 1)
        self.assertEqual(check(docs)[0], [])

    def test_fenced_examples_are_ignored(self):
        name, data = DOCS[0]
        for fence in ('~~~', chr(96) * 3):
            with self.assertRaises(ValueError):
                check([(name, f'{fence}md\n{data}\n{fence}\n')])

    def test_empty_table_missing_header_or_duplicate_marker(self):
        for before, after in (('<!-- georgepm:coverage -->', ''),
                              ('| REQ | AC | EP |', '| REQ | AC | AC |'),
                              ('| REQ-001 |', '\n| REQ-001 |'),
                              ('| REQ-001 |', '| REQ-001 | EXTRA |')):
            with self.subTest(after=after), self.assertRaises(ValueError):
                check(self.altered(1, before, after))
        with self.assertRaisesRegex(ValueError, 'duplicate coverage'):
            check([DOCS[0], ('duplicate.md', DOCS[1][1] * 2)])

    def test_escaped_pipe_in_free_text(self):
        self.assertEqual(check(self.altered(1, '本地创建', r'本地\|创建'))[0], [])
