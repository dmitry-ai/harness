# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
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
# @used-by :func:`_commit_w4()`
# @used-by :func:`_seed_w4_repo()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_02_escalation_blocks_repeat_unrelated_timeout_and_worker_downgrade_but_allows_related_and_repair()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_04_worktree_lander_and_batch_lander_record_attempts_and_block_on_escalation()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`W4LandTimeoutEscalationTests.test_02_escalation_blocks_repeat_unrelated_timeout_and_worker_downgrade_but_allows_related_and_repair()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_04_worktree_lander_and_batch_lander_record_attempts_and_block_on_escalation()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_05_diff_coverage_select_targeted_test_modules_finds_tests_live_modules()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
def _commit_w4(repo: Path, rel: str, content: str, msg: str='edit') -> str:
	fp = repo / rel
	fp.parent.mkdir(parents=True, exist_ok=True)
	fp.write_text(content, encoding='utf-8')
	_git(repo, 'add', rel)
	_git(repo, 'commit', '--no-verify', '-m', msg)
	return _git(repo, 'rev-parse', 'HEAD')
# @used-by :meth:`W4LandTimeoutEscalationTests.test_02_escalation_blocks_repeat_unrelated_timeout_and_worker_downgrade_but_allows_related_and_repair()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_04_worktree_lander_and_batch_lander_record_attempts_and_block_on_escalation()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_05_diff_coverage_select_targeted_test_modules_finds_tests_live_modules()`
# @used-by :meth:`W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
def _seed_w4_repo(base: Path) -> tuple[Path, Path]:
	repo = base / 'repo'
	for sub in ('scripts/Df/Harness/TestRunner', 'scripts/Df/Harness/Text/Browser', 'tests/live'):
		(repo / sub).mkdir(parents=True, exist_ok=True)
	(repo / 'scripts/app_a.py').write_text('def val_a() -> int:\n\treturn 1\n', encoding='utf-8')
	(repo / 'scripts/Df/Harness/TestRunner/ProcessTree.py').write_text('X = 1\n', encoding='utf-8')
	(repo / 'scripts/Df/Harness/Text/Browser/chrome_ext.py').write_text('def ext_ok() -> bool:\n\treturn True\n', encoding='utf-8')
	(repo / 'tests/test_app_a.py').write_text('import unittest\nclass TA(unittest.TestCase):\n\tdef test_a(self) -> None:\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
	for i in range(6):
		(repo / f'tests/test_other_{i}.py').write_text(f'import unittest\nclass TO{i}(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertEqual({i}, {i})\n', encoding='utf-8')
	(repo / 'tests/live/test_live_chrome_ext.py').write_text('import unittest\nclass TL(unittest.TestCase):\n\tdef test_ext(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	wt = base / 'wt-a'
	_git(repo, 'worktree', 'add', '-b', 'task/feat-a', str(wt), 'main')
	return (repo, wt)
# @used-by :mod:`unittest`
class W4LandTimeoutEscalationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_land_attempt_ledger_ring_buffer_and_timeout_signature_detection(self) -> None:
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			lp = base / 'land-attempts.jsonl'
			self.assertTrue(LandAttemptLedger.has_timeout_signature('RuntimeError: Timed out waiting for pipe'))
			self.assertTrue(LandAttemptLedger.has_timeout_signature('subprocess.TimeoutExpired: cmd'))
			self.assertTrue(LandAttemptLedger.has_timeout_signature('TimeoutError: slot'))
			self.assertFalse(LandAttemptLedger.has_timeout_signature('AssertionError: 1 != 2'))
			for idx in range(6):
				rec = LandAttemptLedger.record(base, worktree=base / 'wt', candidate_tree_sha=f'tree{idx}', main_head_sha='head1', workers=4, res={'valid': False, 'stage': 'tests', 'test_result': {'failed_module': f'test_m{idx}', 'timed_out': False, 'failure_output': 'RuntimeError: Timed out waiting' if 0 == idx % 2 else 'AssertionError: bad'}}, ledger_path=lp, turn_key='tk-1', max_entries=4)
				self.assertEqual(0 == idx % 2, rec['timeout_signature'])
			lp.write_text('{bad json\n' + lp.read_text(encoding='utf-8'), encoding='utf-8')
			rows = LandAttemptLedger.read_recent(base, ledger_path=lp, turn_key='tk-1')
			self.assertEqual(4, len(rows))
			self.assertEqual('test_m2', rows[0]['failed_module'])
			self.assertEqual([], LandAttemptLedger.read_recent(base, ledger_path=lp, turn_key='other-tk'))
	# @used-by :mod:`unittest`
	def test_02_escalation_blocks_repeat_unrelated_timeout_and_worker_downgrade_but_allows_related_and_repair(self) -> None:
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_w4_repo(base)
			lp = base / 'land-attempts.jsonl'
			head = _git(repo, 'rev-parse', 'main')
			_commit_w4(wt, 'scripts/app_a.py', 'def val_a() -> int:\n\treturn 2\n', 'edit app_a')
			t_fail = {'valid': False, 'stage': 'tests', 'test_result': {'failed_module': 'test_other_0', 'timed_out': False, 'failure_output': 'RuntimeError: Timed out waiting for pipe'}}
			LandAttemptLedger.record(repo, worktree=wt, candidate_tree_sha='t1', main_head_sha=head, workers=4, res=t_fail, ledger_path=lp, turn_key='tk-2')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-2'))
			down_err = LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=3, ledger_path=lp, turn_key='tk-2')
			self.assertIsNotNone(down_err)
			self.assertEqual('exec1_harness_defect_escalation', down_err['stage'])
			LandAttemptLedger.record(repo, worktree=wt, candidate_tree_sha='t2', main_head_sha=head, workers=4, res=t_fail, ledger_path=lp, turn_key='tk-2')
			rep_err = LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-2')
			self.assertIsNotNone(rep_err)
			self.assertEqual('exec1_harness_defect_escalation', rep_err['stage'])
			wt_fix = base / 'wt-fix'
			_git(repo, 'worktree', 'add', '-b', 'task/fix-runner', str(wt_fix), 'main')
			_commit_w4(wt_fix, 'scripts/Df/Harness/TestRunner/ProcessTree.py', 'X = 2\n', 'fix runner')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt_fix, 'task/fix-runner', target_branch='main', workers=3, ledger_path=lp, turn_key='tk-2'))
			LandAttemptLedger.record(repo, worktree=wt_fix, candidate_tree_sha='t3', main_head_sha=head, workers=4, res={'valid': True, 'landed': True}, ledger_path=lp, turn_key='tk-2')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-2'))
			rel_fail = {'valid': False, 'stage': 'tests', 'test_result': {'failed_module': 'test_app_a', 'timed_out': True, 'failure_output': 'Timed out'}}
			LandAttemptLedger.record(repo, worktree=wt, candidate_tree_sha='t4', main_head_sha=head, workers=4, res=rel_fail, ledger_path=lp, turn_key='tk-2')
			LandAttemptLedger.record(repo, worktree=wt, candidate_tree_sha='t5', main_head_sha=head, workers=4, res=rel_fail, ledger_path=lp, turn_key='tk-2')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=4, ledger_path=lp, turn_key='tk-2'))
	# @used-by :mod:`unittest`
	def test_03_land_timeout_incident_detector_and_command_incident_classifier_integration(self) -> None:
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		from Df.Harness.Perf.LandTimeoutIncidentDetector import LandTimeoutIncidentDetector
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			lp = base / 'land-attempts.jsonl'
			LandAttemptLedger.record(base, worktree=base / 'wt', candidate_tree_sha='a', main_head_sha='h1', workers=4, res={'valid': False, 'stage': 'tests', 'test_result': {'failed_module': 'test_other_0', 'timed_out': False, 'failure_output': 'TimeoutError: pipe'}}, ledger_path=lp, turn_key='tk-3')
			LandAttemptLedger.record(base, worktree=base / 'wt', candidate_tree_sha='b', main_head_sha='h1', workers=3, res={'valid': False, 'stage': 'tests', 'test_result': {'failed_module': 'test_other_1', 'timed_out': True, 'failure_output': 'Timed out'}}, ledger_path=lp, turn_key='tk-3')
			found = LandTimeoutIncidentDetector.detect(base, ledger_path=lp, turn_key='tk-3')
			kinds = {it['kind'] for it in found}
			self.assertIn('land_timeout_escalation', kinds)
			self.assertIn('land_worker_downgrade', kinds)
			esc_out = json.dumps({'valid': False, 'landed': False, 'stage': 'exec1_harness_defect_escalation', 'error': 'Worker downgrade 4 -> 3 blocked per EXEC-1'})
			hit = CommandIncidentClassifier.classify_command_output('python scripts/harness.py worktree-land wt', esc_out, 1)
			self.assertIsNotNone(hit)
			self.assertEqual('land_timeout_escalation', hit['kind'])
			rep = CommandIncidentClassifier.detect_repeated_infra_incidents([], {'start_step': 2}, turn_state={'land_attempts_path': str(lp), 'turn_key': 'tk-3'})
			self.assertTrue(any(('land_timeout_escalation' == it['kind'] for it in rep)), rep)
	# @used-by :mod:`unittest`
	def test_04_worktree_lander_and_batch_lander_record_attempts_and_block_on_escalation(self) -> None:
		from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_w4_repo(base)
			lp = base / 'land-attempts.jsonl'
			_commit_w4(wt, 'scripts/app_a.py', 'def val_a() -> int:\n\treturn 3\n', 'feat')
			calls: list[int] = []
			# @used-by :meth:`W4LandTimeoutEscalationTests.test_04_worktree_lander_and_batch_lander_record_attempts_and_block_on_escalation()`
			def _fail_timeout(*_a, **_kw):
				calls.append(1)
				return {'ok': False, 'total_tests': 1, 'failed_module': 'test_other_0', 'timed_out': False, 'failure_output': 'RuntimeError: Timed out waiting'}
			cfg = {'target_branch': 'main', 'run_tests': True, 'workers': 4, 'no_tests_reason': None, 'push': False, 'remove': False, 'owner': 'o1', 'leases_dir': base / 'leases', 'wait_timeout': 5.0, 'post_merge_fn': None, 'promote_snapshot': False, 'snapshot_store': None, 'tag': False, 'health_fn': lambda _r: {'ok': True}, 'land_attempts_path': lp}
			with patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=_fail_timeout), patch('Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
				r1 = WorktreeLander(repo, wt, 'task/feat-a', cfg).land()
				self.assertFalse(r1['valid'])
				self.assertEqual(1, len(calls))
				r2 = WorktreeLander(repo, wt, 'task/feat-a', {**cfg, 'workers': 3}).land()
				self.assertFalse(r2['valid'])
				self.assertEqual('exec1_harness_defect_escalation', r2['stage'])
				self.assertEqual(1, len(calls))
				wt_b = base / 'wt-b'
				_git(repo, 'worktree', 'add', '-b', 'task/feat-b', str(wt_b), 'main')
				_commit_w4(wt_b, 'scripts/app_b.py', 'VAL_B = 1\n', 'feat b')
				rb = BatchWorktreeLander((wt, wt_b), {**cfg, 'workers': 3, 'worktrees_dir': base / 'staging'}).land()
				self.assertFalse(rb['valid'])
				self.assertTrue(rb.get('batch'))
				self.assertEqual('exec1_harness_defect_escalation', rb['stage'])
				self.assertEqual(1, len(calls))
	# @used-by :mod:`unittest`
	def test_05_diff_coverage_select_targeted_test_modules_finds_tests_live_modules(self) -> None:
		from Df.Harness.Tdd.DiffCoverage import DiffCoverage
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_repo, wt = _seed_w4_repo(base)
			_commit_w4(wt, 'scripts/Df/Harness/Text/Browser/chrome_ext.py', 'def ext_ok() -> bool:\n\treturn True\ndef ext_new() -> int:\n\treturn 1\n', 'add ext_new')
			mods = DiffCoverage.select_targeted_test_modules(wt, ['scripts/Df/Harness/Text/Browser/chrome_ext.py'], base_ref='main', include_working_tree=False)
			self.assertIn((wt / 'tests/live/test_live_chrome_ext.py').resolve(), [m.resolve() for m in mods])
	# @used-by :mod:`unittest`
	def test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind(self) -> None:
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt = _seed_w4_repo(base)
			head = _git(repo, 'rev-parse', 'main')
			_commit_w4(wt, 'scripts/app_a.py', 'def val_a() -> int:\n\treturn 9\n', 'edit app_a')
			lp = LandAttemptLedger.default_path(repo)
			rec_lease = LandAttemptLedger.record(repo, worktree=wt, candidate_tree_sha='t0', main_head_sha=head, workers=4, res={'valid': False, 'stage': 'lease_timeout', 'error': 'Timed out waiting for FIFO landing lease'}, ledger_path=lp, turn_key='')
			self.assertFalse(rec_lease['timeout_signature'])
			rec_def = LandAttemptLedger.record(repo, worktree=wt, candidate_tree_sha='t1', main_head_sha=head, workers=None, res={'valid': False, 'stage': 'tests', 'test_result': {'failed_module': 'test_other_0', 'timed_out': False, 'workers': 4, 'failure_output': 'RuntimeError: Timed out'}}, ledger_path=lp, turn_key='')
			self.assertEqual(4, rec_def['workers'])
			down = LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=3, ledger_path=lp)
			self.assertIsNotNone(down)
			self.assertEqual('exec1_harness_defect_escalation', down['stage'])
			idx_p = TestImpactIndex.save(base / 'impact.json', {'anchor_commit_sha': head, 'aspect_to_tests': {'sym:scripts/app_a.py::val_a': ['tests/test_other_0.py::TO0::test_ok']}, 'config_hashes': {}, 'schema_version': TestImpactIndex.SCHEMA_VERSION, 'selective_commits_since_anchor': 0, 'symbol_hashes': {}, 'updated_at': '2026-12-23T00:00:00+00:00'})
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=3, ledger_path=lp, impact_index_path=idx_p))
			wt_fix = base / 'wt-fix'
			_git(repo, 'worktree', 'add', '-b', 'task/fix-b', str(wt_fix), 'main')
			_commit_w4(wt_fix, 'scripts/Df/Harness/TestRunner/ProcessTree.py', 'X = 9\n', 'fix in second wt')
			self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(repo, wt, 'task/feat-a', target_branch='main', workers=3, ledger_path=lp, extra_worktrees=(wt_fix,)))
			LandAttemptLedger.record(repo, worktree=wt, candidate_tree_sha='t2', main_head_sha=head, workers=3, res={'valid': False, 'stage': 'tests', 'test_result': {'failed_module': 'test_other_1', 'timed_out': True, 'workers': 3, 'failure_output': 'Timed out'}}, ledger_path=lp, turn_key='')
			prod_rep = CommandIncidentClassifier.detect_repeated_infra_incidents([], {'start_step': 1, 'started_at': '2020-01-01T00:00:00+00:00'}, turn_state={'key': 'real-turn-key', 'project_root': str(repo)})
			self.assertTrue(any(('land_timeout_escalation' == it['kind'] for it in prod_rep)), prod_rep)
			trace_rows = [{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py worktree-land wt'}}]}, {'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n' + json.dumps({'valid': False, 'stage': 'exec1_harness_defect_escalation', 'error': 'blocked'})}]
			tr_rep = CommandIncidentClassifier.detect_repeated_infra_incidents(trace_rows, {'start_step': 1})
			self.assertEqual(['land_timeout_escalation'], [it['kind'] for it in tr_rep])
if '__main__' == __name__:
	unittest.main()