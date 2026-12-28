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
        self.assertEqual(report['rows'][3]['failures'], ['NO_DOCUMENT_CARDS', 'one:MISSING_DOCUMENT_CARD'])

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
    def test_card_adapter_and_target_checks_are_independent(self):
        self.html.write_text("""<!doctype html>
        <script type="application/json" id="sandbox-model">{}</script>
        <div id="cards"></div>
        <div style="overflow:auto;height:30px">
          <div id="parent"><button style="margin-top:200px" id="target">Target</button></div>
        </div>
        <script>
        window.AnnotationPointerHost = {};
        window.getState = () => ({});
        let items;
        window.AnnotationAdapters = {sandbox: () => ({getItems: () => items})};
        window.populate = (cardIds, itemIds, style, interactive) => {
          document.querySelector('#parent').style.cssText = style;
          const cards = document.querySelector('#cards');
          cards.replaceChildren();
          for (const id of cardIds) {
            const card = document.createElement('article');
            card.textContent = 'Card ' + id;
            card.dataset.requirementId = id;
            if (interactive && id === 'A') {
              card.className = 'is-locatable';
              card.role = 'button';
              card.tabIndex = 0;
            }
            cards.append(card);
          }
          items = itemIds.map(id => ({id, documentOnly: !interactive || id !== 'A',
            target: () => id === 'A' ? document.querySelector('#target') : null}));
        };
        </script>""", encoding='utf-8')

        def case(name, cards, items, style='', interactive=False, **expected):
            return dict(id=name, kind='locatability', clause='Check pairing and reachability',
                        cards='article', getState='getState', expected=expected,
                        actions=[dict(call='populate', args=[cards, items, style, interactive])])

        exception = dict(requiredTargetIds=['B'], allowedMissingTargets=[dict(id='B', reason='Text only')])
        cases = [
            case('missing-card', ['A'], ['A', 'B']),
            case('missing-item', ['A'], []),
            case('missing-both', ['A'], ['A'], **exception),
            case('duplicate', ['A', 'A'], ['A', 'A']),
            case('empty', ['A', ' '], ['A', ' ']),
            case('transparent', ['A'], ['A'], 'opacity:0', True, requireTargets=True),
            case('collapsed', ['A'], ['A'], 'visibility:collapse', True, requireTargets=True),
            case('scrollable', ['A', 'B'], ['A', 'B'], interactive=True, requireTargets=True, **exception),
        ]
        rows = {r['id']: r for r in self.check({'cases': cases}, 'FAIL')['rows']}
        self.assertIn('B:MISSING_DOCUMENT_CARD', rows['missing-card']['failures'])
        self.assertIn('A:MISSING_ADAPTER_ITEM', rows['missing-item']['failures'])
        self.assertEqual(set(rows['missing-both']['failures']),
                         {'B:MISSING_DOCUMENT_CARD', 'B:MISSING_ADAPTER_ITEM'})
        self.assertEqual(set(rows['duplicate']['failures']),
                         {'A:DUPLICATE_CARD_ID', 'A:DUPLICATE_ADAPTER_ID'})
        self.assertEqual(set(rows['empty']['failures']), {'EMPTY_CARD_ID', 'EMPTY_ADAPTER_ID'})
        for name in ['transparent', 'collapsed']:
            self.assertIn('A:REQUIRED_TARGET_MISSING_OR_NOT_POSITIVE_AREA', rows[name]['failures'])
        self.assertEqual(rows['scrollable']['status'], 'PASS')
        self.assertTrue(rows['scrollable']['actual'][0]['targetLayoutVisible'])
        self.assertEqual(rows['scrollable']['actual'][1]['missingTargetException'], 'Text only')

    @BROWSER
    def test_hidden_document_cards_and_main_text_are_not_evidence(self):
        self.html.write_text("""<!doctype html>
        <button id="first">First</button>
        <button id="empty" onclick="document.querySelector('#current').hidden=true">Empty</button>
        <button id="blank" onclick="document.querySelector('#current').hidden=false;
          document.querySelector('#current p').style.opacity=0">Blank</button>
        <div style="display:none"><article data-requirement-id="old"><p>Old card</p></article></div>
        <article id="current" data-requirement-id="one"><p>Current card</p></article>
        <script>window.selectPage = () => {};</script>""", encoding='utf-8')
        case = dict(id='docs', kind='documentation', clause='Check visible cards',
                    navigateCall='selectPage', pages=['home'], cards='article', main='p',
                    evidence='aside', tabs=[dict(id=k, selector='#'+k) for k in ['first', 'empty', 'blank']])
        row = self.check({'cases': [case]}, 'FAIL')['rows'][0]
        self.assertEqual([item['text'] for item in row['actual']], ['Current card', ''])
        self.assertEqual(set(row['failures']), {'home/empty:NO_DOCUMENT_CARDS', 'one:EMPTY_MAIN_TEXT'})

    @BROWSER
    def test_chrome_font_size_uses_css_tolerance(self):
        self.html.write_text(PAGE.replace('16px', '15px'), encoding='utf-8')
        font = fit({'#chrome': {'fontSize': 16}})
        cases = [dict(font, id='strict', cssTolerance=0), dict(font, id='default'),
                 dict(font, id='relaxed', tolerance=0, cssTolerance=1)]
        rows = self.check({'cases': cases}, 'FAIL')['rows']
        self.assertEqual([r['failures'] for r in rows],
                         [['#chrome:CHROME_FONT_CHANGED'], ['#chrome:CHROME_FONT_CHANGED'], []])

    @BROWSER
    def test_branch_uses_live_viewport_after_previous_resize(self):
        cases = [
            style({'box': {'width': 375}}, 'shrink', actions=[{'resize': {'width': 375, 'height': 600}}]),
            style({'box': {'width': 1000}}, 'desktop', minWidth=900),
            style({'box': {'width': 375}}, 'mobile', maxWidth=500),
            style({'box': {'width': 1000}}, 'restore', actions=[{'resize': 'initial'}]),
            style({'box': {'width': 1000}}, 'desktop-again', minWidth=900),
        ]
        report = self.check({'viewports': [{'width': 1000, 'height': 650}], 'cases': cases}, 'PASS')
        self.assertEqual([r['status'] for r in report['rows']],
                         ['PASS', 'NOT_APPLICABLE', 'PASS', 'PASS', 'PASS'])
        skipped = report['rows'][1]
        self.assertEqual(skipped['viewport'], {'width': 375, 'height': 600})
        self.assertIn('375', skipped['reason'])
        self.assertIn('minWidth 900', skipped['reason'])
        self.assertEqual(report['uncoveredCases'], ['desktop'])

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


    @BROWSER
    def test_styles_only_measure_visible_targets_unless_requested(self):
        self.html.write_text(PAGE + """
        <script>window.setFixtureStyle = (target, parent) => {
          document.querySelector('#frame').style.cssText = target;
          document.querySelector('#port').style.cssText = parent;
        };</script>""", encoding='utf-8')
        scenarios = [
            ('visible', '', '', False, 'PASS'),
            ('hidden-target', 'visibility:hidden', '', False, 'FAIL'),
            ('transparent-target', 'opacity:0', '', False, 'FAIL'),
            ('hidden-parent', '', 'visibility:hidden', False, 'FAIL'),
            ('transparent-parent', '', 'opacity:0', False, 'FAIL'),
            ('collapsed-target', 'visibility:collapse', '', False, 'FAIL'),
            ('explicit-hidden', 'visibility:hidden', '', True, 'PASS'),
            ('visible-override', 'visibility:visible', 'visibility:hidden', False, 'PASS'),
            ('offscreen-layout', 'margin-top:1000px', '', False, 'PASS'),
        ]
        cases = [style({'css': {'font-size': 14}}, name,
                       includeHidden=include, actions=[{'call': 'setFixtureStyle', 'args': [target, parent]}])
                 for name, target, parent, include, _ in scenarios]
        rows = self.check({'cases': cases}, 'FAIL')['rows']
        self.assertEqual([r['status'] for r in rows], [s[-1] for s in scenarios])
        for row, scenario in zip(rows, scenarios):
            self.assertEqual(row['failures'], [] if scenario[-1] == 'PASS' else ['NO_MATCHING_TARGET'])

    @BROWSER
    def test_transition_duration_matches_transform_property(self):
        self.html.write_text("""<!doctype html><style>
        #arrow { display:inline-block; transform:rotate(0deg); transition-timing-function:linear }
        </style><button id="trigger" onclick="window.triggerTransition()">Open</button>
        <span id="arrow">Arrow</span><script>
        window.triggerTransition = () => {
          const arrow = document.querySelector('#arrow');
          if (window.afterDuration != null) arrow.style.transitionDuration = window.afterDuration;
          arrow.style.transform = 'rotate(90deg)';
        };
        window.configureTransition = (properties, durations, initial, afterDuration) => {
          const arrow = document.querySelector('#arrow');
          arrow.style.transitionProperty = 'none';
          arrow.style.transform = 'rotate(' + (initial || 0) + 'deg)';
          void arrow.offsetWidth;
          arrow.style.transitionProperty = properties;
          arrow.style.transitionDuration = durations;
          window.afterDuration = afterDuration;
        };</script>""", encoding='utf-8')
        scenarios = [
            ('transform-second', 'opacity,transform', '20ms,140ms', 0, None, True, [], 140),
            ('wrong-duration', 'opacity,transform', '140ms,70ms', 0, None, True, ['TRANSITION_DURATION'], 70),
            ('transform-first', 'transform,opacity', '140ms,20ms', 0, None, True, [], 140),
            ('cycled-duration', 'opacity,transform', '140ms', 0, None, True, [], 140),
            ('all-before', 'all,transform', '20ms,140ms', 0, None, True, [], 140),
            ('all-after', 'transform,all', '20ms,140ms', 0, None, True, [], 140),
            ('no-transform', 'opacity', '140ms', 0, None, False, ['TRANSITION_DURATION'], 0),
            ('wrong-initial', 'transform', '140ms', 45, None, True, ['INITIAL_ANGLE'], 140),
            ('changed-after-click', 'transform', '20ms', 0, '140ms', True, [], 140),
            ('wrong-after-click', 'transform', '140ms', 0, '70ms', True, ['TRANSITION_DURATION'], 70),
        ]
        cases = [dict(id=name, kind='transition', clause='Measure the transform transition itself',
                      trigger='#trigger', selector='#arrow',
                      actions=[{'call': 'configureTransition', 'args': [properties, durations, initial, after]}],
                      expected={'duration': 140, 'from': 0, 'to': 90,
                                'stableNode': True, 'intermediate': intermediate})
                 for name, properties, durations, initial, after, intermediate, _, _ in scenarios]
        rows = self.check({'cases': cases}, 'FAIL')['rows']
        for row, scenario in zip(rows, scenarios):
            with self.subTest(name=scenario[0]):
                self.assertEqual(row['failures'], scenario[-2])
                self.assertEqual(row['actual']['duration'], scenario[-1])



    @BROWSER
    def test_viewport_fit_detects_clipping_outside_the_port(self):
        self.html.write_text(PAGE.replace('<div id="port">', '<div id="crop"><div id="port">') + """
        </div><style>#crop { overflow:hidden }</style><script>
        window.cropPort = height => { document.querySelector('#crop').style.height = height; };
        </script>""", encoding='utf-8')
        cases = [dict(fit({'#chrome': {'fontSize': 16}}), id=name, actions=[{'call': 'cropPort', 'args': [height]}])
                 for name, height in [('open', '300px'), ('closed', '0px'), ('restored', '300px')]]
        rows = self.check({'cases': cases}, 'FAIL')['rows']
        self.assertEqual([row['failures'] for row in rows], [
            [], ['ACTIVE_FRAME_NOT_VISIBLE', 'CENTRAL_PORT_NOT_VISIBLE'], []])

    @BROWSER
    def test_viewport_fit_requires_the_mapped_active_canvas_visible(self):
        self.html.write_text(PAGE.replace('</div></div>', '</div><div id="overview">Overview</div></div>') + """
        <style>#overview { display:none; height:80px }</style><script>
        window.configureFit = (frameStyle, portStyle, chromeStyle, overview) => {
          document.querySelector('#frame').style.cssText = frameStyle;
          document.querySelector('#port').style.cssText = portStyle;
          document.querySelector('#chrome').style.cssText = chromeStyle;
          document.querySelector('#overview').style.display = overview ? 'block' : 'none';
          if (overview) document.querySelector('#frame').style.display = 'none';
        };</script>""", encoding='utf-8')
        scenarios = [
            ('visible', '', '', '', False, False, []),
            ('hidden-frame', 'visibility:hidden', '', '', False, False, ['ACTIVE_FRAME_NOT_VISIBLE']),
            ('transparent-frame', 'opacity:0', '', '', False, False, ['ACTIVE_FRAME_NOT_VISIBLE']),
            ('transparent-port', '', 'opacity:0', '', False, False,
             ['ACTIVE_FRAME_NOT_VISIBLE', 'CENTRAL_PORT_NOT_VISIBLE']),
            ('hidden-toolbar', '', '', 'visibility:hidden', False, False, ['#chrome:CHROME_NOT_VISIBLE']),
            ('active-overview', '', '', '', True, False, []),
            ('manual-overflow', 'height:300px', 'overflow:auto', '', False, True, []),
        ]
        cases = []
        for name, frame_style, port_style, chrome_style, overview, manual, _ in scenarios:
            case = dict(fit({'#chrome': {'fontSize': 16}}), id=name,
                        frame='#overview' if overview else '#frame',
                        actions=[{'call': 'configureFit',
                                  'args': [frame_style, port_style, chrome_style, overview]}])
            if manual:
                case['expected'].update(fitInside=False, localOverflow=True)
            cases.append(case)
        rows = self.check({'cases': cases}, 'FAIL')['rows']
        for row, scenario in zip(rows, scenarios):
            with self.subTest(name=scenario[0]):
                self.assertEqual(row['failures'], scenario[-1])



if __name__ == '__main__':
    unittest.main()
