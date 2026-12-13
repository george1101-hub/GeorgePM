#!/usr/bin/env python3
"""Embed the three local annotation resources into a new, self-contained work copy.
Resource identity checks do not replace the host's native validator or UI tests.
"""
import argparse
import hashlib
import json
import re
import sys
from html import escape
from html.parser import HTMLParser
from pathlib import Path

VERSION = 'annotation-embedding-1'
FILES = {
    'annotation-pointers-style': ('style', 'annotation-pointer.css'),
    'annotation-pointers-core': ('script', 'annotation-pointer.js'),
    'annotation-pointers-adapters': ('script', 'annotation-adapters.js'),
}
MANIFEST = 'annotation-pointers-resources'
HOST = 'annotation-pointers-host'
BOOT = 'annotation-pointers-boot'
OWN_IDS = set(FILES) | {MANIFEST, HOST, BOOT}


def source_filename(value):
    if value is None:
        return None
    return str(value).replace(chr(92), '/').rsplit('/', 1)[-1] or None


def digest(data):
    return hashlib.sha256(data).hexdigest()


def guard_path(path, role):
    path = Path(path).expanduser().resolve()
    parts = [p.casefold() for p in path.parts]
    blocked = {'项目封存', '封存', '封存副本', 'snapshot', 'archives', 'archived'}
    package = any(p in {'opendesign', 'open design'} for p in parts) and 'plugins' in parts
    global_skill = any(parts[i:i + 2] in [['.claude', 'skills'], ['.agents', 'skills']] for i in range(len(parts) - 1))
    if blocked.intersection(parts) or package or global_skill or 'prototype-sandbox-v2' in parts:
        raise ValueError('%s points to an archived or protected package/skill path: %s' % (role, path))
    return path


class Blocks(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.starts = [0] + [m.end() for m in re.finditer('\n', text)]
        self.records = {}
        self.counts = {}
        self.opened = None
        self.script_open = None
        self.scripts = []
        self.errors = []
        self.feed(text)
        self.close()
        if self.opened:
            self.errors.append('unclosed owned tag')

    def absolute_offset(self):
        line, column = self.getpos()
        return self.starts[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        identity = attrs_dict.get('id')
        start = self.absolute_offset()
        if tag == 'script':
            self.script_open = (start, identity)
        if identity in OWN_IDS:
            self.counts[identity] = self.counts.get(identity, 0) + 1
            if tag not in {'script', 'style'}:
                self.errors.append('owned id used on a non-resource element: ' + identity)
                return
            if len(attrs) != len(attrs_dict):
                self.errors.append('duplicate attributes on owned tag: ' + identity)
            self.opened = {'id': identity, 'tag': tag, 'attrs': attrs_dict, 'start': start,
                           'bodyStart': start + len(self.get_starttag_text())}

    def handle_startendtag(self, tag, attrs):
        identity = dict(attrs).get('id')
        if identity in OWN_IDS:
            self.counts[identity] = self.counts.get(identity, 0) + 1
            self.errors.append('self-closing owned tag: ' + identity)

    def handle_endtag(self, tag):
        position = self.absolute_offset()
        end = self.text.find('>', position) + 1
        if tag == 'script' and self.script_open:
            self.scripts.append({'start': self.script_open[0], 'end': end, 'id': self.script_open[1]})
            self.script_open = None
        if self.opened and self.opened['tag'] == tag:
            record = self.opened
            record.update(bodyEnd=position, end=end, body=self.text[record['bodyStart']:position])
            self.records.setdefault(record['id'], []).append(record)
            self.opened = None


def resources(directory):
    result = {}
    for identity, (tag, filename) in FILES.items():
        file = directory / filename
        if not file.is_file():
            raise ValueError('missing shared resource: ' + str(file))
        data = file.read_bytes()
        if not data:
            raise ValueError('empty shared resource: ' + filename)
        text = data.decode('utf-8')
        if re.search(r'</\s*' + tag + r'\b', text, re.I):
            raise ValueError('resource contains an inline closing tag: ' + filename)
        result[identity] = {'tag': tag, 'file': filename, 'sha256': digest(data), 'text': text}
    return result


def boot_source(adapter, custom_host):
    action = 'installSandbox' if adapter == 'sandbox' else 'installDocs'
    if custom_host or adapter == 'docs':
        prepare = "if(!window.AnnotationPointerHost)throw new Error('Annotation embedding: --host-script must define window.AnnotationPointerHost');"
    else:
        # Expose the exact default host consumed by the shared adapter to the audit.
        prepare = "if(!window.AnnotationPointerHost)window.AnnotationPointerHost={};"
    return ("(function(){'use strict';"
            "if(!window.AnnotationAdapters)throw new Error('Annotation embedding: adapters did not load');"
            + prepare + "window.annotationPointers=window.AnnotationAdapters." + action
            + "(window.AnnotationPointerHost);})();")


def tag(identity, kind, body, sha=None, json_type=False):
    attrs = ' id="' + identity + '"'
    if sha:
        attrs += ' data-sha256="' + sha + '"'
    if json_type:
        attrs += ' type="application/json"'
    return '<' + kind + attrs + '>' + body + '</' + kind + '>'


def strip_owned(text):
    blocks = Blocks(text)
    if blocks.errors:
        raise ValueError('; '.join(blocks.errors))
    ranges = []
    for identity, count in blocks.counts.items():
        records = blocks.records.get(identity, [])
        if count != 1 or len(records) != 1:
            raise ValueError('duplicate or malformed owned resource id: ' + identity)
        ranges.append((records[0]['start'], records[0]['end']))
    for start, end in sorted(ranges, reverse=True):
        text = text[:start] + text[end:]
    return text


def embed(text, adapter, shared, host=None, source_name=None):
    if adapter == 'docs' and host is None:
        raise ValueError('DOCS requires --host-script with explicit existing getters')
    if host is not None and re.search(r'</\s*script\b', host, re.I):
        raise ValueError('host script contains an inline closing script tag')
    clean = strip_owned(text)
    original_sha = digest(clean.encode('utf-8'))
    head = list(re.finditer(r'</head\s*>', clean, re.I))
    body = list(re.finditer(r'</body\s*>', clean, re.I))
    if len(head) != 1 or len(body) != 1 or head[0].start() > body[0].start():
        raise ValueError('expected one complete head/body document')
    native = Blocks(clean)
    if any(s['end'] > body[0].start() for s in native.scripts):
        raise ValueError('original scripts after body close: move them into a valid work document first')
    boot = boot_source(adapter, host is not None)
    manifest = {
        'tool': VERSION, 'adapter': adapter, 'sourceFile': source_filename(source_name),
        'sourceSha256': original_sha,
        'resources': {identity: {'file': value['file'], 'sha256': value['sha256']} for identity, value in shared.items()},
        'bootSha256': digest(boot.encode('utf-8')), 'hostSha256': digest(host.encode('utf-8')) if host is not None else None,
        'nativeValidatorPassed': False, 'uiBehaviorVerified': False,
    }
    # Exclude our own earlier output from the source identity for repeatable input.
    old = Blocks(text).records.get(MANIFEST)
    if old:
        try:
            previous = json.loads(old[0]['body'])
            if isinstance(previous, dict) and previous.get('sourceSha256') == original_sha:
                manifest['sourceFile'] = source_filename(previous.get('sourceFile', source_name))
        except (ValueError, TypeError):
            pass
    css = shared['annotation-pointers-style']
    style = tag('annotation-pointers-style', 'style', css['text'], css['sha256'])
    clean = clean[:head[0].start()] + style + clean[head[0].start():]
    insertion = list(re.finditer(r'</body\s*>', clean, re.I))[0].start()
    scripts = tag(MANIFEST, 'script', json.dumps(manifest, ensure_ascii=True, separators=(',', ':')), json_type=True)
    for identity in ['annotation-pointers-core', 'annotation-pointers-adapters']:
        item = shared[identity]
        scripts += tag(identity, 'script', item['text'], item['sha256'])
    if host is not None:
        scripts += tag(HOST, 'script', host, manifest['hostSha256'])
    scripts += tag(BOOT, 'script', boot, manifest['bootSha256'])
    return clean[:insertion] + scripts + clean[insertion:]


def check(text, adapter, shared, host=None):
    parsed = Blocks(text)
    errors = list(parsed.errors)
    required = set(FILES) | {MANIFEST, BOOT}
    for identity in required:
        if parsed.counts.get(identity) != 1 or len(parsed.records.get(identity, [])) != 1:
            errors.append('expected exactly one owned resource: ' + identity)
    if errors:
        return {'ok': False, 'errors': errors}
    manifest = None
    try:
        manifest = json.loads(parsed.records[MANIFEST][0]['body'])
    except ValueError:
        errors.append('invalid resource manifest JSON')
    if not isinstance(manifest, dict):
        return {'ok': False, 'errors': errors or ['invalid resource manifest']}
    if manifest.get('tool') != VERSION or manifest.get('adapter') != adapter:
        errors.append('tool/adapter manifest mismatch')
    try:
        if manifest.get('sourceSha256') != digest(strip_owned(text).encode('utf-8')):
            errors.append('source document differs from the embedded source digest')
    except ValueError as exc:
        errors.append(str(exc))
    metadata = parsed.records[MANIFEST][0]
    if metadata['tag'] != 'script' or metadata['attrs'] != {'id': MANIFEST, 'type': 'application/json'}:
        errors.append('unexpected manifest tag/attributes')
    declared_resources = manifest.get('resources')
    if not isinstance(declared_resources, dict):
        declared_resources = {}
        errors.append('invalid manifest resources object')
    for identity, expected in shared.items():
        record = parsed.records[identity][0]
        attrs = record['attrs']
        actual = digest(record['body'].encode('utf-8'))
        if record['tag'] != expected['tag'] or set(attrs) != {'id', 'data-sha256'}:
            errors.append('unexpected resource tag/attributes: ' + identity)
        if actual != expected['sha256'] or attrs.get('data-sha256') != actual:
            errors.append('embedded/local resource byte mismatch: ' + identity)
        if declared_resources.get(identity) != {'file': expected['file'], 'sha256': expected['sha256']}:
            errors.append('manifest resource mismatch: ' + identity)
    has_host = manifest.get('hostSha256') is not None
    if host is not None and not has_host:
        errors.append('requested --host-script is absent')
    if has_host:
        records = parsed.records.get(HOST, [])
        if parsed.counts.get(HOST) != 1 or len(records) != 1:
            errors.append('missing/duplicate host bridge')
        else:
            record = records[0]
            actual = digest(record['body'].encode('utf-8'))
            if record['tag'] != 'script' or set(record['attrs']) != {'id', 'data-sha256'}:
                errors.append('unexpected host bridge tag/attributes')
            if actual != manifest['hostSha256'] or record['attrs'].get('data-sha256') != actual:
                errors.append('host bridge byte mismatch')
            if host is not None and actual != digest(host.encode('utf-8')):
                errors.append('host bridge differs from --host-script')
    elif parsed.counts.get(HOST):
        errors.append('unregistered host bridge')
    if adapter == 'docs' and not has_host:
        errors.append('DOCS boot has no explicit host bridge')
    boot = parsed.records[BOOT][0]
    expected_boot = boot_source(adapter, has_host)
    if boot['body'] != expected_boot or manifest.get('bootSha256') != digest(expected_boot.encode('utf-8')) or boot['attrs'].get('data-sha256') != manifest.get('bootSha256'):
        errors.append('boot missing or byte mismatch')
    if boot['tag'] != 'script' or set(boot['attrs']) != {'id', 'data-sha256'}:
        errors.append('unexpected boot attributes')
    order = [parsed.records[x][0]['start'] for x in ['annotation-pointers-core', 'annotation-pointers-adapters']]
    if has_host and parsed.records.get(HOST):
        order.append(parsed.records[HOST][0]['start'])
    order.append(boot['start'])
    if order != sorted(order) or len(order) != len(set(order)):
        errors.append('core/adapters/host/boot order mismatch')
    if any(s['end'] > boot['start'] for s in parsed.scripts if s['id'] not in OWN_IDS):
        errors.append('boot is not after all original scripts')
    return {'ok': not errors, 'errors': errors, 'resourceSha256': {k: v['sha256'] for k, v in shared.items()},
            'adapter': adapter, 'nativeValidatorPassed': False, 'uiBehaviorVerified': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--html', required=True, type=Path)
    parser.add_argument('--adapter', required=True, choices=['sandbox', 'docs'])
    parser.add_argument('--host-script', type=Path)
    parser.add_argument('--output', '--new', dest='output', type=Path, help='new work-copy path; must not already exist')
    parser.add_argument('--check', action='store_true', help='check source digest, resource bytes, order and boot without writing')
    args = parser.parse_args(argv)
    try:
        source = guard_path(args.html, 'input')
        text = source.read_bytes().decode('utf-8')
        shared = resources(Path(__file__).resolve().parent)
        host = guard_path(args.host_script, 'host bridge').read_bytes().decode('utf-8') if args.host_script else None
        if args.check:
            if args.output:
                raise ValueError('--check is read-only; omit --output')
            report = check(text, args.adapter, shared, host)
        else:
            if not args.output:
                raise ValueError('provide --output (or --new) for a new work copy; input is never overwritten')
            destination = guard_path(args.output, 'output')
            if destination == source:
                raise ValueError('output must differ from input')
            if destination.exists():
                raise ValueError('output already exists; choose a new work-copy path')
            if not destination.parent.is_dir():
                raise ValueError('output parent does not exist; create an authorized project directory first')
            result = embed(text, args.adapter, shared, host, source.name)
            report = check(result, args.adapter, shared, host)
            if not report['ok']:
                raise ValueError('generated resource check failed: ' + '; '.join(report['errors']))
            with destination.open('x', encoding='utf-8', newline='') as file:
                file.write(result)
            report.update(output=str(destination), outputSha256=digest(destination.read_bytes()), inputUnchanged=digest(source.read_bytes()) == digest(text.encode('utf-8')))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report['ok'] else 1
    except (OSError, UnicodeError, ValueError) as error:
        print(json.dumps({'ok': False, 'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
