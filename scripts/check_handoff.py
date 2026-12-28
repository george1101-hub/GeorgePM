#!/usr/bin/env python3
"""Compare active GeorgePM Markdown tables. See docs/handoff-check.md."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HEADERS = {
    'requirements': ('REQ', 'AC'),
    'acceptance': ('AC', 'REQ', 'Given', 'When', 'Then'),
    'events': ('EP', 'REQ'),
    'coverage': ('REQ', 'AC', 'EP'),
    'delivery': ('REQ', 'AC', 'EP'),
}
EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'meeting-room'


def cells(line, where):
    line = line.strip()
    if not line.startswith('|') or not line.endswith('|'):
        raise ValueError(f'{where}: expected a single-line table row with outer pipes')
    return [v.strip().replace(r'\|', '|') for v in re.split(r'(?<!\\)\|', line[1:-1])]


def tables(name, text, required, optional=()):
    """Parse only explicitly marked tables outside Markdown code fences."""
    lines = text.splitlines()
    found, fence = {}, ''
    for index, line in enumerate(lines):
        if fence:
            if re.fullmatch(r' {0,3}' + fence[0] + '{' + str(len(fence)) + r',}\s*', line):
                fence = ''
            continue
        opening = re.match(r' {0,3}(`{3,}|~{3,})', line)
        if opening:
            fence = opening[1]
            continue
        if not line.strip().startswith('<!-- georgepm:'):
            continue
        at = f'{name}:{index+1}'
        match = re.fullmatch(r'<!-- georgepm:([a-z]+) -->', line.strip())
        if not match or match[1] not in (*required, *optional):
            raise ValueError(f'{at}: unsupported marker {line.strip()}')
        key = match[1]
        if key in found:
            raise ValueError(f'{at}: duplicate {key} table')
        start = index + 1
        while start < len(lines) and not lines[start].strip():
            start += 1
        if start + 2 >= len(lines):
            raise ValueError(f'{at}: incomplete {key} table')
        header = cells(lines[start], f'{name}:{start+1}')
        if len(set(header)) != len(header) or '' in header or set(HEADERS[key]) - set(header):
            raise ValueError(f'{name}:{start+1}: {key} needs unique headers including {HEADERS[key]}')
        dividers = cells(lines[start+1], f'{name}:{start+2}')
        if len(dividers) != len(header) or not all(re.fullmatch(':?-{3,}:?', x) for x in dividers):
            raise ValueError(f'{name}:{start+2}: invalid table separator')
        rows = found[key] = []
        for n in range(start + 2, len(lines)):
            if not lines[n].strip():
                break
            where = f'{name}:{n+1}'
            values = cells(lines[n], where)
            if len(values) != len(header):
                raise ValueError(f'{where}: expected {len(header)} columns, got {len(values)}')
            rows.append((where, dict(zip(header, values))))
        if not rows:
            raise ValueError(f'{at}: empty {key} table')
    for key in required:
        if key not in found:
            raise ValueError(f'{name}: missing {key} table')
    return found


def one(value, kind, where):
    if not re.fullmatch(kind + r'-[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*', value):
        raise ValueError(f'{where}: invalid {kind} ID {value!r}')
    return value


def many(value, kind, where):
    if value in ('', '-', '—'):
        return set()
    ids = [one(s.strip(), kind, where) for s in re.split('[,，、]', value)]
    if len(ids) != len(set(ids)):
        raise ValueError(f'{where}: duplicate ID in {value!r}')
    return set(ids)


def unique(rows, kind):
    result = {}
    for where, row in rows:
        key = one(row[kind], kind, where)
        if key in result:
            raise ValueError(f'{where}: duplicate {key}, first at {result[key][0]}')
        result[key] = where, row
    return result


def compare(expected, actual, where, errors):
    for problem, diff in (('missing', expected - actual), ('unexpected', actual - expected)):
        if diff:
            errors.append(f'{where}: {problem} {", ".join(sorted(diff))}')


def inspect_handoff(documents):
    """Accept one to three (filename, text) pairs in workflow order."""
    if not 1 <= len(documents) <= 3:
        raise ValueError('expected PRD [prototype [delivery]]')
    source, *rest = documents
    prd = tables(*source, ('requirements', 'acceptance'), ('events',))
    stages = [('prd', prd)]
    requirements = unique(prd['requirements'], 'REQ')
    acceptance = unique(prd['acceptance'], 'AC')
    events = unique(prd.get('events', []), 'EP')
    links = {req: set() for req in requirements}
    errors = []
    for key, (at, row) in {**acceptance, **events}.items():
        parent = one(row['REQ'], 'REQ', at)
        if parent not in links:
            errors.append(f'{at}: {key} references unknown {parent}')
        else:
            links[parent].add(key)
        if key in acceptance and any(row[k] in ('', '-', '—') for k in ('Given', 'When', 'Then')):
            errors.append(f'{at}: incomplete Given/When/Then for {key}')
    for req, (at, row) in requirements.items():
        claimed = many(row['AC'], 'AC', at)
        if not claimed:
            errors.append(f'{at}: {req} has no AC')
        compare(links[req] & acceptance.keys(), claimed, f'{at}: {req}', errors)

    for (name, text), stage in zip(rest, ('coverage', 'delivery')):
        needed = (stage,) if stage == 'coverage' else (stage, 'acceptance')
        doc = tables(name, text, needed)
        stages.append((stage, doc))
        seen = {}
        for at, row in doc[stage]:
            req = one(row['REQ'], 'REQ', at)
            if req not in links:
                errors.append(f'{at}: unknown {req}')
                continue
            refs = many(row['AC'], 'AC', at) | many(row['EP'], 'EP', at)
            if not refs:
                errors.append(f'{at}: {req} has no AC or EP')
            for item in sorted(refs - links[req]):
                errors.append(f'{at}: {item} not defined for {req}')
            seen.setdefault(req, set()).update(refs)
        compare(links.keys(), seen.keys(), name, errors)
        for req, refs in seen.items():
            compare(links[req], refs, f'{name}: {req}', errors)
        if stage == 'delivery':
            inherited = unique(doc['acceptance'], 'AC')
            compare(acceptance.keys(), inherited.keys(), f'{name}: acceptance', errors)
            for key, (at, row) in inherited.items():
                if key in acceptance:
                    original, fields = acceptance[key]
                    for field in ('REQ', 'Given', 'When', 'Then'):
                        if row[field] != fields[field]:
                            errors.append(f'{at}: {key} changed {field} vs {original}')
    counts = {'REQ': len(requirements), 'AC': len(acceptance), 'EP': len(events)}
    return errors, counts, stages, {**requirements, **acceptance, **events}


def check(documents):
    """Keep the original two-value API for callers that only need validation."""
    errors, counts, _, _ = inspect_handoff(documents)
    return errors, counts


def trace_rows(target, stages, definitions):
    """Return current source and consumer rows, including conflicting references."""
    if target not in definitions:
        raise ValueError(f'unknown source ID: {target}')
    owner = definitions[target][1]['REQ']
    kind = target.split('-', 1)[0]
    rows = []
    for stage, doc in stages:
        for table, entries in doc.items():
            for at, row in entries:
                if kind == 'REQ':
                    match = row['REQ'] == target
                elif table == 'requirements':
                    match = row['REQ'] == owner or (
                        kind == 'AC' and target in many(row['AC'], kind, at))
                elif table in ('coverage', 'delivery'):
                    match = target in many(row[kind], kind, at)
                else:
                    match = HEADERS[table][0] == kind and row[kind] == target
                if match:
                    rows.append({'stage': stage, 'table': table, 'at': at, 'fields': row})
    return {'id': target, 'requirement': owner, 'rows': rows}


def changes_since(previous, current):
    """Compare marked PRD fields by stable ID without exporting document text."""
    changes = []
    for key in sorted(previous.keys() | current.keys()):
        before, old = previous.get(key, (None, {}))
        after, new = current.get(key, (None, {}))
        if before and after:
            fields = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
            if key.startswith('REQ-') and 'AC' in fields:
                if many(old['AC'], 'AC', before) == many(new['AC'], 'AC', after):
                    fields.remove('AC')
            if not fields:
                continue
            action = 'modified'
        else:
            action, fields = ('removed' if before else 'added'), []
        changes.append({'id': key, 'change': action, 'fields': fields,
                        'before': before, 'after': after})
    return changes


def read_document(path):
    raw = path.read_bytes()
    return (path.name, raw.decode('utf-8-sig')), {
        'file': path.name, 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='*', type=Path, help='PRD [prototype [delivery]]')
    parser.add_argument('--example', action='store_true', help='check the bundled meeting-room example')
    parser.add_argument('--trace', metavar='ID',
                        help='show source and matching table rows for a REQ, AC or EP (includes text)')
    parser.add_argument('--baseline', type=Path, metavar='PREVIOUS_PRD',
                        help='report changed fields and IDs against an earlier marked PRD')
    args = parser.parse_args()
    if args.example and args.files:
        parser.error('choose --example or your own files')
    if args.example:
        args.files = [EXAMPLE / f'stage{n}-{kind}.md'
                      for n, kind in enumerate(('prd', 'contract', 'delivery'), 1)]
    if not 1 <= len(args.files) <= 3:
        parser.error('supply PRD [prototype [delivery]] or --example')
    documents, files, counts, errors, detail = [], [], {}, [], {}
    try:
        for path in args.files:
            document, info = read_document(path)
            files.append(info)
            documents.append(document)
        errors, counts, stages, definitions = inspect_handoff(documents)
        if args.baseline:
            previous, info = read_document(args.baseline)
            issues, _, _, original = inspect_handoff([previous])
            if issues:
                errors.extend('baseline: ' + issue for issue in issues)
            else:
                detail['baseline'] = {**info, 'changes': changes_since(original, definitions)}
        if args.trace is not None:
            detail['trace'] = trace_rows(args.trace, stages, definitions)
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
    print(json.dumps({'result': 'FAIL' if errors else 'PASS', 'files': files,
                      'counts': counts, 'errors': errors, **detail}, ensure_ascii=False, indent=2))
    return int(bool(errors))


if __name__ == '__main__':
    sys.exit(main())
