"""Check what the package exposes. Skill choice by a model is tested separately."""
import importlib.util
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('validator', ROOT / 'scripts/validate_package.py')
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)

# These are the discovery descriptions shipped in 0.4.0, including English usage.
LEGACY = {
    'pm-define': '澄清产品想法、从访谈录音或文字提取待验证需求、起草或评审 PRD、核对需求变更与验收口径。Use for product discovery, requirements reviews and PRD updates. 仅产需求文本，已有原型的研发交付另由 pm-deliver 处理。',
    'pm-prototype': '把确认需求做成可交互原型，或迭代、验收已有原型与评审工作台，可结合操作录屏核对状态。Use for interactive prototypes, localized UI revisions and prototype review. 不接管生产服务实现。',
    'pm-deliver': '基于原型和有效决议整理研发交付、录屏证据、测试验收、埋点、交付资料问答或阶段复盘。Use for engineering handoffs, QA specifications and source-grounded questions about an existing prototype. 不从零设计产品。',
}


class RoutingCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {}
        for name in LEGACY:
            for leaf in ('SKILL.md', 'agents/openai.yaml'):
                path = Path('skills') / name / leaf
                cls.files[path] = (ROOT / path).read_text(encoding='utf-8')

    def check(self, texts):
        errors = []
        validator.check_skills(texts, texts, errors)
        return errors

    def test_old_and_new_descriptions_share_the_same_entry(self):
        self.assertEqual(set(LEGACY), validator.SKILLS)
        for name, cue in [('pm-define', '哪些先不动'), ('pm-prototype', '操作描述'),
                          ('pm-deliver', '旧测试')]:
            with self.subTest(name=name):
                doc = self.files[Path('skills') / name / 'SKILL.md']
                desc = validator.scalar(doc.split('---', 2)[1], 'description')
                self.assertIn(LEGACY[name], desc)
                self.assertIn(cue, desc)

    def test_default_prompts_still_name_only_their_own_skill(self):
        for name in LEGACY:
            ui = self.files[Path('skills') / name / 'agents/openai.yaml']
            prompt = validator.scalar(ui, 'default_prompt', '  ')
            self.assertEqual(re.findall(r'\$(pm-[a-z-]+)', prompt), [name])

    def test_explicit_only_policy_is_detected(self):
        self.assertEqual(self.check(self.files), [])
        for name in LEGACY:
            path = Path('skills') / name / 'agents/openai.yaml'
            disabled = self.files[path] + '\npolicy:\n  allow_implicit_invocation: false\n'
            with self.subTest(name=name):
                self.assertIn(f'implicit invocation disabled: {name}',
                              self.check({**self.files, path: disabled}))

    def test_invocation_policy_scope_and_indentation(self):
        path = Path('skills/pm-prototype/agents/openai.yaml')
        for policy, problem in [
            ('policy:\n    allow_implicit_invocation: false', 'implicit invocation disabled'),
            ('policy:\n    allow_implicit_invocation: true', None),
            ('other:\n  allow_implicit_invocation: false', None),
            ('policy: {allow_implicit_invocation: false}', 'invalid invocation policy'),
            ('policy:\n  allow_implicit_invocation: true\n  allow_implicit_invocation: false',
             'invalid invocation policy'),
        ]:
            with self.subTest(policy=policy):
                values = {**self.files, path: self.files[path] + '\n' + policy + '\n'}
                self.assertEqual(self.check(values), [f'{problem}: pm-prototype'] if problem else [])

    def test_disabled_model_or_manual_invocation_is_detected(self):
        for name in LEGACY:
            path = Path('skills') / name / 'SKILL.md'
            for field in ('disable-model-invocation: true', 'user-invocable: false'):
                with self.subTest(name=name, field=field):
                    disabled = self.files[path].replace('---\n', f'---\n{field}\n', 1)
                    self.assertIn(f'skill invocation disabled: {name}',
                                  self.check({**self.files, path: disabled}))

    def test_optional_project_instructions_cover_each_real_entry_once(self):
        guide = (ROOT / 'docs/project-routing.md').read_text(encoding='utf-8')
        routes = re.findall(r'^- `([^`]+)` ', guide, re.M)
        self.assertCountEqual(routes, LEGACY.keys())
        for name in routes:
            self.assertTrue((ROOT / 'skills' / name / 'SKILL.md').is_file())
