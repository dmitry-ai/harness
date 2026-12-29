# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.Enforcement import Enforcement as ArchEnforcement
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
from Df.Harness.lib.lite_lease import dfh_resolve_effective_turns_dir, dfh_resolve_turn_lite_lease, dfh_same_turns_root
from agent_tools.arch.catalog import catalog_pattern_names, load_pattern_catalog, lookup_pattern
from agent_tools.arch.evaluator import check_runner_architecture
from agent_tools.arch.spec import extract_arch_specs, extract_declared_participants, validate_arch_spec_markdown
from agent_tools.arch.triggers import classify_code_change_trigger, extract_code_symbols
from agent_tools.gates import run_answer_gates
from agent_tools.issues.linter import IssueMarkdownLinter, _check_arch_policy
import json
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T24(unittest.TestCase):
	_CONV_A = '11111111-1111-4111-8111-111111111111'
	_FOREIGN = '99999999-9999-4999-8999-999999999999'
	_ISSUE_A = 'https://github.com/dmitry-ai/harness/issues/546'
	_ISSUE_B = 'https://github.com/dmitry-ai/harness/issues/806'
	_OTHER = 'https://github.com/dmitry-ai/harness/issues/807'
	_PARENT = '37a8a8ab-d952-4980-a171-b9d6b9d4e483'
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertTrue(FindingScopeSpecification.target_matches('\ua616/data/worktrees/wt-547/scripts/Df/Harness/Arch/ReviewStore.py', 'scripts/Df/Harness/Arch/ReviewStore.py'))
		self.assertTrue(FindingScopeSpecification.target_matches('_/\ua616/data/worktrees/wt-547/scripts/harness.py', 'scripts/harness.py'))
		self.assertFalse(FindingScopeSpecification.target_matches('scripts/harness.py', 'other/harness.py'))
		self.assertTrue(FindingScopeSpecification.target_matches('harness.py', 'other/harness.py'))
		self.assertFalse(FindingScopeSpecification.target_matches('\ua616/data/scratch/runtime.json', 'runtime.json'))
		self.assertFalse(FindingScopeSpecification.target_matches('.agents/runtime.json', 'runtime.json'))
		self.assertTrue(FindingScopeSpecification.target_matches('\u2c0f/\u227b/\u2655/\u26ef/runtime.json', 'runtime.json'))
		self.assertFalse(FindingScopeSpecification.target_matches('\u2c0f/\u227b/\u2655/\u26ef/runtime.json', 'sub/runtime.json'))
		self.assertTrue(FindingScopeSpecification.target_matches('Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package', 'scripts/Df/Harness/Arch/ReviewStore.py'))
		self.assertTrue(FindingScopeSpecification.target_matches('Df.Harness.Arch.ReviewStore.prepare_package', 'scripts/Df/Harness/Arch/ReviewStore.py'))
		for tok in ('e.g.', 'github.com', 'State.HALF_OPEN', 'index.html', '1.2.3', 'self.value', 'README.rst'):
			self.assertFalse(FindingScopeSpecification.target_matches(tok, 'scripts/e.py'))
			self.assertFalse(FindingScopeSpecification.target_matches(tok, 'scripts/State.py'))
			self.assertFalse(FindingScopeSpecification.target_matches(tok, 'scripts/github.py'))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			f_mod = {'issue_url': T24._ISSUE_A, 'parent_id': T24._CONV_A, 'subject_kind': 'design', 'target': 'scripts/Df/Harness/Arch/DispatchAborter.py', 'target_repo': None}
			f_wt = {'issue_url': T24._ISSUE_A, 'parent_id': T24._CONV_A, 'subject_kind': 'design', 'target': '\ua616/data/worktrees/wt-a/scripts/Df/Harness/Arch/DispatchAborter.py', 'target_repo': str(root / 'wt-a')}
			f_empty = {'issue_url': T24._ISSUE_A, 'parent_id': T24._CONV_A, 'subject_kind': 'design', 'target': '', 'target_repo': None}
			self.assertFalse(FindingScopeSpecification.applies_to_write(f_mod, T24._CONV_A, 'scripts/Df/Harness/Text/Browser/GuardedCdp.py', True, {}, repo_root=root / 'wt-b'))
			self.assertTrue(FindingScopeSpecification.applies_to_write(f_mod, T24._CONV_A, 'scripts/Df/Harness/Arch/DispatchAborter.py', True, {}, repo_root=root / 'wt-b'))
			self.assertFalse(FindingScopeSpecification.applies_to_commit(f_mod, None, ['scripts/Df/Harness/Text/Browser/GuardedCdp.py'], {}, repo_root=root / 'wt-b'))
			self.assertTrue(FindingScopeSpecification.applies_to_commit(f_mod, None, ['scripts/Df/Harness/Arch/DispatchAborter.py'], {}, repo_root=root / 'wt-b'))
			self.assertFalse(FindingScopeSpecification.applies_to_commit(f_wt, None, ['scripts/Df/Harness/Text/Browser/GuardedCdp.py'], {}, repo_root=root / 'wt-b'))
			self.assertTrue(FindingScopeSpecification.applies_to_commit(f_empty, None, ['scripts/Df/Harness/Text/Browser/GuardedCdp.py'], {}, repo_root=root / 'wt-b'))
			self.assertTrue(FindingScopeSpecification.is_superseded_by_rejection(f_wt, {'issue_url': T24._ISSUE_A, 'subject_kind': 'design', 'subject_sha256': 'new', 'target_repo': None}, T24._CONV_A, {}))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			t_launcher, target_proj = (root / '\ua616/data/turns', root / 'target-proj')
			t_target = target_proj / '\ua616/data/turns'
			T24._seed_turn_and_lease(t_launcher, T24._CONV_A, 'tk-old', status='open', start_step=1, updated_at='2026-12-05T01:00:00+00:00')
			T24._seed_turn_and_lease(t_launcher, T24._CONV_A, 'tk-handed', status='handed_off', start_step=5, updated_at='2026-12-05T02:00:00+00:00', enable_lite=False, handoff=target_proj)
			T24._seed_turn_and_lease(t_target, T24._CONV_A, 'tk-open', status='open', start_step=5, updated_at='2026-12-05T02:01:00+00:00')
			eff_dir, latest = dfh_resolve_effective_turns_dir(root, T24._CONV_A)
			self.assertEqual((t_target.resolve(), 'tk-open'), (eff_dir.resolve(), latest['key']))
			self.assertTrue(dfh_same_turns_root(t_target, root, conversation_id=T24._CONV_A))
			self.assertIsNotNone(dfh_resolve_turn_lite_lease(t_target, T24._CONV_A, 'tk-open', allow_prepared=False, require_on_disk_turn=True))
			T24._seed_turn_and_lease(t_target, T24._CONV_A, 'tk-prep', status='prepared', start_step=9, updated_at='2026-12-05T03:00:00+00:00')
			self.assertIsNone(dfh_resolve_turn_lite_lease(t_target, T24._CONV_A, 'tk-prep', allow_prepared=False, require_on_disk_turn=True))
			self.assertIsNotNone(dfh_resolve_turn_lite_lease(t_target, T24._CONV_A, 'tk-prep', allow_prepared=True, require_on_disk_turn=True))
			T24._seed_turn_and_lease(t_target, T24._CONV_A, 'tk-conf', status='conflict', start_step=12, updated_at='2026-12-05T04:00:00+00:00')
			self.assertIsNone(dfh_resolve_turn_lite_lease(t_target, T24._CONV_A, 'tk-conf', allow_prepared=True, require_on_disk_turn=True))
			with patch('Df.Harness.lib.lite_lease._load_disk_turn_state', side_effect=AssertionError('must not probe disk')):
				self.assertIsNone(dfh_resolve_turn_lite_lease(t_target, T24._CONV_A, '../outside', allow_prepared=True, require_on_disk_turn=True))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt_old, wt_new = ((base / '\ua616/data/worktrees/wt-old').as_posix(), (base / '\ua616/data/worktrees/wt-new').as_posix())
			f_mod = T24._finding(wt_old, 'scripts/Df/Harness/Completion/CompactionHashVerifier.py')
			f_rev = T24._finding(wt_old, 'scripts/Df/Harness/Gate/BulkSourceReadGate.py')
			idx = {'approved_subjects': {'abc123': {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'parent_id': T24._PARENT, 'recorded_at': '2026-12-22T02:00:00+00:00', 'target_repo': wt_new, 'unified_design': True}}, 'open_findings': [f_mod, f_rev]}
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx, f_mod))
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx, f_rev))
			self.assertEqual([], ArchEnforcement.blocking_findings(idx, conversation_id=T24._PARENT))
			self.assertFalse(DesignProxyEvaluator._DesignProxyEvaluator__has_blocking_issue_finding(idx, T24._ISSUE_B))
			ReviewIndexRepository.locked_update(base, lambda d: (d.update(idx), True))
			status = ReviewStore.inspect_status(base, parent_id=T24._PARENT)
			self.assertTrue(status['valid'])
			self.assertEqual([], status['blocking_findings'])
			pkg = {'issue_url': T24._ISSUE_B, 'subject_kind': 'code_diff', 'subject_sha256': 'abc123', 'target_repo': wt_new}
			self.assertTrue(FindingScopeSpecification.is_superseded_by_approval(f_rev, pkg, T24._PARENT, {'scripts/Df/Harness/Completion/CompactionHashVerifier.py'}, {}, roots=(base,)))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt_live = base / '\ua616/data/worktrees/wt-live'
			wt_live.mkdir(parents=True)
			wt_dead, wt_new = ((base / '\ua616/data/worktrees/wt-dead').as_posix(), (base / '\ua616/data/worktrees/wt-new').as_posix())
			f_live = T24._finding(wt_live.as_posix(), 'scripts/a.py')
			f_dead = T24._finding(wt_dead, 'scripts/a.py', recorded_at='2026-12-22T03:00:00+00:00')
			f_main = T24._finding((base / 'main_repo').as_posix(), 'scripts/a.py')
			cases = (
				(f_live, {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'parent_id': T24._PARENT, 'recorded_at': '2026-12-22T04:00:00+00:00', 'target_repo': wt_new}),
				(f_dead, {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'parent_id': T24._PARENT, 'recorded_at': '2026-12-22T02:00:00+00:00', 'target_repo': wt_new}),
				(f_dead, {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'parent_id': T24._FOREIGN, 'recorded_at': '2026-12-22T04:00:00+00:00', 'target_repo': wt_new}),
				(f_dead, {'issue_url': T24._OTHER, 'kind': 'code_diff', 'parent_id': T24._PARENT, 'recorded_at': '2026-12-22T04:00:00+00:00', 'target_repo': wt_new}),
				(f_main, {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'parent_id': T24._PARENT, 'recorded_at': '2026-12-22T04:00:00+00:00', 'target_repo': wt_new}),
			)
			for fnd, appr in cases:
				self.assertEqual(1, len(ArchEnforcement.blocking_findings({'approved_subjects': {'s': appr}, 'open_findings': [fnd]}, conversation_id=T24._PARENT)))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt_old, wt_new = ((base / '\ua616/data/worktrees/wt-old').as_posix(), (base / '\ua616/data/worktrees/wt-new').as_posix())
			idx_base = {'approved_subjects': {'s1': {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'parent_id': T24._PARENT, 'recorded_at': '2026-12-22T04:00:00+00:00', 'target_repo': wt_new}}}
			self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, T24._finding(wt_old, 'scripts/a.py', parent_id=None)))
			self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, T24._finding(wt_old, 'scripts/a.py', recorded_at=None)))
			f_leg = T24._finding(wt_old, 'scripts/a.py')
			idx_leg = {'approved_subjects': {'s2': {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'recorded_at': '2026-12-22T04:00:00+00:00', 'review_id': 'rev-1', 'target_repo': wt_new}}, 'reviews': [{'parent_id': T24._PARENT, 'review_id': 'rev-1'}]}
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_leg, f_leg))
			self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, T24._finding(f'{base.as_posix()}/\ua616/data/worktrees/wt-x/../../../escaped', 'scripts/a.py')))
			with patch('Df.Harness.Arch.SiblingSupersessionSpecification.os.path.lexists', return_value=True):
				self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, f_leg))
			with patch('Df.Harness.Arch.SiblingSupersessionSpecification.dfh_is_linked', return_value=True):
				self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, f_leg))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		cat = load_pattern_catalog()
		self.assertEqual(1, cat['schema_version'])
		self.assertTrue({'Chain of Responsibility', 'Proxy'}.issubset(catalog_pattern_names(catalog=cat)))
		self.assertEqual(('Proxy', 'Structural'), (lookup_pattern('**Protection Proxy**', catalog=cat)['name'], lookup_pattern('**Protection Proxy**', catalog=cat)['category']))
		self.assertEqual('Memento', lookup_pattern('Memento / Immutable Snapshot', catalog=cat)['name'])
		self.assertIsNone(lookup_pattern('MadeUpQuantumPattern', catalog=cat))
		old_s, new_s = ('def add(a, b):\n\treturn a + b\n', 'def add(a, b):\n\treturn int(a) + int(b)\n')
		self.assertFalse(classify_code_change_trigger('scripts/agent_tools/helper.py', old_s, new_s)['triggered'])
		new_cls = 'import agent_tools.runtime\nfrom .catalog import load_pattern_catalog\nclass PolicyEngine:\n\tasync def fetch(self):\n\t\treturn 1\n\tdef run(self):\n\t\treturn load_pattern_catalog()\n'
		tr_cls = classify_code_change_trigger('scripts/agent_tools/policy.py', old_s, new_cls)
		self.assertTrue(tr_cls['triggered'] and 'PolicyEngine' in tr_cls['added_classes'] and 'agent_tools.runtime' in tr_cls['added_cross_imports'])
		self.assertTrue(classify_code_change_trigger('scripts/agent_tools/gates/answer_checks.py', 'X = 1\n', 'X = 2\n')['triggered'])
		self.assertTrue(classify_code_change_trigger('scripts/agent_tools/a.py', old_s, new_s, changed_prod_files=['scripts/agent_tools/a.py', 'scripts/agent_tools/b.py'])['triggered'])
		self.assertFalse(classify_code_change_trigger('tests/21\u201340/24.py', None, new_cls)['triggered'])
		syms = extract_code_symbols(new_cls, rel_path='scripts/agent_tools/policy.py')
		self.assertTrue('PolicyEngine' in syms['classes'] and {'fetch', 'run'}.issubset(syms['functions']))
		self.assertIn('WidgetProxy', extract_code_symbols('export class WidgetProxy { render() { return 1; } }\n', rel_path='web/proxy.js')['classes'])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		valid_en = '- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** Swap validation algorithms.\n- **Participants:** `SpecValidator`, `IdiomValidator`\n- **Collaboration:** Dispatcher selects a validator.\n- **Consequences:** Easy extension.\n'
		res_en = validate_arch_spec_markdown(valid_en, require_full_fields=True)
		self.assertTrue(res_en['valid'] and ['Strategy'] == res_en['patterns'])
		self.assertIn('SpecValidator', extract_declared_participants(extract_arch_specs(valid_en)))
		valid_ru = '- **\u041f\u0430\u0442\u0442\u0435\u0440\u043d:** \u041f\u043e\u0441\u0440\u0435\u0434\u043d\u0438\u043a (Mediator)\n- **\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f:** Behavioral\n- **\u041d\u0430\u0437\u043d\u0430\u0447\u0435\u043d\u0438\u0435:** \u0418\u0437\u043e\u043b\u0438\u0440\u043e\u0432\u0430\u0442\u044c \u0430\u0433\u0435\u043d\u0442\u0430.\n- **\u0423\u0447\u0430\u0441\u0442\u043d\u0438\u043a\u0438:** `ReviewStore`, `ArchAuditor`\n- **\u0412\u0437\u0430\u0438\u043c\u043e\u0434\u0435\u0439\u0441\u0442\u0432\u0438\u0435:** \u0425\u0440\u0430\u043d\u0438\u043b\u0438\u0449\u0435 \u043f\u0440\u043e\u0432\u0435\u0440\u044f\u0435\u0442 \u043f\u043e\u0434\u043f\u0438\u0441\u044c.\n- **\u041f\u043e\u0441\u043b\u0435\u0434\u0441\u0442\u0432\u0438\u044f:** \u0418\u0441\u043a\u043b\u044e\u0447\u0451\u043d \u0441\u0433\u043e\u0432\u043e\u0440.\n'
		res_ru = validate_arch_spec_markdown(valid_ru, require_full_fields=True)
		self.assertTrue(res_ru['valid'] and ['Mediator'] == res_ru['patterns'])
		valid_id = '- **idiom_exception:** Strategy\n- **Native Construct:** Python first-class callable functions in a dispatch dict\n- **Rationale:** Wrapping pure functions in single-method GoF Strategy classes adds boilerplate without polymorphic state.\n- **Participants:** `answer_checks.ANSWER_GATES`, `_architecture_messages`\n'
		self.assertEqual(1, len(validate_arch_spec_markdown(valid_id, require_full_fields=True)['idiom_exceptions']))
		bad_cases = (
			('UNRECOGNIZED_ARCH_PATTERN', '- **Pattern:** CosmicMagicPattern\n- **Category:** Behavioral\n- **Intent:** x\n- **Participants:** `Foo`\n- **Collaboration:** y\n- **Consequences:** z\n'),
			('MISMATCHED_ARCH_CATEGORY', '- **Pattern:** Strategy\n- **Category:** Creational\n- **Intent:** x\n- **Participants:** `Foo`\n- **Collaboration:** y\n- **Consequences:** z\n'),
			('INCOMPLETE_ARCH_SPEC_FIELDS', '- **Pattern:** Strategy\n- **Category:** Behavioral\n'),
			('INVALID_IDIOM_EXCEPTION', '- **idiom_exception:** Strategy\n- **Native Construct:** closure\n- **Rationale:** short\n'),
		)
		for code, md in bad_cases:
			res = validate_arch_spec_markdown(md, require_full_fields=True)
			self.assertFalse(res['valid'])
			self.assertIn(code, {i['code'] for i in res['issues']})
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		bad_resp = '# 1. M-1. New modular pipeline\n\nCreate `scripts/agent_tools/router.py` with class `TaskRouter`, add a new `PreToolUse` gate in `gates/router.py`, and register CLI handlers in `cli_registry.py`.  \n'
		issues_b, chk_b = run_answer_gates({**T24._base_answer_ctx(), 'response': bad_resp})
		self.assertFalse(chk_b['architecture'])
		self.assertIn('architecture', [it['gate_id'] for it in issues_b])
		good_resp = bad_resp + 'Pattern: **Chain of Responsibility** (`Behavioral`).  \nIntent: decouple gate handlers cleanly.  \nParticipants: `TaskRouter`, `gates/router.py`, `cli_registry.py`.  \nCollaboration: handlers run in priority order until one rejects.  \nConsequences: open-closed extension with linear pass cost.  \n'
		self.assertEqual([], run_answer_gates({**T24._base_answer_ctx(), 'response': good_resp})[0])
		self.assertEqual([], run_answer_gates({**T24._base_answer_ctx(), 'response': 'The fix passed all 12 tests cleanly.  \n'})[0])
		with tempfile.TemporaryDirectory() as td:
			failed: list[tuple[str, str]] = []
			runner = SimpleNamespace(blocked_report=False, failed=failed, response='## Architecture\nAdd new module `scripts/agent_tools/foo.py` with class `FooEngine` and wire into `gates/__init__.py`.\n', root=Path(td).resolve(), turn={}, value={}, _fail_gate=lambda g, d: failed.append((g, d)))
			check_runner_architecture(runner)
			self.assertFalse(runner.value['arch_audit_check']['verified'])
			self.assertEqual('architecture', failed[0][0])
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		linter, direct = (IssueMarkdownLinter(), [])
		bad_issue = '## Problem\nNeed a new routing subsystem.\n\n## Architecture\nCreate `scripts/agent_tools/router.py` with class `TaskRouter` and hook into `gates/__init__.py` and `cli_registry.py`.\n'
		self.assertIn('MISSING_ARCH_PATTERN_SPEC', {e['code'] for e in linter.lint(bad_issue, is_title=False, check_structure_policy=True, parent_number=None)})
		_check_arch_policy(bad_issue, direct)
		self.assertIn('MISSING_ARCH_PATTERN_SPEC', {e['code'] for e in direct})
		good_issue = bad_issue + '\n- **Pattern:** Chain of Responsibility\n- **Category:** Behavioral\n- **Intent:** Route checks.\n- **Participants:** `TaskRouter`, `gates/__init__.py`, `cli_registry.py`\n- **Collaboration:** Sequential handlers.\n- **Consequences:** Extensible.\n'
		self.assertFalse({'INVALID_ARCH_PATTERN_SPEC', 'MISSING_ARCH_PATTERN_SPEC'} & {e['code'] for e in linter.lint(good_issue, is_title=False, check_structure_policy=True, parent_number=None)})
		bug_issue = '## Problem\nCommand `harness.py status` exited with code 1 when `foo` is empty.\n'
		self.assertEqual([], [e for e in linter.lint(bug_issue, is_title=False, check_structure_policy=True, parent_number=None) if 'ARCH' in e['code']])
	# 2026-12-29
	# "Recognize en-dash numbered test bucket paths in FindingScopeSpecification":
	# https://github.com/dmitry-ai/harness/issues/1263
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			wt_live = Path(td).resolve() / 'ꘖ/data/worktrees/wt-live'
			wt_live.mkdir(parents=True)
			f_test = T24._finding(wt_live.as_posix(), 'tests/121–140/132.py', recorded_at='2026-12-29T14:39:00+00:00')
			f_prod = T24._finding(wt_live.as_posix(), 'scripts/Df/Harness/A.py', recorded_at='2026-12-29T14:39:00+00:00')
			pkg = {'issue_url': T24._ISSUE_B, 'subject_kind': 'code_diff', 'subject_sha256': 'newsha', 'target_repo': wt_live.as_posix()}
			self.assertTrue(FindingScopeSpecification.is_test_target('tests/121–140/132.py'))
			self.assertFalse(FindingScopeSpecification.is_test_target('scripts/Df/Harness/A.py'))
			self.assertTrue(FindingScopeSpecification.is_superseded_by_approval(f_test, pkg, T24._PARENT, {'scripts/Df/Harness/A.py'}, {}, roots=(Path(td).resolve(),)))
			idx = {'approved_subjects': {'newsha': {'issue_url': T24._ISSUE_B, 'kind': 'code_diff', 'parent_id': T24._PARENT, 'recorded_at': '2026-12-29T14:42:00+00:00', 'target_repo': wt_live.as_posix()}}, 'open_findings': [f_test, f_prod]}
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx, f_test))
			self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx, f_prod))
			self.assertEqual([f_prod], ArchEnforcement.blocking_findings(idx, conversation_id=T24._PARENT))
			wt_live.rmdir()
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx, f_test))
			self.assertEqual([f_prod], ArchEnforcement.blocking_findings(idx, conversation_id=T24._PARENT))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T24.t9()`
	@staticmethod
	def _base_answer_ctx() -> dict:
		return {
			'comp_chk': {'verified': True},
			'del_chk': {'verified': True},
			'doc4_errs': [],
			'evicted_cited': [],
			'exec5_chk': {'verified': True, 'violations': []},
			'http_chk': {'verified': True, 'violations': []},
			'issue_first_chk': {'verified': True, 'violations': []},
			'lang_errs': [],
			'lifecycle_chk': {'verified': True, 'violations': []},
			'link_errs': [],
			'prob_errs': [],
			'problem_report_chk': {'verified': True, 'violations': []},
			'role': 'primary',
			'root': None,
			'source_errs': [],
			'tdd_chk': {'verified': True, 'violations': []},
			'wf_errs': [],
		}
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T24.t11()`
	# @used-by :meth:`T24.t4()`
	# @used-by :meth:`T24.t5()`
	# @used-by :meth:`T24.t6()`
	@classmethod
	def _finding(cls, wt_repo: str, target: str, *, recorded_at: str | None='2026-12-22T01:00:00+00:00', issue: str | None=None, parent_id: str | None=_PARENT) -> dict:
		rec: dict = {'description': 'Old worktree finding.', 'id': 'F-6', 'issue_url': issue or cls._ISSUE_B, 'severity': 'significant', 'status': 'open', 'subject_kind': 'code_diff', 'target': target, 'target_repo': wt_repo}
		if None is not parent_id:
			rec['parent_id'] = parent_id
		if None is not recorded_at:
			rec['recorded_at'] = recorded_at
		return rec
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T24.t3()`
	@staticmethod
	def _seed_turn_and_lease(turns_dir: Path, cid: str, tk: str, *, status: str='open', start_step: int=0, updated_at: str='2026-12-05T01:00:00+00:00', enable_lite: bool=True, handoff: Path | None=None) -> None:
		turns_dir.mkdir(parents=True, exist_ok=True)
		st = {'conversation_id': cid, 'created_at': updated_at, 'key': tk, 'native_start_step': start_step, 'status': status, 'updated_at': updated_at}
		if None is not handoff:
			st['handed_off_to'] = {'project_root': str(handoff)}
		(turns_dir / f'{tk}.json').write_text(json.dumps(st), encoding='utf-8')
		if enable_lite:
			LiteOverrideStore.enable(turns_dir, cid, tk, consent={'authorized': True, 'source': 'user_prompt', 'text': 'use lite mode'}, reason='Recovery')