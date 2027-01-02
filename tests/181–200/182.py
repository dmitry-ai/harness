# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
from Df.Harness.Perf.LandTimeoutIncidentDetector import LandTimeoutIncidentDetector
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.UnittestDurationRunner import UnittestDurationRunner
import json
import os
import tempfile
import unittest
# 2026-12-30
# "Implement local warm anti-jitter retries in duration test runners":
# https://github.com/dmitry-ai/harness/issues/1396
class T182(unittest.TestCase):
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(2, PerTestDurationPlugin.MAX_LOCAL_RETRIES)
		pl = PerTestDurationPlugin(shards_dir=None)
		logged, seen_next = ([], [])
		item = SimpleNamespace(ihook=SimpleNamespace(pytest_runtest_logfinish=lambda **_k: None, pytest_runtest_logreport=lambda report: logged.append(report), pytest_runtest_logstart=lambda **_k: None), location=('t.py', 1, 't1'), nodeid='tests/1–20/1.py::T1::t1')
		durs = iter((0.15, 0.02))
		# @used-by :meth:`T182.t1()`
		def _proto(it, *, log=True, nextitem=None):
			seen_next.append((log, nextitem))
			rep = SimpleNamespace(duration=next(durs), longrepr=None, nodeid=it.nodeid, outcome='passed', when='call')
			pl.record_report(rep)
			return [rep]
		with patch('_pytest.runner.runtestprotocol', side_effect=_proto):
			self.assertTrue(pl.pytest_runtest_protocol(item, 'next-item'))
		# 2027-01-01
		# "Enable fixture-preserving warm duration retries in shard-mode test runners":
		# https://github.com/dmitry-ai/harness/issues/1631
		# RATCHET-OK: Issue #1631 propagates real nextitem on every attempt so pytest preserves class/module/session fixtures
		self.assertEqual([(False, 'next-item'), (False, 'next-item')], seen_next)
		self.assertTrue(1 == len(logged) and 'passed' == logged[0].outcome)
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		pl = PerTestDurationPlugin(shards_dir=None)
		logged, calls = ([], [])
		item = SimpleNamespace(ihook=SimpleNamespace(pytest_runtest_logfinish=lambda **_k: None, pytest_runtest_logreport=lambda report: logged.append(report), pytest_runtest_logstart=lambda **_k: None), location=('t.py', 1, 't2'), nodeid='tests/1–20/1.py::T1::t2')
		# @used-by :meth:`T182.t2()`
		def _slow(it, *, log=True, nextitem=None):
			calls.append(nextitem)
			rep = SimpleNamespace(duration=0.14, longrepr=None, nodeid=it.nodeid, outcome='passed', when='call')
			pl.record_report(rep)
			return [rep]
		with patch('_pytest.runner.runtestprotocol', side_effect=_slow):
			self.assertTrue(pl.pytest_runtest_protocol(item, 'nxt'))
		# 2027-01-01
		# "Enable fixture-preserving warm duration retries in shard-mode test runners":
		# https://github.com/dmitry-ai/harness/issues/1631
		# RATCHET-OK: Issue #1631 enables warm in-process retries in shard mode and propagates real nextitem on every attempt
		self.assertEqual(['nxt', 'nxt', 'nxt'], calls)
		self.assertTrue(1 == len(logged) and 'failed' == logged[0].outcome and 'PER-TEST-DURATION-GATE' in str(logged[0].longrepr))
		with tempfile.TemporaryDirectory() as td:
			with patch('_pytest.runner.runtestprotocol', side_effect=_slow):
				self.assertTrue(PerTestDurationPlugin(shards_dir=Path(td)).pytest_runtest_protocol(item, 'nxt'))
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual(2, UnittestDurationRunner.MAX_LOCAL_RETRIES)
		tdir = Path(__file__).resolve().parents[1]
		ticks = iter((1.0, 1.16, 2.0, 2.02))
		rc = UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(ticks))
		self.assertEqual(0, rc)
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir = Path(__file__).resolve().parents[1]
		slow_ticks = iter((1.0, 1.15, 2.0, 2.14, 3.0, 3.13))
		self.assertEqual(1, UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(slow_ticks)))
		fail_ticks = iter((1.0, 1.25))
		with patch.object(TestLayoutSpecification, 'is_test_method_name', return_value=False):
			self.assertEqual(1, UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(fail_ticks)))
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2027-01-02
		# "Replace ACTIVE_REPAIR_TTL_SECONDS with owner passport and LivenessProbe in LandTimeoutEscalationSpecification (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1689
		self.assertEqual('awaiting_active_repair_worktree', LandTimeoutEscalationSpecification.AWAITING_REPAIR_STAGE)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt, sib, lp, tdir = (root / 'wt', root / 'sib', root / 'la.jsonl', root / 'ꘖ/Ⰿ/♕/turns')
			for d in (wt, sib, tdir):
				d.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(tdir / 'tk-fix.json').write_text(json.dumps({'conversation_id': 'c-fix', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
			(sib / '.harness-owner.json').write_text(json.dumps({'owner_conversation_id': 'c-fix', 'owner_turn_key': 'tk-fix', 'platform': 'antigravity'}), encoding='utf-8')
			porc = f'worktree {root.as_posix()}\nbranch refs/heads/main\n\nworktree {wt.as_posix()}\nbranch refs/heads/task/a\n\nworktree {sib.as_posix()}\nbranch refs/heads/task/fix\n'.encode()
			with patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: SimpleNamespace(returncode=0, stdout=porc if 'worktree' == a[0] else (b' M scripts/Df/Harness/Tdd/PerTestDurationGate.py\n' if 'status' == a[0] else b''))), patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_RUNNING_LIVE):
				for stg in ('transient_host_contention', 'awaiting_active_repair_worktree'):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda s=stg: {'error': s, 'landed': False, 'stage': s, 'valid': False}, ledger_path=lp, turn_key='tk')
				self.assertEqual([], LandAttemptLedger.read_recent(root, ledger_path=lp))
				for _ in range(2):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '46', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk')
				res = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
		self.assertTrue(None is not res and 'awaiting_active_repair_worktree' == res['stage'] and 'task/fix' == res['active_repair_branch'])
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			# 2027-01-02
			# "Replace ACTIVE_REPAIR_TTL_SECONDS with owner passport and LivenessProbe in LandTimeoutEscalationSpecification (Slice S6)":
			# https://github.com/dmitry-ai/harness/issues/1689
			wt, sib, lp, tdir = (root / 'wt', root / 'sib', root / 'la.jsonl', root / 'ꘖ/Ⰿ/♕/turns')
			for d in (wt, sib, tdir):
				d.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(tdir / 'tk-stale.json').write_text(json.dumps({'conversation_id': 'c-stale', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
			(sib / '.harness-owner.json').write_text(json.dumps({'owner_conversation_id': 'c-stale', 'owner_turn_key': 'tk-stale', 'platform': 'antigravity'}), encoding='utf-8')
			porc = f'worktree {sib.as_posix()}\nbranch refs/heads/task/stale\n'.encode()
			with patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: SimpleNamespace(returncode=0, stdout=porc if 'worktree' == a[0] else (b' M scripts/Df/Harness/Tdd/PerTestDurationGate.py\n' if 'status' == a[0] else b''))), patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
				for _ in range(2):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '46', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk')
				res = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
		self.assertTrue(None is not res and LandTimeoutEscalationSpecification.ESCALATION_STAGE == res['stage'])
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertEqual(2, PerTestDurationGate.MAX_OVERFLOW_CONFIRM_BATCHES)
		with tempfile.TemporaryDirectory() as td:
			root, sdir = (Path(td).resolve(), Path(td).resolve() / 'shards')
			(root / 'tests').mkdir(parents=True)
			sdir.mkdir()
			(sdir / 'w15.json').write_text(json.dumps({f'tests/1–20/1.py::T1::t{i}': {'call': 0.14, 'setup': 0.0, 'teardown': 0.0, 'total': 0.14} for i in range(1, 16)}), encoding='utf-8')
			att: list[int] = []
			ok15, _, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=15, diff_files=(), confirm_fn=lambda _t, nids: (att.append(len(nids)) or {n: {'call': 0.02 if 3 == len(att) else 0.14, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.02 if 3 == len(att) else 0.14} for n in nids}))
			self.assertTrue(ok15 and [15, 15, 15] == att)
			(sdir / 'w15.json').unlink()
			ov = {f'tests/1–20/2.py::T2::t{i}': {'call': 0.15, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15} for i in range(1, 70)}
			ov['tests/1–20/9.py::T9::t1'] = {'call': 0.11, 'setup': 0.0, 'teardown': 0.0, 'total': 0.11}
			(sdir / 'w70.json').write_text(json.dumps(ov), encoding='utf-8')
			seen_ov: list[list[str]] = []
			with patch.object(DiffCoverage, 'select_targeted_test_modules', return_value=[root / 'tests/1–20/9.py']):
				ok70, _, tel70 = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=70, diff_files=('scripts/a.py',), confirm_fn=lambda _t, nids: (seen_ov.append(list(nids)) or {n: {'call': 0.13 if '9.py' in n else 0.02, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.13 if '9.py' in n else 0.02} for n in nids}))
		self.assertTrue((not ok70) and 'tests/1–20/9.py::T9::t1' in seen_ov[0] and 10 == tel70['unconfirmed_overflow_count'] and 'tests/1–20/9.py::T9::t1' in tel70['touched_breaches'])
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			br = {'tests/1–20/1.py::T1::t1': {'call': 0.14, 'setup': 0.0, 'teardown': 0.0, 'total': 0.14}}
			tel = {'candidate_count': 15, 'confirmed_breaches': br, 'touched_breaches': {}, 'untouched_breaches': br}
			anc = lambda _e: (True, 1, {'ok': True, 'total_tests': 15}, {'valid': True})
			with patch.object(PerTestDurationGate, 'evaluate', return_value=(False, ['slow'], tel)):
				with patch.object(PerTestDurationGate, 'reconfirm_nodeids', return_value={}):
					ok_rec, _, res_rec, _ = LandSuiteRunner(root, 'main', workers=1).run_suite(root / 'tests', anchor_fn=anc)
				with patch.object(PerTestDurationGate, 'reconfirm_nodeids', side_effect=TimeoutError('barrier busy')):
					ok_to, _, res_to, _ = LandSuiteRunner(root, 'main', workers=1).run_suite(root / 'tests', anchor_fn=anc)
				with patch.object(PerTestDurationGate, 'reconfirm_nodeids', return_value=br):
					ok_p, _, res_p, _ = LandSuiteRunner(root, 'main', workers=1).run_suite(root / 'tests', anchor_fn=anc)
		self.assertTrue(ok_rec and res_rec['host_contention_recovered'] and (not ok_to) and 'transient_host_contention' == res_to['failure_stage'])
		self.assertTrue((not ok_p) and 'duration_ratchet' == res_p['failure_stage'])
		self.assertEqual({}, PerTestDurationGate.reconfirm_nodeids(Path('.'), ['tests/1–20/1.py::T1::t1'], confirm_fn=lambda _t, _n: {'tests/1–20/1.py::T1::t1': {'call': 0.01, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.01}}))
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'tests').mkdir()
			plan = {'blocked_error': None, 'diff_info': {'executable_files': ['scripts/a.py'], 'is_executable': True}, 'should_run_tests': True}
			fake_res = {'error': 'barrier contention detail', 'failure_stage': 'transient_host_contention', 'ok': False}
			git_ok = lambda _r, *_a: SimpleNamespace(returncode=0, stderr='', stdout='')
			with patch('agent_tools.python_integrity.verify_worktree_python_changes', return_value=[]), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]), patch('agent_tools.tdd.diff_executability.resolve_land_test_plan', return_value=plan), patch.object(TestLayoutSpecification, 'missing_harness_regression_test_error', return_value=None), patch.object(DiffCohesionSpecification, 'check_worktree', return_value=None), patch.object(DiffCoverage, 'find_added_production_functions', return_value={}), patch.object(LandSuiteRunner, 'run_suite', return_value=(False, 1, fake_res, {'valid': True})):
				err, _, _, _ = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=True, workers=1, git_exec_fn=git_ok).verify()
		self.assertTrue(None is not err and 'transient_host_contention' == err['stage'] and 'barrier contention detail' == err['error'])
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		cmd = 'python harness.py worktree-land C:/wt --push --tag --remove'
		esc_out = 'Command exited with code 2.\nCommand output:\n{"stage": "exec1_harness_defect_escalation", "valid": false, "error": "repeat"}'
		ok_trunc = 'Command exited with code 0.\nCommand output:\n{\n  "landed": true,\n  "valid": true,\n  "module_durations": {'
		self.assertIsNone(CommandIncidentClassifier.classify_command_output(cmd, ok_trunc, 0))
		self.assertEqual('land_timeout_escalation', CommandIncidentClassifier.classify_command_output(cmd, esc_out, 2)['kind'])
		rows_ok = [{'step_index': 10, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': esc_out, 'step_index': 11, 'type': 'GENERIC'}, {'step_index': 20, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Tool is running as a background task with task id: c/task-9', 'step_index': 21, 'type': 'GENERIC'}, {'content': f'Task id "c/task-9" finished with result:\n{ok_trunc}', 'step_index': 25, 'type': 'SYSTEM_MESSAGE'}]
		self.assertEqual([], CommandIncidentClassifier.detect_repeated_infra_incidents(rows_ok, {'start_step': 0}))
		rows_new = [*rows_ok, {'step_index': 30, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': esc_out, 'step_index': 31, 'type': 'GENERIC'}]
		inc = CommandIncidentClassifier.detect_repeated_infra_incidents(rows_new, {'start_step': 0})
		self.assertTrue(1 == len(inc) and 30 == inc[0]['step'])
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		cmd = 'python harness.py worktree-land C:/wt --push --tag --remove'
		esc_out = 'Command exited with code 2.\nCommand output:\n{"stage": "exec1_harness_defect_escalation", "valid": false, "error": "repeat"}'
		rows = [{'created_at': '2026-12-30T10:00:00+00:00', 'step_index': 10, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': esc_out, 'step_index': 11, 'type': 'GENERIC'}]
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / 'ꘖ/data/turns'
			tdir.mkdir(parents=True)
			(tdir / ExecutionReceiptRepository.RECEIPT_FILENAME).write_text(json.dumps({'conversation_id': 'c1', 'kind': ExecutionReceiptRepository.WORKTREE_LAND_KIND, 'landed': True, 'ts': '2026-12-30T10:05:00+00:00', 'turn_key': 'tk1', 'valid': True}) + '\n', encoding='utf-8')
			ts = {'conversation_id': 'c1', 'key': 'tk1', 'project_root': str(Path(td).resolve()), 'runtime_store_dir': str(tdir), 'turns_dir': str(tdir)}
			self.assertEqual([], CommandIncidentClassifier.detect_repeated_infra_incidents(rows, {'conversation_id': 'c1', 'start_step': 0}, turn_state=ts))
			(tdir / ExecutionReceiptRepository.RECEIPT_FILENAME).write_text(json.dumps({'conversation_id': 'c1', 'kind': ExecutionReceiptRepository.WORKTREE_LAND_KIND, 'landed': True, 'ts': '2026-12-30T09:55:00+00:00', 'turn_key': 'tk1', 'valid': True}) + '\n', encoding='utf-8')
			still = CommandIncidentClassifier.detect_repeated_infra_incidents(rows, {'conversation_id': 'c1', 'start_step': 0}, turn_state=ts)
		self.assertTrue(1 == len(still) and 'land_timeout_escalation' == still[0]['kind'])
		self.assertEqual([], LandTimeoutIncidentDetector.collect_trace_incidents([(10, {'detail': 'e', 'kind': 'land_timeout_escalation', 'stage': 'exec1_harness_defect_escalation'})], 2, last_land_success_step=20))
	# 2026-12-31
	# "De-flake small untouched duration breaches in LandSuiteRunner":
	# https://github.com/dmitry-ai/harness/issues/1554
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		self.assertEqual(5, LandSuiteRunner.MAX_UNTOUCHED_DEFLAKE_COUNT)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			br2 = {f'tests/1–20/{i}.py::T{i}::t1': {'call': 0.14, 'setup': 0.0, 'teardown': 0.0, 'total': 0.14} for i in (1, 2)}
			br6 = {f'tests/1–20/{i}.py::T{i}::t1': {'call': 0.14, 'setup': 0.0, 'teardown': 0.0, 'total': 0.14} for i in range(1, 7)}
			anc = lambda _e: (True, 1, {'ok': True, 'total_tests': 10}, {'valid': True})
			tel_sm = {'candidate_count': 2, 'confirmed_breaches': br2, 'touched_breaches': {}, 'untouched_breaches': br2}
			with patch.object(PerTestDurationGate, 'evaluate', return_value=(False, ['slow'], tel_sm)):
				with patch.object(PerTestDurationGate, 'reconfirm_nodeids', return_value={}) as m_rec:
					ok_rec, _, res_rec, _ = LandSuiteRunner(root, 'main', workers=1).run_suite(root / 'tests', anchor_fn=anc)
				with patch.object(PerTestDurationGate, 'reconfirm_nodeids', return_value=br2):
					ok_p, _, res_p, _ = LandSuiteRunner(root, 'main', workers=1).run_suite(root / 'tests', anchor_fn=anc)
			for bad_tel in ({'candidate_count': 2, 'confirmed_breaches': br2, 'touched_breaches': br2, 'untouched_breaches': {}}, {'candidate_count': 6, 'confirmed_breaches': br6, 'touched_breaches': {}, 'untouched_breaches': br6}):
				with patch.object(PerTestDurationGate, 'evaluate', return_value=(False, ['slow'], bad_tel)), patch.object(PerTestDurationGate, 'reconfirm_nodeids', side_effect=AssertionError('must not retry')):
					self.assertFalse(LandSuiteRunner(root, 'main', workers=1).run_suite(root / 'tests', anchor_fn=anc)[0])
		self.assertTrue(ok_rec and res_rec['host_contention_recovered'] and 1 == m_rec.call_count and (not ok_p) and 'duration_ratchet' == res_p['failure_stage'])
	# 2027-01-01
	# "Enable fixture-preserving warm duration retries in shard-mode test runners":
	# https://github.com/dmitry-ai/harness/issues/1631
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		from Df.Harness.Receipt.WarmDurationRetryPolicy import WarmDurationRetryPolicy
		self.assertEqual((2, False, True), (WarmDurationRetryPolicy.MAX_LOCAL_RETRIES, WarmDurationRetryPolicy.should_enforce_local(Path('.')), WarmDurationRetryPolicy.should_enforce_local(None)))
		with tempfile.TemporaryDirectory() as td:
			sdir, logged, calls = (Path(td).resolve(), [], [])
			pl = PerTestDurationPlugin(shards_dir=sdir)
			ih = SimpleNamespace(pytest_runtest_logfinish=lambda **_k: None, pytest_runtest_logreport=lambda report: logged.append(report), pytest_runtest_logstart=lambda **_k: None)
			seq = iter((('passed', 0.16), ('passed', 0.02), ('passed', 0.15), ('passed', 0.14), ('passed', 0.13), ('failed', 0.17)))
			# @used-by :meth:`T182.t13()`
			def _proto(it, *, log=True, nextitem=None):
				calls.append((log, nextitem))
				out, dur = next(seq)
				rep = SimpleNamespace(duration=dur, longrepr=None, nodeid=it.nodeid, outcome=out, when='call')
				pl.record_report(rep)
				return [rep]
			with patch('_pytest.runner.runtestprotocol', side_effect=_proto):
				for nid, nxt in (('tests/1–20/1.py::T1::t1', 'nxt'), ('tests/1–20/1.py::T1::t2', 'nxt2'), ('tests/1–20/1.py::T1::t3', 'nxt3')):
					self.assertTrue(pl.pytest_runtest_protocol(SimpleNamespace(ihook=ih, location=('t.py', 1, 't'), nodeid=nid), nxt))
			pl.flush()
			recs = PerTestDurationGate.load_shards(sdir)
		self.assertEqual(([(False, 'nxt'), (False, 'nxt'), (False, 'nxt2'), (False, 'nxt2'), (False, 'nxt2'), (False, 'nxt3')], ('passed', 'passed', 'failed'), (0.02, 0.13, 0.17)), (calls, tuple((r.outcome for r in logged)), (recs['tests/1–20/1.py::T1::t1']['total'], recs['tests/1–20/1.py::T1::t2']['total'], recs['tests/1–20/1.py::T1::t3']['total'])))
	# 2027-01-01
	# "Enable fixture-preserving warm duration retries in shard-mode test runners":
	# https://github.com/dmitry-ai/harness/issues/1631
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		tdir = Path(__file__).resolve().parents[1]
		with tempfile.TemporaryDirectory() as td:
			s1, s2 = (Path(td).resolve() / 's1', Path(td).resolve() / 's2')
			s1.mkdir()
			s2.mkdir()
			warm_ticks = iter((1.0, 1.16, 2.0, 2.02))
			rc1 = UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=s1, perf_counter_fn=lambda: next(warm_ticks))
			slow_ticks = iter((1.0, 1.15, 2.0, 2.14, 3.0, 3.13))
			rc2 = UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=s2, perf_counter_fn=lambda: next(slow_ticks))
			rec1, rec2 = (PerTestDurationGate.load_shards(s1), PerTestDurationGate.load_shards(s2))
		self.assertEqual((0, 0), (rc1, rc2))
		self.assertAlmostEqual(0.02, rec1['tests/1–20/1.py::T1::t2']['total'], places=6)
		self.assertAlmostEqual(0.13, rec2['tests/1–20/1.py::T1::t2']['total'], places=6)
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, wt, lp = (Path(td).resolve(), Path(td).resolve() / 'wt', Path(td).resolve() / 'la.jsonl')
			wt.mkdir()
			mk = lambda ms: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'confirmed_breaches': {f'tests/1–20/{m}.py::T{m}::t1': {'total': 0.14} for m in ms}, 'failed_module': ms[0], 'ok': False, 'touched_breaches': {}}, 'valid': False}
			with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')):
				r1 = LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk(('20', '21')), ledger_path=lp, turn_key='tk')
				r2 = LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk(('239',)), ledger_path=lp, turn_key='tk')
				pre2 = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
				r3 = LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk(('78',)), ledger_path=lp, turn_key='tk')
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk(('31',)), ledger_path=lp, turn_key='tk')
				pre4 = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
				rows = LandAttemptLedger.read_recent(root, ledger_path=lp)
		self.assertEqual((['20', '21'], False, 'duration_ratchet', 'transient_host_contention', None, 'transient_host_contention'), (rows[0]['failed_modules'], rows[0]['has_touched_breaches'], r1['stage'], r2['stage'], pre2, r3['stage']))
		self.assertTrue(None is not pre4 and LandTimeoutEscalationSpecification.ESCALATION_STAGE == pre4['stage'] and 'PerTestDurationGate' in pre4['error'])
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, wt, lp1, lp2 = (Path(td).resolve(), Path(td).resolve() / 'wt', Path(td).resolve() / 'ov.jsonl', Path(td).resolve() / 'ts.jsonl')
			wt.mkdir()
			mk = lambda stg, ms: {'error': 'fail', 'landed': False, 'stage': stg, 'test_result': {'confirmed_breaches': {f'tests/1–20/{m}.py::T{m}::t1': {'total': 0.14} for m in ms}, 'failed_module': ms[0], 'ok': False, 'touched_breaches': {}}, 'valid': False}
			with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')):
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk('duration_ratchet', ('20', '31')), ledger_path=lp1, turn_key='tk')
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk('duration_ratchet', ('31', '78')), ledger_path=lp1, turn_key='tk')
				ov_pre = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp1)
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk('tests', ('20',)), ledger_path=lp2, turn_key='tk')
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk('tests', ('78',)), ledger_path=lp2, turn_key='tk')
				ts_pre = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp2)
		self.assertTrue(None is not ov_pre and LandTimeoutEscalationSpecification.ESCALATION_STAGE == ov_pre['stage'] and '31' in ov_pre['error'])
		self.assertTrue(None is not ts_pre and LandTimeoutEscalationSpecification.ESCALATION_STAGE == ts_pre['stage'])
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, wt, lp1, lp2 = (Path(td).resolve(), Path(td).resolve() / 'wt', Path(td).resolve() / 'f1.jsonl', Path(td).resolve() / 'f3.jsonl')
			wt.mkdir()
			ent = LandAttemptLedger.record(root, worktree=wt, candidate_tree_sha='c', main_head_sha='m', workers=2, res={'landed': False, 'stage': 'duration_ratchet', 'test_result': {'confirmed_breaches': {'tests/1–20/20.py::T20::t1': {'total': 0.14}}, 'untouched_breaches': {'tests/1–20/20.py::T20::t1': {'total': 0.14}, 'tests/1–20/99.py::T99::t1': {'total': 0.14}}}, 'valid': False}, ledger_path=lp1, turn_key='tk')
			mk_u = lambda m: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'confirmed_breaches': {f'tests/1–20/{m}.py::T{m}::t1': {'total': 0.14}}, 'failed_module': m, 'ok': False, 'touched_breaches': {}}, 'valid': False}
			mk_t = lambda m: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'confirmed_breaches': {'tests/1–20/10.py::T10::t1': {'total': 0.14}, f'tests/1–20/{m}.py::T{m}::t1': {'total': 0.14}}, 'failed_module': '10', 'ok': False, 'touched_breaches': {'tests/1–20/10.py::T10::t1': {'total': 0.14}}}, 'valid': False}
			with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')), patch.object(DiffCoverage, 'select_targeted_test_modules', return_value=[wt / 'tests/1–20/10.py']):
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk_u('21'), ledger_path=lp1, turn_key='tk')
				r_touch = LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk_t('78'), ledger_path=lp1, turn_key='tk')
			with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'scripts/a.py\n')), patch.object(DiffCoverage, 'select_targeted_test_modules', return_value=[wt / 'tests/1–20/10.py']):
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk_t('20'), ledger_path=lp2, turn_key='tk')
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: mk_t('78'), ledger_path=lp2, turn_key='tk')
				pre_mix = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp2)
		self.assertEqual((['20'], 'duration_ratchet', None), (ent['failed_modules'], r_touch['stage'], pre_mix))
	# 2027-01-01
	# "Honor unrestricted CLI policy in LandTimeoutEscalationSpecification preflight":
	# https://github.com/dmitry-ai/harness/issues/1639
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		with tempfile.TemporaryDirectory() as td:
			root, wt, lp, lp_ok = (Path(td).resolve(), Path(td).resolve() / 'wt', Path(td).resolve() / 'la.jsonl', Path(td).resolve() / 'ok.jsonl')
			wt.mkdir()
			with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')):
				for _ in range(2):
					LandAttemptLedger.record(root, worktree=wt, candidate_tree_sha='c', main_head_sha='m', workers=2, res={'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '46', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk')
				with patch.object(StageAdapter, 'resolve_live_policy', side_effect=AssertionError('must not resolve when clean')):
					self.assertIsNone(LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp_ok))
				outs, scans = ([], [])
				for pol in (TurnAspectPolicy.empty(), TurnAspectPolicy.empty().with_freestyle(True, intrinsic=True), TurnAspectPolicy.empty().with_emergency(True), TurnAspectPolicy.empty().with_freestyle(True)):
					seen: list[bool] = []
					with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol), patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: (seen.append('worktree' == a[0]) or SimpleNamespace(returncode=0, stdout=b''))):
						res = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
						outs.append(res['stage'] if None is not res else None)
						scans.append(any(seen))
		self.assertEqual(([LandTimeoutEscalationSpecification.ESCALATION_STAGE, LandTimeoutEscalationSpecification.ESCALATION_STAGE, None, None], [True, True, False, False]), (outs, scans))
if '__main__' == __name__:
	unittest.main()