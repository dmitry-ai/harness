# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.__dict__['path']:
	sys.__dict__['path'].insert(0, str(SCRIPTS))
# @used-by :func:`_seed_r2_workspaces()`
# @used-by :meth:`ScopeDeferralDedupAndTerminalConflictTests.test_01_scope_completeness_dedups_multi_worktree_slug_and_evaluator_filters_closed_evidence()`
def _init_git_repo(repo: Path, slug: str) -> None:
	repo.mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', '--no-optional-locks', 'init', '-b', 'main', str(repo)], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'remote', 'add', 'origin', f'https://github.com/{slug}.git'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
# @used-by :meth:`ScopeDeferralDedupAndTerminalConflictTests.test_03_r2_unclosed_parent_dedup_peer_evidence_and_altered_conflict_bytes()`
def _seed_r2_workspaces(base: Path) -> tuple[Path, Path, Path, Path]:
	root, peer_root = (base / 'main_proj', base / 'peer_proj')
	for proj in (root, peer_root):
		(proj / '\ua616/paths.json').parent.mkdir(parents=True, exist_ok=True)
		(proj / '\ua616/paths.json').write_text(json.dumps({'fs_version': 2, 'profile': 'v2_software', 'version': 1}), encoding='utf-8')
	code, wt, peer_code = (root / '\u2c0f/\u227b/\u2655/\u26ef', root / '\ua616/data/worktrees/wt-demo', peer_root / '\u2c0f/\u227b/\u2655/\u26ef')
	_init_git_repo(code, 'acme/demo')
	_init_git_repo(wt, 'acme/demo')
	_init_git_repo(peer_code, 'acme/peer')
	ev_dir, peer_ev = (root / '\ua616/KB/Evidence/GitHub/acme__demo', peer_root / '\ua616/KB/Evidence/GitHub/acme__peer')
	ev_dir.mkdir(parents=True, exist_ok=True)
	peer_ev.mkdir(parents=True, exist_ok=True)
	(ev_dir / 'issue-100.json').write_text(json.dumps({'body': 'Parent epic', 'number': 100, 'state': 'open'}), encoding='utf-8')
	for num in (101, 102):
		(ev_dir / f'issue-{num}.json').write_text(json.dumps({'body': 'Parent: [Issue #100](https://github.com/acme/demo/issues/100)', 'number': num, 'parent_number': 100, 'state': 'closed'}), encoding='utf-8')
	(peer_ev / 'issue-201.json').write_text(json.dumps({'number': 201, 'parent_number': 200, 'state': 'closed'}), encoding='utf-8')
	return (root, code, wt, peer_code)
# @used-by :mod:`unittest`
class ScopeDeferralDedupAndTerminalConflictTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_scope_completeness_dedups_multi_worktree_slug_and_evaluator_filters_closed_evidence(self) -> None:
		from Df.Harness.Grounding.ScopeDeferralEvaluator import ScopeDeferralEvaluator
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.Linter import Linter
		from Df.Harness.Issue.ScopeCompletenessChecker import ScopeCompletenessChecker
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/paths.json').parent.mkdir(parents=True, exist_ok=True)
			(root / '\ua616/paths.json').write_text(json.dumps({'fs_version': 2, 'profile': 'v2_software', 'version': 1}), encoding='utf-8')
			code = root / '\u2c0f/\u227b/\u2655/\u26ef'
			wt = root / '\ua616/data/worktrees/wt-demo'
			_init_git_repo(code, 'acme/demo')
			_init_git_repo(wt, 'acme/demo')
			ev_dir = root / '\ua616/KB/Evidence/GitHub/acme__demo'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-100.json').write_text(json.dumps({'body': 'Parent epic', 'number': 100, 'state': 'open'}), encoding='utf-8')
			(ev_dir / 'issue-101.json').write_text(json.dumps({'body': 'Parent: [Issue #100](https://github.com/acme/demo/issues/100)', 'number': 101, 'parent_number': 100, 'state': 'open'}), encoding='utf-8')
			auditor = TurnAuditor(root, {}, {'project_root': str(root)}, None, workspace=EvidenceWorkspace(), linter=Linter())
			auditor.turn_issues = {'https://github.com/acme/demo/issues/101': {'actions': ['create'], 'last_action': 'create', 'number': 101, 'parent_number': 100, 'repo': 'acme/demo', 'state': 'open', 'url': 'https://github.com/acme/demo/issues/101'}}
			ScopeCompletenessChecker(auditor, 'acme/demo').check(code, {100})
			ScopeCompletenessChecker(auditor, 'acme/demo').check(wt, {100})
			self.assertEqual(1, len(auditor.deferred_children))
			self.assertEqual(1, len(auditor.violations))
			(ev_dir / 'issue-101.json').write_text(json.dumps({'body': 'Parent: [Issue #100](https://github.com/acme/demo/issues/100)', 'number': 101, 'parent_number': 100, 'state': 'closed'}), encoding='utf-8')
			dup_lc = {'deferred_children': [*auditor.deferred_children, *auditor.deferred_children]}
			eval_closed = ScopeDeferralEvaluator({}, {'project_root': str(root)}, dup_lc, 'Done.').evaluate()
			self.assertTrue(eval_closed['verified'], eval_closed)
			self.assertEqual([], eval_closed['deferred_children'])
	# @used-by :mod:`unittest`
	def test_02_journal_reconciler_short_circuits_non_retryable_terminal_conflict_idempotently(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.lib.completion_core import dfh_hash
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			resp_sha = dfh_hash(b'interim reply')
			ev_rel = f'\ua616/data/turns/conflicts/tk-1-{resp_sha}.txt'
			ev_file = root / ev_rel
			ev_file.parent.mkdir(parents=True, exist_ok=True)
			ev_file.write_text('interim reply', encoding='utf-8')
			reqs = [{'id': 'r1', 'text': 'hi'}]
			state_file = root / '\ua616/data/turns/tk-1.json'
			saved_state = {'admission_failure': {'gate': 'tdd'}, 'delivery': {'conflict_evidence': ev_rel, 'detail': 'A prior preparation/admission gate failed; recovery cannot grant publication approval', 'final_step': 4, 'native_requests': reqs, 'native_response_sha256': resp_sha, 'retryable': False, 'verified': False}, 'journal': str(root / '\ua66e'), 'key': 'tk-1', 'prepared': None, 'readiness_check': {'verified': False}, 'status': 'conflict'}
			state_file.write_text(json.dumps(saved_state), encoding='utf-8')
			turn = {'aborted': False, 'completed': True, 'completion_step': 5, 'final_step': 4, 'owned': True, 'requests': reqs, 'response': 'interim reply', 'start_step': 0, 'turn_id': 'ag-cid-0'}
			native = {'active_turn_id': None, 'conversation_id': 'cid', 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [turn]}
			conflict_calls: list[int] = []
			# @used-by :meth:`ScopeDeferralDedupAndTerminalConflictTests.test_02_journal_reconciler_short_circuits_non_retryable_terminal_conflict_idempotently()`
			def _spy_conflict(*_a, **_kw):
				conflict_calls.append(1)
				return {'detail': 'rewritten', 'evidence': ev_rel, 'retryable': False, 'status': 'conflict', 'turn_key': 'tk-1'}
			ops = {'conflict': _spy_conflict, 'folder': lambda _r: root / '\ua616/data/turns', 'key': lambda _n, _t: 'tk-1', 'state': lambda _r, _n, _t, **_kw: (state_file, dict(saved_state))}
			res = JournalReconciler(root, 'cid', preloaded_native=native, _ops=ops).run()
			self.assertFalse(res['valid'])
			self.assertEqual(0, len(conflict_calls))
			self.assertEqual('conflict', res['turns'][0]['status'])
			self.assertFalse(res['turns'][0]['retryable'])
	# @used-by :mod:`unittest`
	def test_03_r2_unclosed_parent_dedup_peer_evidence_and_altered_conflict_bytes(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.Linter import Linter
		from Df.Harness.Issue.ScopeCompletenessChecker import ScopeCompletenessChecker
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		from Df.Harness.lib.completion_core import dfh_hash
		with tempfile.TemporaryDirectory() as td:
			root, code, wt, peer_code = _seed_r2_workspaces(Path(td).resolve())
			auditor = TurnAuditor(root, {}, {'project_root': str(root)}, None, workspace=EvidenceWorkspace(), linter=Linter())
			ScopeCompletenessChecker(auditor, 'acme/demo').check(code, {100})
			ScopeCompletenessChecker(auditor, 'acme/demo').check(wt, {100})
			self.assertEqual(1, len(auditor.violations))
			lc = {'deferred_children': [{'children': ['https://github.com/acme/peer/issues/201'], 'parent_number': 200, 'repo': 'acme/peer'}], 'touched_repos': {str(peer_code): ['a.py']}}
			self.assertEqual([], AnswerChecksGate._AnswerChecksGate__scope_deferral_messages({'blocked_report': False, 'lifecycle_chk': lc, 'response': 'Done.', 'root': root, 'turn': {}, 'value': {}}))
			resp_sha = dfh_hash(b'interim reply')
			ev_rel = f'\ua616/data/turns/conflicts/tk-1-{resp_sha}.txt'
			(root / ev_rel).parent.mkdir(parents=True, exist_ok=True)
			(root / ev_rel).write_text('interim reply', encoding='utf-8')
			reqs = [{'id': 'r1', 'text': 'hi'}]
			st_file = root / '\ua616/data/turns/tk-1.json'
			saved = {'admission_failure': {'gate': 'tdd'}, 'delivery': {'conflict_evidence': ev_rel, 'detail': 'failed', 'final_step': 4, 'native_requests': reqs, 'native_response_sha256': resp_sha, 'retryable': False, 'verified': False}, 'journal': str(root / '\ua66e'), 'key': 'tk-1', 'prepared': None, 'readiness_check': {'verified': False}, 'status': 'conflict'}
			st_file.write_text(json.dumps(saved), encoding='utf-8')
			calls: list[str] = []
			ops = {'conflict': lambda _r, _p, _v, _n, _t, txt, *_a, **_kw: (calls.append(txt) or {'detail': 'new', 'evidence': ev_rel, 'retryable': False, 'status': 'conflict', 'turn_key': 'tk-1'}), 'folder': lambda _r: root / '\ua616/data/turns', 'key': lambda _n, _t: 'tk-1', 'state': lambda _r, _n, _t, **_kw: (st_file, dict(saved))}
			nat = {'active_turn_id': None, 'conversation_id': 'cid', 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'aborted': False, 'completed': True, 'completion_step': 7, 'final_step': 6, 'owned': True, 'requests': reqs, 'response': 'resumed altered reply', 'start_step': 0, 'turn_id': 'ag-cid-0'}]}
			JournalReconciler(root, 'cid', preloaded_native=nat, _ops=ops).run()
			self.assertEqual(['resumed altered reply'], calls)
	# @used-by :mod:`unittest`
	def test_04_r3_recorded_or_post_precheck_conflict_re_enters_try_record_turn(self) -> None:
		from Df.Harness.Completion.JournalReconciler import JournalReconciler
		from Df.Harness.lib.completion_core import dfh_hash
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			resp_sha = dfh_hash(b'restored reply')
			ev_rel = f'\ua616/data/turns/conflicts/tk-rec-{resp_sha}.txt'
			(root / ev_rel).parent.mkdir(parents=True, exist_ok=True)
			(root / ev_rel).write_text('restored reply', encoding='utf-8')
			reqs = [{'id': 'r1', 'text': 'hi'}]
			turn = {'aborted': False, 'completed': True, 'completion_step': 5, 'final_step': 4, 'owned': True, 'requests': reqs, 'response': 'restored reply', 'start_step': 0, 'turn_id': 'ag-cid-0'}
			rec_val = {'delivery': {'conflict_evidence': ev_rel, 'detail': 'tampered journal', 'final_step': 4, 'native_requests': reqs, 'native_response_sha256': resp_sha, 'retryable': False, 'verified': False}, 'journal': str(root / '\ua66e'), 'journal_record': {'journal_steps': [1]}, 'key': 'tk-rec', 'status': 'conflict'}
			unrec_post = {'delivery': dict(rec_val['delivery']), 'journal': str(root / '\ua66e'), 'key': 'tk-post', 'prepared': None, 'readiness_check': {'verified': True}, 'status': 'conflict'}
			jr = JournalReconciler(root, 'cid', preloaded_native={'turns': [turn]})
			self.assertIsNone(jr._JournalReconciler__existing_terminal_conflict(rec_val, turn, resp_sha))
			self.assertIsNone(jr._JournalReconciler__existing_terminal_conflict(unrec_post, turn, resp_sha))
if '__main__' == __name__:
	unittest.main()