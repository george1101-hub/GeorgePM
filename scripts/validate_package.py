#!/usr/bin/env python3
"""Read-only package checks. No network, installation, or service writes."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlparse

SKILLS = {'pm-define', 'pm-prototype', 'pm-deliver'}
REQUIRED_RESOURCES = (
    'scripts/check_handoff.py',
    'docs/handoff-check.md',
    'docs/project-routing.md',
    'examples/meeting-room/demo.html',
    'examples/meeting-room/booking.mp4',
    'examples/meeting-room/stage1-prd.md',
    'examples/meeting-room/previous-prd.md',
    'examples/meeting-room/stage2-contract.md',
    'examples/meeting-room/stage3-delivery.md',
    'skills/pm-prototype/assets/mobile-preview-frame.css',
    'skills/pm-prototype/references/workbench-shell-contract.json',
    'skills/pm-prototype/references/scroll-isolation.md',
    'skills/pm-prototype/references/mobile-preview-chrome.md',
    'skills/pm-prototype/references/visual-rule-audit.md',
    'skills/pm-prototype/references/visual-rule-audit.schema.json',
    'skills/pm-prototype/scripts/audit-stage2-workbench.mjs',
    'skills/pm-prototype/assets/annotation-pointer/integration.md',
    'skills/pm-prototype/assets/annotation-pointer/annotation-pointer.js',
    'skills/pm-prototype/assets/annotation-pointer/annotation-pointer.css',
    'skills/pm-prototype/assets/annotation-pointer/annotation-adapters.js',
    'skills/pm-prototype/assets/annotation-pointer/embed_annotations.py',
    'skills/pm-deliver/assets/reading-boundary.css',
)

MARKETS = {
    '.agents/plugins/marketplace.json': {'source': 'local', 'path': './'},
    '.claude-plugin/marketplace.json': './',
}
TEXT_TYPES = {'.md', '.json', '.yaml', '.yml', '.py', '.mjs', '.js', '.css', '.html', '.svg', '.txt'}


def inventory(root, errors):
    """Index actual package members before following any declared references."""
    files, texts = {}, {}

    def unreadable(exc):
        rel = Path(exc.filename).relative_to(root) if exc.filename else '.'
        errors.append(f'unreadable directory: {rel}')

    for directory, dirs, names in os.walk(root, onerror=unreadable):
        for name in sorted(dirs + names):
            path = Path(directory) / name
            rel = path.relative_to(root)
            if name in {'.git', '.test-work', '__pycache__'}:
                if name in dirs:
                    dirs.remove(name)
                continue
            if path.is_symlink():
                errors.append(f'symlink: {rel}')
                continue
            if name.startswith(('.env', 'private_')) or name in {'auth.json', '.DS_Store'} or path.suffix == '.jsonl':
                errors.append(f'forbidden file: {rel}')
                if name in dirs:
                    dirs.remove(name)
                continue
            if name in dirs:
                continue
            try:
                if not path.is_file():
                    errors.append(f'not a regular file: {rel}')
                    continue
                files[rel] = path.stat().st_size
                if path.suffix.lower() in TEXT_TYPES:
                    texts[rel] = path.read_text(encoding='utf-8')
            except UnicodeError:
                errors.append(f'non UTF-8 source: {rel}')
            except OSError:
                errors.append(f'unreadable file: {rel}')
    return files, texts


def scalar(block, key, indent=''):
    """Read one unambiguous single-line field in the package's YAML subset."""
    values = re.findall(rf'^{indent}{key}:[ \t]+(.*)$', block, re.M)
    if len(values) != 1:
        return ''
    value = values[0].strip()
    if value.startswith(('"', "'")):
        return value[1:-1].strip() if len(value) >= 2 and value.endswith(value[0]) else ''
    value = re.split(r'(?:^|\s)#', value, maxsplit=1)[0].strip()
    return '' if value.lower() in {'null', '~', '|', '>'} else value


def check_policy(ui, name, errors):
    """Accept the default or a single block policy in this package's YAML subset."""
    rows = [line for line in ui.splitlines()
            if line.strip() and not line.lstrip().startswith('#')]
    starts = [i for i, line in enumerate(rows) if re.match(r'^policy[ \t]*:', line)]
    if not starts:
        return
    if len(starts) != 1 or not re.fullmatch(r'policy[ \t]*:[ \t]*(?:#.*)?', rows[starts[0]]):
        errors.append(f'invalid invocation policy: {name}')
        return
    block = []
    for row in rows[starts[0] + 1:]:
        if not row.startswith(' '):
            break
        block.append(row)
    # No inline mappings, nested policies or ambiguous duplicate values.
    value = re.fullmatch(r' +allow_implicit_invocation[ \t]*:[ \t]*(true|false)[ \t]*(?:#.*)?',
                         block[0], re.I) if len(block) == 1 else None
    if not value:
        errors.append(f'invalid invocation policy: {name}')
    elif value[1].lower() == 'false':
        errors.append(f'implicit invocation disabled: {name}')


def check_skills(files, texts, errors):
    found = {p.parent.name for p in files if p.match('skills/*/SKILL.md') and len(p.parts) == 3}
    if found != SKILLS:
        errors.append(f'invalid skill set: {sorted(found)}')
    for name in sorted(SKILLS):
        path = Path('skills') / name / 'SKILL.md'
        if path not in files:
            errors.append(f'missing skill: {name}')
            continue
        front = re.match(r'\A---\n(.*?)\n---(?:\n|$)', texts.get(path, ''), re.S)
        if not front or scalar(front[1], 'name') != name or not scalar(front[1], 'description'):
            errors.append(f'invalid skill frontmatter: {name}')
        ui = texts.get(path.parent / 'agents/openai.yaml', '')
        blocks = re.findall(r'^interface:[ \t]*\n((?:[ \t]+[^\n]*(?:\n|$))*)', ui, re.M)
        block = blocks[0] if len(blocks) == 1 else ''
        prompt = scalar(block, 'default_prompt', '  ')
        if (not scalar(block, 'display_name', '  ') or not scalar(block, 'short_description', '  ')
                or not re.search(rf'\${re.escape(name)}(?![A-Za-z0-9_-])', prompt)):
            errors.append(f'missing or invalid UI invocation metadata: {name}')
        # The package supports manual and automatic selection on both hosts.
        # As with the other metadata checks, use the single-line YAML subset.
        if front and (scalar(front[1], 'disable-model-invocation').lower() == 'true'
                      or scalar(front[1], 'user-invocable').lower() == 'false'):
            errors.append(f'skill invocation disabled: {name}')
        check_policy(ui, name, errors)


def check_artwork(interface, files, errors):
    if not isinstance(interface, dict):
        errors.append('invalid Codex interface')
        return
    for key in ('logo', 'composerIcon', 'screenshots'):
        if key not in interface:
            continue
        refs = interface[key] if key == 'screenshots' else [interface[key]]
        if not isinstance(refs, list):
            errors.append(f'invalid Codex {key} list')
            continue
        for index, ref in enumerate(refs):
            if (not isinstance(ref, str) or not ref.startswith('./')
                    or '..' in Path(ref).parts or not files.get(Path(ref))):
                errors.append(f'invalid or missing Codex artwork: {key}[{index}]')


def check_manifests(files, texts, errors):
    data = {}
    for rel, text in texts.items():
        if rel.suffix == '.json':
            try:
                data[rel] = json.loads(text)
            except (ValueError, RecursionError) as exc:
                errors.append(f'invalid JSON {rel}: {type(exc).__name__}')

    def load(rel):
        value = data.get(Path(rel))
        if not isinstance(value, dict):
            errors.append(f'missing or invalid manifest object: {rel}')
            return {}
        return value

    portable = load('plugin.json')
    if portable.get('$schema') != 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json':
        errors.append('invalid portable plugin schema')
    # This package keeps presentation settings in one compatibility overlay.
    if 'extensions' in portable:
        errors.append('unexpected portable extensions; check for shadowed Codex metadata')
    a = load('.codex-plugin/plugin.json')
    b = load('.claude-plugin/plugin.json')
    for key in ('name', 'version', 'description', 'author', 'repository', 'license'):
        if not portable.get(key) or portable[key] != a.get(key) or portable[key] != b.get(key):
            errors.append(f'manifest mismatch: {key}')
    if a.get('skills') != b.get('skills'):
        errors.append('manifest mismatch: skills')
    if a.get('name') != 'georgepm' or a.get('skills') != './skills/':
        errors.append('invalid plugin identity/skills path')
    version = a.get('version')
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        errors.append('invalid version')
    if a.get('license') != 'MIT' or not files.get(Path('LICENSE')):
        errors.append('missing/inconsistent license')
    check_artwork(a.get('interface'), files, errors)
    for rel, source in MARKETS.items():
        market = load(rel)
        plugins = market.get('plugins')
        if (market.get('name') != 'georgepm-marketplace' or not isinstance(plugins, list)
                or len(plugins) != 1 or not isinstance(plugins[0], dict)):
            errors.append(f'invalid marketplace: {rel}')
            continue
        plugin = plugins[0]
        if plugin.get('name') != 'georgepm':
            errors.append(f'invalid marketplace identity: {rel}')
        if rel == '.claude-plugin/marketplace.json' and plugin.get('version') != version:
            errors.append(f'marketplace version mismatch: {rel}')
        if plugin.get('source') != source:
            errors.append(f'invalid marketplace path: {rel}')


def check_texts(root, files, texts, errors):
    # Compare paths with the inventory instead of opening links outside the package.
    members = set(files)
    for rel in files:
        members.update(rel.parents)
    for rel, content in texts.items():
        if re.search(r'/(?:Users|home)/[^/\s"\')]+|/Volumes/\d+/', content):
            errors.append(f'personal absolute path: {rel}')
        if re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----', content):
            errors.append(f'possible secret: {rel}')
        if rel.suffix.lower() != '.md':
            continue
        # Only inline Markdown file links; not a full Markdown parser or URL checker.
        content = re.sub(r'```.*?```', '', content, flags=re.S)
        for raw in re.findall(r'\[[^\]]*\]\(([^)]+)\)', content):
            target = raw.strip().strip('<>')
            try:
                parsed = urlparse(target)
            except ValueError:
                errors.append(f'invalid link: {rel}')
                continue
            if parsed.scheme or not parsed.path:
                continue
            dest = Path(os.path.normpath(root / rel.parent / unquote(parsed.path)))
            if not dest.is_relative_to(root):
                errors.append(f'outside package: {rel} -> {target}')
            elif dest.relative_to(root) not in members:
                errors.append(f'missing link: {rel} -> {target}')


def validate(root):
    root = Path(root).resolve()
    errors = []
    files, texts = inventory(root, errors)
    check_manifests(files, texts, errors)
    for rel in REQUIRED_RESOURCES:
        if not files.get(Path(rel)):
            errors.append(f'missing required resource: {rel} (absent or empty)')
    check_skills(files, texts, errors)
    check_texts(root, files, texts, errors)
    return sorted(errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    errors = validate(args.root)
    print(json.dumps({'result':'FAIL' if errors else 'PASS','errors':errors}, ensure_ascii=False, indent=2))
    return 1 if errors else 0

if __name__ == '__main__':
    sys.exit(main())
