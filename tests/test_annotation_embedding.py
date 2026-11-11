import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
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
