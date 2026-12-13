import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'skills/pm-prototype/assets/annotation-pointer/embed_annotations.py'
SPEC = importlib.util.spec_from_file_location('annotation_embedding', TOOL)
embedding = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(embedding)


class AnnotationEmbedding(unittest.TestCase):
    def test_cli_keeps_input_and_omits_absolute_path(self):
        work = ROOT / '.test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='embed-', dir=work) as directory:
            source = Path(directory) / 'source.html'
            output = Path(directory) / 'embedded.html'
            original = '<html><head></head><body><button>Example</button></body></html>'
            source.write_text(original)
            with contextlib.redirect_stdout(io.StringIO()):
                code = embedding.main(['--html', str(source), '--adapter', 'sandbox', '--output', str(output)])
            self.assertEqual(code, 0)
            self.assertEqual(source.read_text(), original)
            text = output.read_text()
            self.assertNotIn(str(source.parent), text)
            records = embedding.Blocks(text).records
            manifest = json.loads(records[embedding.MANIFEST][0]['body'])
            self.assertEqual(manifest['sourceFile'], source.name)
            self.assertEqual(manifest['sourceSha256'], hashlib.sha256(original.encode()).hexdigest())
            report = embedding.check(text, 'sandbox', embedding.resources(TOOL.parent))
            self.assertTrue(report['ok'], report['errors'])
            self.assertFalse(report['uiBehaviorVerified'])

    def test_reembedding_sanitizes_legacy_source_path(self):
        resources = embedding.resources(TOOL.parent)
        paths = ['/' + 'Users' + '/example/private-project/source.html', r'C:\Work\private-project\source.html']
        for legacy_path in paths:
            with self.subTest(legacy_path=legacy_path):
                old = embedding.embed('<html><head></head><body></body></html>', 'sandbox', resources, source_name='source.html')
                record = embedding.Blocks(old).records[embedding.MANIFEST][0]
                metadata = json.loads(record['body'])
                metadata['sourceFile'] = legacy_path
                old = old[:record['bodyStart']] + json.dumps(metadata) + old[record['bodyEnd']:]
                result = embedding.embed(old, 'sandbox', resources, source_name='source.html')
                manifest = json.loads(embedding.Blocks(result).records[embedding.MANIFEST][0]['body'])
                self.assertEqual(manifest['sourceFile'], 'source.html')
                self.assertTrue(embedding.check(result, 'sandbox', resources)['ok'])

    def test_reembedding_preserves_identity_only_for_unchanged_input(self):
        shared = embedding.resources(TOOL.parent)
        source = '<html><head></head><body>Alpha</body></html>'
        first = embedding.embed(source, 'sandbox', shared, source_name='a.html')
        repeat = embedding.embed(first, 'sandbox', shared, source_name='copy.html')
        self.assertEqual(first, repeat)
        changed = first.replace('<body>Alpha', '<body>Beta')
        self.assertFalse(embedding.check(changed, 'sandbox', shared)['ok'])
        current = embedding.embed(changed, 'sandbox', shared, source_name='b.html')
        info = json.loads(embedding.Blocks(current).records[embedding.MANIFEST][0]['body'])
        self.assertEqual(info['sourceFile'], 'b.html')
        self.assertEqual(info['sourceSha256'], hashlib.sha256(source.replace('Alpha', 'Beta').encode()).hexdigest())
        self.assertTrue(embedding.check(current, 'sandbox', shared)['ok'])

    def test_explicit_host_must_be_present_and_match(self):
        shared = embedding.resources(TOOL.parent)
        html = '<html><head></head><body></body></html>'
        host = 'window.AnnotationPointerHost={};'
        plain = embedding.embed(html, 'sandbox', shared)
        self.assertFalse(embedding.check(plain, 'sandbox', shared, host)['ok'])
        bridged = embedding.embed(html, 'sandbox', shared, host)
        self.assertTrue(embedding.check(bridged, 'sandbox', shared, host)['ok'])
        self.assertFalse(embedding.check(bridged, 'sandbox', shared, host + ' ')['ok'])

    @unittest.skipUnless(os.environ.get('STAGE2_PLAYWRIGHT_MODULE'), 'requires Playwright and Chromium')
    def test_default_bridge_is_consumed_by_browser_audit(self):
        source = """<!doctype html><html><head></head><body>
          <div id="preview-scroll"><main id="preview-content"><section data-surface-id="v">
            <button data-od-id="action">Book</button></section></main></div>
          <aside id="requirement-list"><div data-requirement-id="r" role="button" tabindex="0"
            class="card is-locatable">Booking</div></aside>
          <script type="application/json" id="sandbox-model">
            {"surfaces":[{"id":"v","platform":"Web","requirements":[{"id":"r","moduleOdId":"action"}]}]}
          </script>
          <script>window.getSandboxState=()=>({surfaceId:'v',viewMode:'review',platform:'Web'});
            window.selectRequirement=()=>{};</script></body></html>"""
        work = ROOT / '.test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='host-', dir=work) as directory:
            page, mapping, report = [Path(directory) / n for n in ('work.html', 'mapping.json', 'result.json')]
            page.write_text(embedding.embed(source, 'sandbox', embedding.resources(TOOL.parent)), encoding='utf-8')
            case = dict(id='real', kind='locatability', cards='.card', clause='Real bridge',
                        getState='getSandboxState', expected={'requiredTargetIds': ['r']})
            mapping.write_text(json.dumps(dict(cases=[case], readyGlobals=['annotationPointers'])), encoding='utf-8')
            proc = subprocess.run(['node', ROOT / 'skills/pm-prototype/scripts/audit-stage2-workbench.mjs',
                                   '--html', page, '--mapping', mapping, '--output', report],
                                  text=True, capture_output=True, timeout=30)
            data = json.loads(report.read_bytes())
            self.assertEqual(proc.returncode, 0, data)
            self.assertTrue(data['rows'][0]['actual'][0]['targetLayoutVisible'])

    def test_modified_inline_resource_is_rejected(self):
        resources = embedding.resources(TOOL.parent)
        html = embedding.embed('<html><head></head><body></body></html>', 'sandbox', resources, source_name='source.html')
        marker = 'id="annotation-pointers-core"'
        position = html.index('>', html.index(marker)) + 1
        tampered = html[:position] + '/* changed resource */' + html[position:]
        report = embedding.check(tampered, 'sandbox', resources)
        self.assertFalse(report['ok'])
        self.assertTrue(any('byte mismatch' in error for error in report['errors']))


if __name__ == '__main__':
    unittest.main()
