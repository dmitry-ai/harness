# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_commit_change()`
# @used-by :func:`_seed_repo()`
# @used-by :meth:`LandEscalationCrossBranchTests.test_02_streak_survives_foreign_landings_and_escalates_repeated_unrelated_test_failures()`
# @used-by :meth:`LandEscalationCrossBranchTests.test_03_r2_batch_worktrees_full_window_and_cross_turn_deleted_repair_recovery()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`LandEscalationCrossBranchTests.test_02_streak_survives_foreign_landings_and_escalates_repeated_unrelated_test_failures()`
# @used-by :meth:`LandEscalationCrossBranchTests.test_03_r2_batch_worktrees_full_window_and_cross_turn_deleted_repair_recovery()`
def _commit_change(repo: Path, rel: str, body: str) -> str:
	fp = repo / rel
	fp.parent.mkdir(parents=True, exist_ok=True)
	fp.write_text(body, encoding='utf-8')
	_git(repo, 'add', rel)
	_git(repo, 'commit', '--no-verify', '-m', 'edit')
	return _git(repo, 'rev-parse', 'HEAD')
# @used-by :meth:`LandEscalationCrossBranchTests.test_01_ledger_resolves_omitted_turn_key_from_active_pointer_and_open_turn_state()`
# @used-by :meth:`LandEscalationCrossBranchTests.test_02_streak_survives_foreign_landings_and_escalates_repeated_unrelated_test_failures()`
# @used-by :meth:`LandEscalationCrossBranchTests.test_03_r2_batch_worktrees_full_window_and_cross_turn_deleted_repair_recovery()`
def _seed_repo(base: Path) -> tuple[Path, Path, Path]:
	repo = base / 'repo'
	for sub in ('scripts/Df/Harness/TestRunner', 'tests', '\ua616/data/turns'):
		(repo / sub).mkdir(parents=True, exist_ok=True)
	(repo / '\ua616/paths.json').write_text(json.dumps({'fs_version': 2, 'profile': 'v2_software', 'version': 1}), encoding='utf-8')
	(repo / 'scripts/feat_x.py').write_text('def fx() -> int:\n\treturn 1\n', encoding='utf-8')
	(repo / 'scripts/Df/Harness/TestRunner/RunnerFix.py').write_text('R = 1\n', encoding='utf-8')
	(repo / 'tests/test_feat_x.py').write_text('import unittest\nclass TX(unittest.TestCase):\n\tdef test_x(self) -> None:\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
	for idx in range(6):
		(repo / f'tests/test_unrel_{idx}.py').write_text('import unittest\nclass TU(unittest.TestCase):\n\tdef test_u(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 't@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	_git(repo, 'add', 'scripts', 'tests')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	wt_x = base / 'wt-x'
	wt_other = base / 'wt-other'
	_git(repo, 'worktree', 'add', '-b', 'task/wt-x', str(wt_x), 'main')
	_git(repo, 'worktree', 'add', '-b', 'task/wt-other', str(wt_other), 'main')
	return (repo, wt_x, wt_other)
# @used-by :mod:`unittest`
class LandEscalationCrossBranchTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_ledger_resolves_omitted_turn_key_from_active_pointer_and_open_turn_state(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		with tempfile.TemporaryDirectory() as td:
			repo, wt_x, _ = _seed_repo(Path(td).resolve())
			tdir = repo / '\ua616/data/turns'
			(tdir / 'tk-open-1.json').write_text(json.dumps({'conversation_id': 'cid-1', 'key': 'tk-open-1', 'role': 'primary', 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, 'cid-1', {'conversation_id': 'cid-1', 'role': 'primary', 'turn_key': 'tk-open-1'})
			lp = repo / '\ua616/data/land-attempts/land-attempts.jsonl'
			r1 = LandAttemptLedger.record(repo, worktree=wt_x, candidate_tree_sha='t1', main_head_sha='h1', workers=4, res={'selection_mode': 'full_anchor', 'stage': 'tests', 'test_result': {'failed_module': 'test_unrel_0', 'timed_out': False}, 'valid': False}, ledger_path=lp)
			self.assertEqual('tk-open-1', r1['turn_key'])
			self.assertEqual('full_anchor', r1['selection_mode'])
			(tdir / 'tk-open-2.json').write_text(json.dumps({'conversation_id': 'cid-2', 'key': 'tk-open-2', 'role': 'primary', 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, 'cid-2', {'conversation_id': 'cid-2', 'role': 'primary', 'turn_key': 'tk-open-2'})
			with patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', 'cid-2')):
				r2 = LandAttemptLedger.record(repo, worktree=wt_x, candidate_tree_sha='t2', main_head_sha='h1', workers=4, res={'stage': 'tests', 'test_result': {'failed_module': 'test_unrel_1', 'selection_mode': 'impact_subset', 'timed_out': True}, 'valid': False}, ledger_path=lp, turn_key='')
			self.assertEqual('tk-open-2', r2['turn_key'])
			self.assertEqual('impact_subset', r2['selection_mode'])
	# @used-by :mod:`unittest`
	def test_02_streak_survives_foreign_landings_and_escalates_repeated_unrelated_test_failures(self) -> None:
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt_x, wt_other = _seed_repo(base)
			lp = base / 'land-attempts.jsonl'
			head1 = _git(repo, 'rev-parse', 'main')
			_commit_change(wt_x, 'scripts/feat_x.py', 'def fx() -> int:\n\treturn 2\n')
			flake1 = {'stage': 'tests', 'test_result': {'failed_module': 'test_unrel_0', 'failure_output': 'AssertionError: 54ms >= 50ms', 'timed_out': False}, 'valid': False}
			LandAttemptLedger.record(repo, worktree=wt_x, candidate_tree_sha='c1', main_head_sha=head1, workers=4, res=flake1, ledger_path=lp, turn_key='tk-a')
			head2 = _commit_change(repo, 'scripts/foreign_mod.py', 'F = 1\n')
			LandAttemptLedger.record(repo, worktree=wt_other, candidate_tree_sha='co', main_head_sha=head1, workers=4, res={'executable_files': ['scripts/foreign_mod.py'], 'landed': True, 'valid': True}, ledger_path=lp, turn_key='tk-foreign')
			flake2 = {'stage': 'tests', 'test_result': {'failed_module': 'test_unrel_1', 'failure_output': 'AssertionError: 8.4s >= 8.0s', 'timed_out': False}, 'valid': False}
			LandAttemptLedger.record(repo, worktree=wt_x, candidate_tree_sha='c1', main_head_sha=head2, workers=4, res=flake2, ledger_path=lp, turn_key='tk-a')
			blocked = LandTimeoutEscalationSpecification.check_preflight(repo, wt_x, 'task/wt-x', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-a')
			self.assertIsNotNone(blocked)
			self.assertEqual('exec1_harness_defect_escalation', blocked['stage'])
			wt_rep = base / 'wt-rep'
			_git(repo, 'worktree', 'add', '-b', 'task/wt-rep', str(wt_rep), 'main')
			_commit_change(wt_rep, 'scripts/Df/Harness/TestRunner/RunnerFix.py', 'R = 2\n')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt_rep, 'task/wt-rep', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-a'))
			LandAttemptLedger.record(repo, worktree=wt_rep, candidate_tree_sha='cr', main_head_sha=head2, workers=4, res={'executable_files': ['scripts/Df/Harness/TestRunner/RunnerFix.py'], 'landed': True, 'valid': True}, ledger_path=lp, turn_key='tk-a')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt_x, 'task/wt-x', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-a'))
	# @used-by :mod:`unittest`
	def test_03_r2_batch_worktrees_full_window_and_cross_turn_deleted_repair_recovery(self) -> None:
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt_x, wt_other = _seed_repo(base)
			lp = base / 'land-attempts.jsonl'
			head1 = _git(repo, 'rev-parse', 'main')
			_commit_change(wt_x, 'scripts/feat_x.py', 'def fx() -> int:\n\treturn 3\n')
			_commit_change(wt_other, 'scripts/feat_o.py', 'def fo() -> int:\n\treturn 4\n')
			fail_res = {'stage': 'tests', 'test_result': {'failed_module': 'test_unrel_0', 'timed_out': True}, 'valid': False}
			for _ in range(2):
				LandTimeoutEscalationSpecification.run_guarded(repo, wt_x, 'task/wt-x', target_branch='main', workers=4, run_fn=lambda: dict(fail_res), ledger_path=lp, turn_key='tk-1', extra_worktrees=[wt_other])
			for idx in range(70):
				LandAttemptLedger.record(repo, worktree=base / f'wt-foreign-{idx}', candidate_tree_sha='cf', main_head_sha=head1, workers=4, res={'executable_files': ['scripts/foreign.py'], 'landed': True, 'valid': True}, ledger_path=lp, turn_key='tk-f')
			blocked_sec = LandTimeoutEscalationSpecification.check_preflight(repo, wt_other, 'task/wt-other', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-2')
			self.assertIsNotNone(blocked_sec)
			self.assertEqual('exec1_harness_defect_escalation', blocked_sec['stage'])
			head2 = _commit_change(repo, 'scripts/Df/Harness/TestRunner/RunnerFix.py', 'R = 5\n')
			LandAttemptLedger.record(repo, worktree=base / 'wt-deleted-rep', candidate_tree_sha='cr', main_head_sha=head1, workers=4, res={'executable_files': [], 'head': head2, 'landed': True, 'valid': True}, ledger_path=lp, turn_key='tk-repair-turn')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt_other, 'task/wt-other', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-2'))
if '__main__' == __name__:
	unittest.main()