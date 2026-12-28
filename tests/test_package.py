import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('validator', ROOT / 'scripts/validate_package.py')
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)

class PackageValidation(unittest.TestCase):
    def setUp(self):
        work = ROOT / '.test-work'
        work.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix='check-', dir=work)
        self.root = Path(self.tmp.name) / 'package'
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns('.git', '__pycache__', '.test-work'))
    def tearDown(self):
        self.tmp.cleanup()
    def test_valid_package(self):
        self.assertEqual(validator.validate(self.root), [])
    def test_recording_and_demo_match_documented_revision(self):
        example = self.root / 'examples/meeting-room'
        guide = (example / 'README.md').read_text(encoding='utf-8')
        for name in ('booking.mp4', 'demo.html'):
            with self.subTest(name=name):
                digest = hashlib.sha256((example / name).read_bytes()).hexdigest()
                self.assertIn(digest, guide, f'Review the recording against {name} before updating the guide')

    def test_missing_reference_rejected(self):
        (self.root / 'skills/pm-define/references/prd-template.md').unlink()
        self.assertTrue(any('missing link' in e for e in validator.validate(self.root)))
    def test_escaped_reference_rejected(self):
        with (self.root / 'README.md').open('a') as f:
            f.write('\n[escape](../outside.md)\n')
        self.assertTrue(any('outside package' in e for e in validator.validate(self.root)))
    def test_secret_file_rejected(self):
        (self.root / '.env').write_text('EXAMPLE=synthetic')
        self.assertTrue(any('forbidden file' in e for e in validator.validate(self.root)))
    def test_version_mismatch_rejected(self):
        p = self.root / '.claude-plugin/plugin.json'
        manifest = json.loads(p.read_text())
        manifest['version'] = '0.0.0' if manifest['version'] != '0.0.0' else '0.0.1'
        p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        self.assertTrue(any('manifest mismatch' in e for e in validator.validate(self.root)))
    def test_portable_manifest_and_overlay_must_agree(self):
        path = self.root / 'plugin.json'
        original = json.loads(path.read_bytes())
        for key, value in (('version', '99.0.0'), ('author', None), ('extensions', {'com.openai': {}}),
                           ('$schema', ''), ('name', 'other')):
            with self.subTest(key=key):
                path.write_text(json.dumps({**original, key: value}))
                self.assertTrue(validator.validate(self.root))

    def test_marketplace_version_mismatch_rejected(self):
        p = self.root / '.claude-plugin/marketplace.json'
        manifest = json.loads(p.read_text())
        manifest['plugins'][0]['version'] = '99.0.0'
        p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        self.assertTrue(any('marketplace version mismatch' in e for e in validator.validate(self.root)))
    def test_missing_runtime_resource_rejected(self):
        p = self.root / 'skills/pm-prototype/assets/mobile-preview-frame.css'
        p.unlink(missing_ok=True)
        self.assertTrue(any('missing required resource' in e for e in validator.validate(self.root)))
    def test_personal_path_in_javascript_rejected(self):
        p = self.root / 'example.mjs'
        personal_path = '/' + 'Users' + '/example/private-workflow'
        p.write_text('const source = ' + json.dumps(personal_path) + ';\n')
        self.assertTrue(any('personal absolute path' in e for e in validator.validate(self.root)))
    def test_symlink_rejected(self):
        (self.root / 'outside-link').symlink_to(self.root.parent)
        self.assertTrue(any('symlink' in e for e in validator.validate(self.root)))

    def test_bad_manifest_shapes_report_json_instead_of_crashing(self):
        for rel, bad in (
            ('.codex-plugin/plugin.json', []),
            ('.codex-plugin/plugin.json', {'version': 3}),
            ('.claude-plugin/plugin.json', None),
            ('.agents/plugins/marketplace.json', {'name': 'georgepm-marketplace', 'plugins': None}),
            ('.claude-plugin/marketplace.json', {'name': 'georgepm-marketplace', 'plugins': [None]}),
        ):
            with self.subTest(rel=rel, bad=bad):
                path = self.root / rel
                original = path.read_bytes()
                path.write_text(json.dumps(bad))
                result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/validate_package.py'),
                                         str(self.root)], capture_output=True, text=True)
                path.write_bytes(original)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, '')
                report = json.loads(result.stdout)
                self.assertEqual(report['result'], 'FAIL')
                self.assertTrue(report['errors'])

    def test_marketplace_source_must_match_its_host(self):
        for rel, wrong in (('.agents/plugins/marketplace.json', './'),
                           ('.claude-plugin/marketplace.json', {'source': 'local', 'path': './'})):
            with self.subTest(rel=rel):
                path = self.root / rel
                original = path.read_bytes()
                metadata = json.loads(original)
                metadata['plugins'][0]['source'] = wrong
                path.write_text(json.dumps(metadata))
                errors = validator.validate(self.root)
                path.write_bytes(original)
                self.assertTrue(any('marketplace path' in e and rel in e for e in errors))

    def test_declared_artwork_is_local_and_present(self):
        path = self.root / '.codex-plugin/plugin.json'
        metadata = json.loads(path.read_bytes())
        interface = metadata['interface']
        asset = './docs/images/stage2-sandbox-split.png'
        interface.update(logo=asset, composerIcon=asset, screenshots=[asset])
        path.write_text(json.dumps(metadata))
        self.assertEqual(validator.validate(self.root), [])
        (self.root.parent / 'outside.png').write_bytes(b'fixture')
        for key, bad in (('composerIcon', './missing.png'), ('logo', './../outside.png'),
                         ('screenshots', [asset, './docs/images/unavailable.png']),
                         ('screenshots', asset)):
            with self.subTest(key=key, bad=bad):
                old = interface[key]
                interface[key] = bad
                path.write_text(json.dumps(metadata))
                self.assertTrue(any(key in e for e in validator.validate(self.root)))
                interface[key] = old

    def test_skill_fields_must_be_real_and_unambiguous(self):
        path = self.root / 'skills/pm-define/SKILL.md'
        for fields in ('# name: pm-define\ndescription: good',
                       'name: pm-define\ndescription:   # missing',
                       'name: pm-define\nname: pm-other\ndescription: good',
                       'name: pm-define\ndescription: ""'):
            with self.subTest(fields=fields):
                path.write_text('---\n' + fields + '\n---\n# Title\n')
                self.assertTrue(any('frontmatter' in e for e in validator.validate(self.root)))

    def test_prompt_must_invoke_correct_skill_in_interface(self):
        path = self.root / 'skills/pm-define/agents/openai.yaml'
        original = path.read_text()
        for broken in (original.replace('$pm-define', '$pm-define-extra'),
                       original.replace('default_prompt:', '# default_prompt:'),
                       original.replace('interface:', 'other:'),
                       original.replace('display_name:', 'other_name:')):
            with self.subTest(broken=broken):
                path.write_text(broken)
                self.assertTrue(any('UI invocation' in e for e in validator.validate(self.root)))

    def test_bad_encoding_and_malformed_link_report_as_errors(self):
        path = self.root / 'skills/pm-define/SKILL.md'
        path.write_bytes(b'\xff')
        (self.root / 'README.md').write_text('[broken](http://[invalid)')
        errors = validator.validate(self.root)
        self.assertTrue(any('non UTF-8' in e and 'SKILL.md' in e for e in errors))
        self.assertTrue(any('invalid link' in e and 'README.md' in e for e in errors))

    def test_symlinked_manifest_is_not_read(self):
        path = self.root / '.codex-plugin/plugin.json'
        external = self.root.parent / 'outside.json'
        external.write_bytes(b'invalid')
        path.unlink()
        path.symlink_to(external)
        errors = validator.validate(self.root)
        self.assertTrue(any('symlink' in e for e in errors))
        self.assertFalse(any('JSONDecodeError' in e for e in errors))

    def test_empty_runtime_and_invalid_json_rejected(self):
        (self.root / 'skills/pm-prototype/assets/mobile-preview-frame.css').write_text('')
        (self.root / 'skills/pm-prototype/references/workbench-shell-contract.json').write_text('{')
        errors = validator.validate(self.root)
        self.assertTrue(any('mobile-preview-frame.css' in e for e in errors))
        self.assertTrue(any('workbench-shell-contract.json' in e for e in errors))

if __name__ == '__main__':
    unittest.main()
