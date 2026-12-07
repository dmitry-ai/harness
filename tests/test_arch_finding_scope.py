# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
for _p in (SCRIPTS, Path(__file__).resolve().parent):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from test_arch_finding_supersession import CONV_A, CONV_B, ISSUE, SPEC, index_data, record, strip_finding_owners
_PLAIN = 'Plain status update without architecture changes.  \n'
# @used-by :meth:`FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
# @used-by :meth:`FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
# @used-by :meth:`FindingScopeTests.test_legacy_findings_without_parent_id_resolve_owner_via_reviews()`
# @used-by :meth:`FindingScopeTests.test_pre_tool_use_scopes_findings_by_conversation_and_target()`
# @used-by :meth:`FindingScopeTests.test_response_gates_isolate_foreign_conversation_findings()`
# @used-by :meth:`FindingScopeTests.test_verify_staged_scopes_findings_by_conversation_and_staged_target()`
def _seed(base: Path) -> Path:
	repo = base / 'repo'
	(repo / 'rules').mkdir(parents=True)
	(repo / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	return repo
# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
# @used-by :meth:`FindingScopeTests.test_code_diff_owner_write_remediation_and_disjoint_worktree_commits()`
# @used-by :meth:`FindingScopeTests.test_cross_conversation_tripped_code_diff_remediation_in_same_worktree()`
# @used-by :meth:`FindingScopeTests.test_verify_staged_excludes_comment_only_diffs_from_foreign_design_findings()`
def _seed_linked_worktrees(base: Path) -> tuple[Path, Path, Path]:
	proj = base / 'proj'
	repo = proj / 'code'
	(repo / 'src').mkdir(parents=True)
	(repo / 'rules').mkdir(parents=True)
	(repo / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8', newline='\n')
	(repo / 'src/target_a.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	(repo / 'src/other_b.py').write_text('class HelperEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	wt_a = (proj / '\ua616/data/worktrees/wt-a').resolve()
	wt_b = (proj / '\ua616/data/worktrees/wt-b').resolve()
	wt_a.parent.mkdir(parents=True, exist_ok=True)
	for wt_p, br in ((wt_a, 'task/a'), (wt_b, 'task/b')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'worktree', 'add', '-b', br, str(wt_p), 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	return (proj.resolve(), wt_a, wt_b)
# @used-by :meth:`FindingScopeTests.test_blocking_findings_and_codex_session_scope()`
# @used-by :meth:`FindingScopeTests.test_code_diff_owner_write_remediation_and_disjoint_worktree_commits()`
# @used-by :meth:`FindingScopeTests.test_cross_conversation_tripped_code_diff_remediation_in_same_worktree()`
# @used-by :meth:`FindingScopeTests.test_verify_staged_excludes_comment_only_diffs_from_foreign_design_findings()`
# @used-by :meth:`FindingScopeTests.test_verify_staged_scopes_findings_by_conversation_and_staged_target()`
def _session_env(conversation: str | None) -> dict[str, str]:
	r = {k: v for k, v in os.environ.items() if k not in ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_SOURCE_METADATA', 'CODEX_THREAD_ID')}
	if None is not conversation:
		r['ANTIGRAVITY_CONVERSATION_ID'] = conversation
	return r
class FindingScopeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_arch_check_parent_filters_foreign_findings(self) -> None:
		from Df.Harness.Arch.ReviewCli import ReviewCli
		from agent_tools.arch.review_store import inspect_arch_status
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			record(proj, CONV_B, 'B-1', kind='design', text=SPEC, issue=ISSUE)
			self.assertFalse(inspect_arch_status(proj)['valid'])
			self.assertFalse(inspect_arch_status(proj, parent_id=CONV_B)['valid'])
			self.assertTrue(inspect_arch_status(proj, parent_id=CONV_A)['valid'])
			cmds: dict = {}
			ReviewCli().register(lambda n, h, a, fn, **kw: cmds.setdefault(n, (fn, a)))
			self.assertIn('--parent', [opt for opt, _ in cmds['arch-check'][1]])
			self.assertTrue(cmds['arch-check'][0](SimpleNamespace(project=proj, repo=None, response_file=None, issue=None, parent=CONV_A, format='json'))['valid'])
			self.assertFalse(cmds['arch-check'][0](SimpleNamespace(project=proj, repo=None, response_file=None, issue=None, parent=None, format='json'))['valid'])
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :mod:`unittest`
	def test_blocking_findings_and_codex_session_scope(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			repo = _seed(Path(td).resolve())
			(repo / 'src').mkdir()
			(repo / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'add', 'src/engine.py'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			record(repo, CONV_A, kind='design', text=SPEC)
			record(repo, CONV_B, 'D-CODEX', kind='design', text=SPEC + 'Codex foreign.\n', target='spec_text')
			idx = index_data(repo)
			self.assertEqual([], Enforcement.blocking_findings(idx, conversation_id=CONV_A))
			self.assertEqual(['D-CODEX'], [f.get('id') for f in Enforcement.blocking_findings(idx, conversation_id=CONV_B)])
			code_args = {'Path': str(repo / 'src/new_mod.py'), 'Content': 'class NewEngine:\n\tdef run(self):\n\t\treturn 2\n'}
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', code_args, {'cwd': str(repo), 'session_id': CONV_A}))
			self.assertIn('D-CODEX', Enforcement.evaluate_pre_tool_use('write_file', code_args, {'cwd': str(repo), 'session_id': CONV_B}) or '')
			tx_a = repo / f'brain/{CONV_A}/.system_generated/logs/transcript_full.jsonl'
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', code_args, {'cwd': str(repo), 'transcriptPath': str(tx_a)}))
			codex_env = {**_session_env(None), 'CODEX_THREAD_ID': CONV_A}
			with patch.dict(os.environ, codex_env, clear=True):
				self.assertEqual([], Enforcement().verify_staged(repo, ['src/engine.py'], use_index=True))
			with patch.dict(os.environ, {**_session_env(None), 'CODEX_THREAD_ID': CONV_B}, clear=True):
				self.assertTrue(any(('D-CODEX' in e for e in Enforcement().verify_staged(repo, ['src/engine.py'], use_index=True))))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :mod:`unittest`
	def test_blocking_findings_resolves_legacy_review_owners_from_raw_index(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.Evaluator import Evaluator
		with tempfile.TemporaryDirectory() as td:
			repo = _seed(Path(td).resolve())
			record(repo, CONV_B, 'R-LEG')
			strip_finding_owners(repo)
			idx = index_data(repo)
			self.assertNotIn('review_owners', idx)
			self.assertEqual([], Enforcement.blocking_findings(idx, conversation_id=CONV_A))
			self.assertEqual(['R-LEG'], [f.get('id') for f in Enforcement.blocking_findings(idx, conversation_id=CONV_B)])
			self.assertTrue(Evaluator().evaluate_response(repo, {'conversation_id': CONV_A}, _PLAIN)['verified'])
			self.assertFalse(Evaluator().evaluate_response(repo, {'conversation_id': CONV_B}, _PLAIN)['verified'])
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :mod:`unittest`
	def test_code_diff_owner_write_remediation_and_disjoint_worktree_commits(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		iss_a = 'https://github.com/dmitry-ai/harness/issues/527'
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, wt_b = _seed_linked_worktrees(Path(td).resolve())
			record(proj, CONV_B, 'C-OWN', kind='code_diff', text=SPEC, issue=iss_a, target='src/target_a.py', repo=wt_a, files=['src/target_a.py'])
			edit_a = {'Path': str(wt_a / 'src/target_a.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			edit_b = {'Path': str(wt_b / 'src/other_b.py'), 'Target': 'return 1', 'Replacement': 'return 5'}
			new_b = {'Path': str(wt_b / 'src/new_b.py'), 'Content': 'class NewB:\n\tdef run(self):\n\t\treturn 3\n'}
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', edit_a, {'cwd': str(wt_a), 'conversationId': CONV_B}))
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', edit_b, {'cwd': str(wt_b), 'conversationId': CONV_B}))
			self.assertIn('C-OWN', Enforcement.evaluate_pre_tool_use('edit_file', edit_a, {'cwd': str(wt_a), 'conversationId': CONV_A}) or '')
			self.assertIn('C-OWN', Enforcement.evaluate_pre_tool_use('edit_file', edit_a, {'cwd': str(wt_a)}) or '')
			(wt_a / 'src/target_a.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 2\n', encoding='utf-8', newline='\n')
			(wt_b / 'src/other_b.py').write_text('class HelperEngine:\n\tdef run(self):\n\t\treturn 3\n', encoding='utf-8', newline='\n')
			(wt_b / 'src/target_a.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 4\n', encoding='utf-8', newline='\n')
			for wt_p, rel in ((wt_a, 'src/target_a.py'), (wt_a, 'src/other_b.py'), (wt_b, 'src/other_b.py'), (wt_b, 'src/target_a.py')):
				subprocess.run(['git', '--no-optional-locks', '-C', str(wt_p), 'add', rel], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			with patch.dict(os.environ, _session_env(CONV_B), clear=True):
				self.assertTrue(any(('C-OWN' in e for e in Enforcement().verify_staged(wt_a, ['src/other_b.py'], use_index=True))))
				self.assertEqual([], Enforcement().verify_staged(wt_b, ['src/other_b.py'], use_index=True))
				self.assertEqual([], Enforcement().verify_staged(wt_b, ['src/target_a.py'], use_index=True))
			with patch.dict(os.environ, _session_env(CONV_A), clear=True):
				self.assertTrue(any(('C-OWN' in e for e in Enforcement().verify_staged(wt_a, ['src/target_a.py'], use_index=True))))
			record(proj, CONV_B, 'D-OWN', kind='design', text=SPEC + 'Design gate.\n', issue=ISSUE, target='spec_text')
			self.assertIn('D-OWN', Enforcement.evaluate_pre_tool_use('write_file', new_b, {'cwd': str(wt_b), 'conversationId': CONV_B}) or '')
			self.assertFalse(Evaluator().evaluate_response(proj, {'conversation_id': CONV_B}, _PLAIN)['verified'])
			self.assertIsNotNone(StopChecksGate().run({'status': 'prepared', 'prepared': {}, 'readiness_check': {'verified': True}, 'arch_audit_check': {'verified': False}}))
			record(proj, CONV_B, kind='code_diff', text=SPEC, issue=iss_a, repo=wt_a, files=['src/target_a.py'])
			record(proj, CONV_B, kind='design', text=SPEC + 'Design ok.\n', issue=ISSUE)
			with patch.dict(os.environ, _session_env(CONV_B), clear=True):
				self.assertEqual([], Enforcement().verify_staged(wt_a, ['src/target_a.py'], use_index=True))
			self.assertTrue(Evaluator().evaluate_response(proj, {'conversation_id': CONV_B}, _PLAIN)['verified'])
			self.assertIsNone(StopChecksGate().run({'status': 'prepared', 'prepared': {}, 'readiness_check': {'verified': True}, 'arch_audit_check': {'verified': True}}))
	# 2026-12-05 "Allow cross-conversation code_diff remediation writes in FindingScopeSpecification": https://github.com/dmitry-ai/harness/issues/550
	# @used-by :mod:`unittest`
	def test_cross_conversation_tripped_code_diff_remediation_in_same_worktree(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		iss = 'https://github.com/dmitry-ai/harness/issues/542'
		conv_c = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc'
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, _ = _seed_linked_worktrees(Path(td).resolve())
			edit_a = {'Path': str(wt_a / 'src/target_a.py'), 'Target': 'return 1', 'Replacement': 'return 2'}
			record(proj, CONV_A, 'C-R1', kind='code_diff', text=SPEC, issue=iss, target='src/target_a.py', repo=wt_a, files=['src/target_a.py'])
			self.assertIn('C-R1', Enforcement.evaluate_pre_tool_use('edit_file', edit_a, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			record(proj, CONV_A, 'C-TRIP', kind='code_diff', text=SPEC + 'R2.\n', issue=iss, target='src/target_a.py', repo=wt_a, files=['src/target_a.py'])
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', edit_a, {'cwd': str(wt_a), 'conversationId': CONV_B}))
			self.assertIn('C-TRIP', Enforcement.evaluate_pre_tool_use('edit_file', edit_a, {'cwd': str(wt_a)}) or '')
			self.assertTrue(FindingScopeSpecification.applies_to_write({'subject_kind': 'code_diff', 'target': 'src/target_a.py', 'issue_url': iss, 'parent_id': CONV_A, 'target_repo': None}, CONV_B, 'src/target_a.py', True, {}, repo_root=wt_a, thrash_circuits=index_data(proj).get('thrash_circuits')))
			(wt_a / 'src/target_a.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 2\n', encoding='utf-8', newline='\n')
			subprocess.run(['git', '--no-optional-locks', '-C', str(wt_a), 'add', 'src/target_a.py'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			with patch.dict(os.environ, _session_env(CONV_B), clear=True):
				self.assertTrue(any(('C-TRIP' in e for e in Enforcement().verify_staged(wt_a, ['src/target_a.py'], use_index=True))))
			record(proj, CONV_B, 'C-B1', kind='code_diff', text=SPEC + 'B1.\n', issue=iss, target='src/target_a.py', repo=wt_a, files=['src/target_a.py'])
			record(proj, CONV_B, 'C-B2', kind='code_diff', text=SPEC + 'B2.\n', issue=iss, target='src/target_a.py', repo=wt_a, files=['src/target_a.py'])
			edit_a2 = {'Path': str(wt_a / 'src/target_a.py'), 'Target': 'return 2', 'Replacement': 'return 3'}
			self.assertIn('C-TRIP', Enforcement.evaluate_pre_tool_use('edit_file', edit_a2, {'cwd': str(wt_a), 'conversationId': CONV_B}) or '')
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', edit_a2, {'cwd': str(wt_a), 'conversationId': conv_c}))
			record(proj, conv_c, kind='code_diff', text=SPEC + 'C-OK.\n', issue=iss, repo=wt_a, files=['src/target_a.py'])
			with patch.dict(os.environ, _session_env(conv_c), clear=True):
				self.assertEqual([], Enforcement().verify_staged(wt_a, ['src/target_a.py'], use_index=True))
	# @used-by :mod:`unittest`
	def test_legacy_findings_without_parent_id_resolve_owner_via_reviews(self) -> None:
		from agent_tools.arch.evaluator import evaluate_response_architecture
		with tempfile.TemporaryDirectory() as td:
			proj = _seed(Path(td).resolve())
			record(proj, CONV_A, 'L-1')
			strip_finding_owners(proj)
			self.assertNotIn('parent_id', index_data(proj)['open_findings'][0])
			self.assertTrue(evaluate_response_architecture(proj, {}, _PLAIN, conversation_id=CONV_B)['verified'])
			self.assertFalse(evaluate_response_architecture(proj, {}, _PLAIN, conversation_id=CONV_A)['verified'])
	# @used-by :mod:`unittest`
	def test_pre_tool_use_scopes_findings_by_conversation_and_target(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			repo = _seed(Path(td).resolve())
			(repo / 'src').mkdir()
			other = repo / 'src/other.py'
			other.write_text('VAL = 1\n', encoding='utf-8')
			record(repo, CONV_A, kind='design', text=SPEC)
			record(repo, CONV_B, 'D-9', kind='design', text=SPEC + 'Foreign design.\n', target='spec_text')
			record(repo, CONV_B, 'R-9', target='src/engine.py')
			code_args = {'Path': str(repo / 'src/engine.py'), 'Content': 'class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n'}
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', code_args, {'cwd': str(repo), 'conversationId': CONV_A}))
			self.assertIn('D-9', Enforcement.evaluate_pre_tool_use('write_file', code_args, {'cwd': str(repo), 'conversationId': CONV_B}) or '')
			self.assertIn('D-9', Enforcement.evaluate_pre_tool_use('write_file', code_args, {'cwd': str(repo)}) or '')
			record(repo, CONV_B, 'C-9', kind='code_diff', text=SPEC + 'Diff.\n', target='src/other.py', repo=repo, files=['src/other.py'])
			edit_args = {'Path': str(other), 'Target': 'VAL = 1', 'Replacement': 'VAL = 2'}
			self.assertIn('C-9', Enforcement.evaluate_pre_tool_use('edit_file', edit_args, {'cwd': str(repo), 'conversationId': CONV_A}) or '')
			self.assertEqual({CONV_B}, {f['parent_id'] for f in index_data(repo)['open_findings']})
	# @used-by :mod:`unittest`
	def test_response_gates_isolate_foreign_conversation_findings(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from agent_tools.arch.evaluator import evaluate_response_architecture
		with tempfile.TemporaryDirectory() as td:
			proj = _seed(Path(td).resolve())
			record(proj, CONV_B, 'ARCH-F1', kind='design', text=SPEC, issue=ISSUE)
			self.assertTrue(evaluate_response_architecture(proj, {}, _PLAIN, conversation_id=CONV_A)['verified'])
			chk_b = evaluate_response_architecture(proj, {}, _PLAIN, conversation_id=CONV_B)
			self.assertFalse(chk_b['verified'])
			self.assertTrue(any(('OPEN_ARCH_FINDING' in v and 'ARCH-F1' in v for v in chk_b['violations'])))
			self.assertFalse(evaluate_response_architecture(proj, {}, _PLAIN)['verified'])
			self.assertTrue(evaluate_response_architecture(proj, {'conversation_id': CONV_A}, _PLAIN)['verified'])
			failed: list = []
			for conv, expected in ((CONV_A, 0), (CONV_B, 1)):
				runner = SimpleNamespace(root=proj, turn={}, value={'conversation_id': conv}, native={'conversation_id': conv}, response=_PLAIN, blocked_report=False, _fail_gate=lambda g, d: failed.append((g, d)))
				Evaluator.check_runner(runner)
				self.assertEqual(expected, len(failed))
			ctx = {'root': proj, 'turn': {}, 'native': {'conversation_id': CONV_A}, 'value': {'conversation_id': CONV_A}, 'response': _PLAIN}
			self.assertEqual([], getattr(AnswerChecksGate, '_AnswerChecksGate__architecture_messages')(ctx))
	# 2026-12-07 "Exclude comment-only staged diffs from target finding matches in Enforcement": https://github.com/dmitry-ai/harness/issues/570
	# @used-by :mod:`unittest`
	def test_verify_staged_excludes_comment_only_diffs_from_foreign_design_findings(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		iss_foreign = 'https://github.com/dmitry-ai/harness/issues/561'
		with tempfile.TemporaryDirectory() as td:
			proj, wt_a, wt_b = _seed_linked_worktrees(Path(td).resolve())
			record(proj, CONV_B, 'D-FOREIGN', kind='design', text=SPEC, issue=iss_foreign, target='src/target_a.py', repo=wt_b)
			target = wt_a / 'src/target_a.py'
			target.write_text('# @used-by :mod:`demo`\nclass StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8', newline='\n')
			subprocess.run(['git', '--no-optional-locks', '-C', str(wt_a), 'add', 'src/target_a.py'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			with patch.dict(os.environ, _session_env(CONV_A), clear=True):
				self.assertEqual([], Enforcement().verify_staged(wt_a, ['src/target_a.py'], use_index=True))
			target.write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 9\n', encoding='utf-8', newline='\n')
			subprocess.run(['git', '--no-optional-locks', '-C', str(wt_a), 'add', 'src/target_a.py'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			with patch.dict(os.environ, _session_env(CONV_A), clear=True):
				self.assertTrue(any(('D-FOREIGN' in e for e in Enforcement().verify_staged(wt_a, ['src/target_a.py'], use_index=True))))
	# @used-by :mod:`unittest`
	def test_verify_staged_scopes_findings_by_conversation_and_staged_target(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			repo = _seed(Path(td).resolve())
			(repo / 'src').mkdir()
			(repo / 'src/engine.py').write_text('class StrategyEngine:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
			(repo / 'src/other.py').write_text('VAL = 1\n', encoding='utf-8')
			subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'add', 'src/engine.py', 'src/other.py'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			record(repo, CONV_A, kind='design', text=SPEC)
			record(repo, CONV_B, 'D-7', kind='design', text=SPEC + 'Foreign design.\n', target='spec_text')
			record(repo, CONV_B, 'R-7', target='src/engine.py')
			for conv, expected in ((CONV_A, False), (CONV_B, True), (None, True)):
				with patch.dict(os.environ, _session_env(conv), clear=True):
					errs = Enforcement().verify_staged(repo, ['src/engine.py'], use_index=True)
				self.assertEqual(expected, any(('D-7' in e for e in errs)), (conv, errs))
				self.assertFalse(any(('R-7' in e for e in errs)), (conv, errs))
			record(repo, CONV_B, 'C-7', kind='code_diff', text=SPEC + 'Diff.\n', target='src/other.py', repo=repo, files=['src/other.py'])
			with patch.dict(os.environ, _session_env(CONV_A), clear=True):
				self.assertTrue(any(('C-7' in e for e in Enforcement().verify_staged(repo, ['src/other.py'], use_index=True))))
				self.assertFalse(any(('C-7' in e for e in Enforcement().verify_staged(repo, ['src/engine.py'], use_index=True))))
if '__main__' == __name__:
	unittest.main()
