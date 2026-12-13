"""Offline CLI checks. Set STAGE2_PLAYWRIGHT_MODULE for real Chromium cases."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pm-prototype/scripts/audit-stage2-workbench.mjs'
BROWSER = unittest.skipUnless(os.environ.get('STAGE2_PLAYWRIGHT_MODULE'),
                              'set STAGE2_PLAYWRIGHT_MODULE to an installed Playwright module')
PAGE = """<!doctype html><style>
body { margin: 0 }
#port { height: 200px }
#frame { height: 80px; font-size: 14px }
#chrome { font-size: 16px }
</style><div id="chrome">Chrome</div><div id="port"><div id="frame">Frame</div></div>"""


def style(expected, name='frame', **options):
    return dict(id=name, kind='styles', clause='Synthetic style check',
                selector='#frame', expected=expected, **options)


def fit(chrome):
    return dict(id='fit', kind='viewport-fit', clause='Keep toolbar text size',
                frame='#frame', port='#port', expected={'chrome': chrome})


@unittest.skipUnless(shutil.which('node'), 'Node.js is required for the audit CLI')
class WorkbenchAudit(unittest.TestCase):
    def setUp(self):
        work = ROOT / '.test-work'
        work.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(prefix='workbench-', dir=work)
        self.addCleanup(tmp.cleanup)
        self.html = Path(tmp.name) / 'fixture.html'
        self.mapping = Path(tmp.name) / 'mapping.json'
        self.output = Path(tmp.name) / 'report.json'
        self.html.write_text(PAGE, encoding='utf-8')

    def invoke(self, mapping, *args, output=None):
        self.mapping.write_text(json.dumps(mapping), encoding='utf-8')
        return subprocess.run(['node', SCRIPT, '--html', self.html, '--mapping', self.mapping,
                               '--output', output or self.output, *args],
                              text=True, capture_output=True, timeout=45)

    def check(self, mapping, status, *args):
        result = self.invoke(mapping, *args)
        self.assertEqual(result.returncode, {'PASS': 0, 'FAIL': 1, 'ERROR': 2}[status],
                         (result.stdout, result.stderr))
        report = json.loads(self.output.read_text(encoding='utf-8'))
        self.assertEqual(report['status'], status, report)
        self.assertEqual(json.loads(result.stdout)['status'], status)
        return report

    def test_reject_invalid_mappings_before_browser_load(self):
        good = style({'box': {'width': 100}})
        for mapping, detail in [
            ({'cases': []}, 'cases'),
            ({'cases': [good], 'viewports': []}, 'viewports'),
            ({'cases': [good], 'viewports': [{'width': 0, 'height': 500}]}, 'viewports[0]'),
            ({'cases': [good, good]}, 'duplicate case id'),
            ({'cases': [good], 'setup': [{'click': '#a', 'key': 'Enter'}]}, 'setup[0]'),
            ({'cases': [style({})]}, 'no assertions'),
            ({'cases': [style({'children': {}})]}, 'expected.children'),
            ({'cases': [style({'children': {'rowCenterTolerance': 1}})]}, 'active child'),
            ({'cases': [style({'children': {'sameRwo': True}})]}, 'sameRwo'),
            ({'cases': [style({'box': {'minHeigth': 1}})]}, 'minHeigth'),
            ({'cases': [style({'css': {'font-size': {}}})]}, 'expected.css.font-size'),
            ({'cases': [style({'css': {'font-size': ['16px', {'eqauls': '16px'}]}})]}, 'eqauls'),
            ({'cases': [style({'css': {'font-size': {'notContains': '['}}})]}, 'notContains'),
            ({'cases': [style({'css': {'font-size': {'$rule': 'size'}}})]}, 'requires --rules'),
            ({'cases': [fit({'#chrome': {'fontSzie': 16}})]}, 'fontSzie'),
        ]:
            with self.subTest(detail=detail):
                self.output.write_text('{"status":"PASS"}', encoding='utf-8')
                report = self.check(mapping, 'ERROR', '--playwright', 'nonexistent.mjs')
                self.assertIn(detail, report['error'])
                self.assertEqual(report['rows'], [])

    def test_report_must_not_overwrite_html_even_through_alias(self):
        alias = self.html.with_name('alias.html')
        os.link(self.html, alias)
        for path in [self.html, alias]:
            with self.subTest(path=path):
                result = self.invoke({'cases': []}, output=path)
                self.assertEqual(result.returncode, 2)
                self.assertIn('--output must differ', result.stderr)
                self.assertEqual(self.html.read_text(encoding='utf-8'), PAGE)

    @BROWSER
    def test_rule_reference_zero_children_and_explicit_branch(self):
        rules = self.html.with_name('rules.json')
        rules.write_text('{"frame":{"font":14}}', encoding='utf-8')
        case = style({'css': {'font-size': {'equals': {'$rule': 'frame.font'}}},
                      'children': {'count': 0}, 'box': {'minHeight': 79, 'maxHeight': 81}},
                     minWidth=700)
        mapping = {'viewports': [{'width': 500, 'height': 400}, {'width': 800, 'height': 400}],
                   'cases': [case, fit({'#chrome': {'fontSize': '16px'}})]}
        report = self.check(mapping, 'PASS', '--rules', rules)
        self.assertEqual([r['status'] for r in report['rows']],
                         ['NOT_APPLICABLE', 'PASS', 'PASS', 'PASS'])
        self.assertEqual(report['uncoveredCases'], [])
        self.assertEqual(report['rows'][1]['actual']['chrome'][0]['fontSize'], '16px')
        self.assertEqual(self.html.read_text(encoding='utf-8'), PAGE)

    @BROWSER
    def test_all_skipped_does_not_pass(self):
        report = self.check({'cases': [style({'box': {'width': 100}}, maxWidth=0)]}, 'FAIL')
        self.assertEqual(report['uncoveredCases'], ['frame'])
        self.assertIn('NO_APPLICABLE_CASES', report['error'])
        self.assertEqual(report['rows'][0]['status'], 'NOT_APPLICABLE')

    @BROWSER
    def test_missing_targets_and_properties_fail(self):
        self.html.write_text(PAGE + """
            <script type="application/json" id="sandbox-model">{}</script>
            <script>
            window.AnnotationPointerHost = {};
            window.getState = () => ({});
            window.AnnotationAdapters = {sandbox: () => ({
              getItems: () => [{id: 'one', documentOnly: true}]
            })};
            </script>""", encoding='utf-8')
        cards = dict(id='cards', kind='locatability', clause='Require rendered cards',
                     cards='.card', getState='getState')
        case = style({'css': {'font-siz': {'notContains': 'mono'}},
                      'children': {'sameRow': True, 'equalWidths': True}})
        missing = dict(style({'box': {'width': 25}}, 'missing'), selector='#missing')
        report = self.check({'cases': [case, missing, fit({'#missing': {'fontSize': '16px'}}), cards]}, 'FAIL')
        self.assertEqual(set(report['rows'][0]['failures']),
                         {'frame:NO_VISIBLE_CHILDREN', 'frame:MISSING_CSS_PROPERTY font-siz'})
        self.assertEqual(report['rows'][1]['failures'], ['NO_MATCHING_TARGET'])
        self.assertEqual(report['rows'][2]['failures'], ['#missing:MISSING_CHROME_TARGET'])
        self.assertEqual(report['rows'][3]['failures'], ['NO_DOCUMENT_CARDS'])

    @BROWSER
    def test_empty_documentation_tab_is_not_hidden_by_previous_cards(self):
        self.html.write_text("""<!doctype html>
        <button id="first">First</button>
        <button id="empty" onclick="document.querySelector('article').remove()">Empty</button>
        <article data-requirement-id="one"><p>First card</p><aside>Evidence</aside></article>
        <script>window.selectPage = () => {};</script>""", encoding='utf-8')
        case = dict(id='docs', kind='documentation', clause='Check both tabs',
                    navigateCall='selectPage', pages=['home'], cards='article', main='p',
                    evidence='aside', tabs=[dict(id='first', selector='#first'),
                                            dict(id='empty', selector='#empty')])
        report = self.check({'cases': [case]}, 'FAIL')
        row = report['rows'][0]
        self.assertEqual(row['actual'][0]['text'], 'First card')
        self.assertEqual(row['failures'], ['home/empty:NO_DOCUMENT_CARDS'])

    @BROWSER
    def test_toolbar_collapses_only_between_container_breakpoints(self):
        # The available width is the scrollport after the sidebar, not the viewport.
        sidebar, narrow, wide = 160, 320, 560
        self.html.write_text(f"""<!doctype html><style>
        body {{ margin: 0; display: grid; grid-template-columns: {sidebar}px 1fr }}
        main {{ container-type: inline-size }}
        #toolbar {{ display: grid; grid-template-columns: 1fr 1fr }}
        button {{ height: 40px }}
        @container (width > {narrow}px) and (width < {wide}px) {{
          #toolbar {{ grid-template-columns: 1fr }}
        }}
        </style><aside></aside><main><div id="toolbar"><button>A</button><button>B</button></div></main>""",
                             encoding='utf-8')
        case = dict(id='toolbar-row', kind='styles', selector='#toolbar',
                    clause='Keep both toolbar controls on one row',
                    expected={'children': {'count': 2, 'sameRow': True}, 'box': {'maxHeight': 40}})
        widths = [narrow, (narrow + wide) // 2, wide]
        viewports = [{'width': sidebar + width, 'height': 500} for width in widths]
        report = self.check({'cases': [case], 'viewports': viewports}, 'FAIL')
        self.assertEqual([r['status'] for r in report['rows']], ['PASS', 'FAIL', 'PASS'])
        self.assertEqual([r['actual'][0]['box']['width'] for r in report['rows']], widths)
        self.assertIn('toolbar:CHILDREN_NOT_SAME_ROW', report['rows'][1]['failures'])
        self.assertEqual(report['rows'][1]['actual'][0]['box']['height'], 80)


if __name__ == '__main__':
    unittest.main()
