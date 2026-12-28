"""Exercise public tables with small, meaningful mutations. No file edits."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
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

    def run_cli(self, docs, *args, baseline=None, status=0):
        work = ROOT / '.test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as folder:
            paths = []
            for name, text in docs:
                path = Path(folder) / name
                path.write_text(text, encoding='utf-8')
                paths.append(path)
            argv = [sys.executable, '-B', str(ROOT / 'scripts/check_handoff.py'), *args]
            if baseline is not None:
                old = Path(folder) / 'previous.md'
                old.write_text(baseline, encoding='utf-8')
                argv += ['--baseline', old]
            result = subprocess.run([*argv, *paths], capture_output=True, text=True)
            self.assertEqual(result.returncode, status, (result.stderr, result.stdout))
            return json.loads(result.stdout)

    def test_acceptance_trace_finds_exact_rows_with_source_lines(self):
        data = self.run_cli(DOCS, '--trace', 'AC-004')
        trace = data['trace']
        self.assertEqual(trace['requirement'], 'REQ-001')
        self.assertEqual([r['table'] for r in trace['rows']],
                         ['requirements', 'acceptance', 'coverage', 'delivery', 'acceptance'])
        for row in trace['rows']:
            filename, line = row['at'].rsplit(':', 1)
            self.assertIn('AC-004', dict(DOCS)[filename].splitlines()[int(line) - 1])
        self.assertEqual(trace['rows'][1]['fields']['Then'], '两场相邻，允许创建')
        self.assertNotIn('AC-005', json.dumps(trace))

    def test_requirement_trace_handles_split_coverage_and_partial_input(self):
        trace = self.run_cli(DOCS[:2], '--trace', 'REQ-001')['trace']
        self.assertEqual(sum(r['table'] == 'coverage' for r in trace['rows']), 2)
        self.assertEqual(sum(r['table'] == 'acceptance' for r in trace['rows']), 4)
        self.assertNotIn('delivery', [r['table'] for r in trace['rows']])

    def test_event_trace_and_unknown_id(self):
        name, text = DOCS[0]
        text += ('\n<!-- georgepm:events -->\n| EP | REQ | Event |\n'
                 '| --- | --- | --- |\n| EP-10 | REQ-002 | cancelled |\n')
        docs = [(name, text)]
        trace = self.run_cli(docs, '--trace', 'EP-10')['trace']
        self.assertEqual([r['table'] for r in trace['rows']], ['requirements', 'events'])
        missing = self.run_cli(docs, '--trace', 'EP-1', status=1)
        self.assertIn('EP-1', ' '.join(missing['errors']))

    def test_trace_preserves_conflicting_rows_and_full_check_errors(self):
        docs = self.altered(2, '允许创建', '拒绝创建')
        data = self.run_cli(docs, '--trace', 'AC-004', status=1)
        self.assertIn('changed Then', ' '.join(data['errors']))
        self.assertIn('拒绝创建', data['trace']['rows'][-1]['fields']['Then'])
        self.assertEqual(self.run_cli(docs, '--trace', 'AC-005', status=1)['result'], 'FAIL')

    def test_baseline_exposes_synchronized_rule_change_without_printing_text(self):
        docs = [(n, t.replace('允许创建', '拒绝创建')) for n, t in DOCS]
        data = self.run_cli(docs, baseline=DOCS[0][1])
        changes = data['baseline']['changes']
        self.assertEqual(len(changes), 1)
        self.assertEqual((changes[0]['id'], changes[0]['fields']), ('AC-004', ['Then']))
        self.assertNotIn('拒绝创建', json.dumps(data, ensure_ascii=False))
        self.assertIn('previous.md:', changes[0]['before'])
        self.assertIn('stage1-prd.md:', changes[0]['after'])

    def test_baseline_tracks_additions_removals_and_ignores_link_order(self):
        old = DOCS[0][1].replace('AC-003、AC-005', 'AC-005, AC-003')
        self.assertEqual(self.run_cli(DOCS, baseline=old)['baseline']['changes'], [])
        changed = old.replace('AC-004', 'AC-099')
        changes = self.run_cli(DOCS, baseline=changed)['baseline']['changes']
        self.assertEqual({(c['id'], c['change']) for c in changes},
                         {('REQ-001', 'modified'), ('AC-099', 'removed'), ('AC-004', 'added')})

    def test_published_walkthrough_has_two_reviewable_changes(self):
        previous = (EXAMPLE / 'previous-prd.md').read_text(encoding='utf-8')
        data = self.run_cli([], '--example', '--trace', 'AC-004', baseline=previous)
        self.assertEqual({c['id']: c['fields'] for c in data['baseline']['changes']},
                         {'REQ-001': ['需求'], 'AC-004': ['Then']})
        self.assertEqual(data['trace']['requirement'], 'REQ-001')

    def test_invalid_baseline_cannot_be_reported_as_clean(self):
        bad = DOCS[0][1].replace('AC-003、AC-005', 'AC-003')
        data = self.run_cli(DOCS, baseline=bad, status=1)
        self.assertIn('previous.md', ' '.join(data['errors']))
        self.assertNotIn('baseline', data)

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
