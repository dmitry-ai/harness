# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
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
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
# @used-by :func:`_seed_merge_repo()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`SnapshotPromoteIncidentObservabilityTests.test_02_fallback_spike_surfaces_warning_without_blocking_merge_and_turn_timeouts_surface()`
# @used-by :meth:`SnapshotPromoteIncidentObservabilityTests.test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works()`
def _seed_merge_repo(base: Path) -> tuple[Path, Path, str]:
	main_repo = base / 'repo'
	main_repo.mkdir(parents=True)
	_git(main_repo, 'init', '-b', 'main')
	_git(main_repo, 'config', 'user.email', 'test@example.com')
	_git(main_repo, 'config', 'user.name', 'Test')
	(main_repo / 'README.md').write_text('init\n', encoding='utf-8')
	(main_repo / 'scripts').mkdir(parents=True)
	(main_repo / 'scripts/demo.py').write_text('x = 1\n', encoding='utf-8')
	_git(main_repo, 'add', 'README.md', 'scripts/demo.py')
	_git(main_repo, 'commit', '--no-verify', '-m', 'init')
	wt = base / 'wt-hotfix'
	_git(main_repo, 'worktree', 'add', '-b', 'task/hotfix', str(wt), 'main')
	(wt / 'README.md').write_text('hotfix\n', encoding='utf-8')
	_git(wt, 'add', 'README.md')
	_git(wt, 'commit', '--no-verify', '-m', 'hotfix')
	return (main_repo, wt, 'task/hotfix')
# @used-by :meth:`SnapshotPromoteIncidentObservabilityTests.test_01_snapshot_promote_and_phase2_failures_classified_actionable_without_receipts()`
# @used-by :meth:`SnapshotPromoteIncidentObservabilityTests.test_03_repeated_infra_failures_trigger_crash_auditor_while_single_occurrence_does_not()`
# @used-by :meth:`SnapshotPromoteIncidentObservabilityTests.test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works()`
# @used-by :meth:`SnapshotPromoteIncidentObservabilityTests.test_05_turn_scanner_window_priority_stage_disclosure_recovery_parity_truncation_and_ps_vars()`
def _write_trace(base: Path, name: str, rows: list[dict], cid: str) -> dict:
	tx = base / name
	tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	return {'conversation_id': cid, 'native_backend': str(base), 'platform': 'antigravity', 'primary': True, 'source_file': str(tx)}
# @used-by :mod:`unittest`
class SnapshotPromoteIncidentObservabilityTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_snapshot_promote_and_phase2_failures_classified_actionable_without_receipts(self) -> None:
		from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			root = base / 'proj'
			(root / '\ua616/data/turns').mkdir(parents=True)
			cid = 'aaaaaaaa-1111-4111-8111-111111111111'
			promo_json = json.dumps({'error': 'CanaryStructuralBudget: scratch_opens=1 > 0', 'landed': False, 'stage': 'snapshot_promote', 'valid': False})
			rt_json = json.dumps({'error': 'Canary failed', 'promoted': False, 'valid': False})
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Land fix'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py worktree-land C:/wt'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': f'Command exited with code 2.\n\nCommand output:\n{promo_json}'},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py runtime-promote'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': 'Tool is running as a background task with task id: bg-promo'},
				{'step_index': 5, 'type': 'SYSTEM_MESSAGE', 'content': f'Task id "bg-promo" finished with result:\nCommand exited with code 2.\n{rt_json}'},
			]
			turn = {'conversation_id': cid, 'start_step': 0, 'turn_id': f'ag-{cid}-0'}
			nat = _write_trace(base, 'tx1.jsonl', rows, cid)
			tctx = {'native': nat, 'root': root, 'turn': turn, 'turn_state': {'key': 'tk-wt6-1'}}
			fails = CommandHygieneAuditSpecification.detect_cli_failures(tctx)
			actionable = [f for f in fails if not f['harness_cli_only']]
			self.assertEqual(2, len(actionable), fails)
			self.assertTrue(all(('snapshot_promote_failure' == f['kind'] for f in actionable)), actionable)
			self.assertEqual(actionable, [f for f in CommandHygieneAuditSpecification.detect_cli_failures(tctx) if not f['harness_cli_only']])
			clean_blk = [{'clean_body': 'Status: verified_clean — 0 сбоев CLI.', 'companion_track': 'command_hygiene', 'header': '# 5. Работа с командной строкой', 'is_command_hygiene_report': False, 'is_oneline_clean': True}]
			errs = CommandHygieneAuditSpecification.audit_blocks(clean_blk, tctx, mode='problem')
			self.assertTrue(any(('COMMAND_HYGIENE_ONELINE_CLEAN_REJECTED' in e for e in errs)), errs)
			self.assertEqual([], ExecutionReceiptRepository.query(target_path=root, turn_key='tk-wt6-1'))
			self.assertIsNone(CommandIncidentClassifier.classify_command_output('git diff', promo_json, 0))
			self.assertIsNone(CommandIncidentClassifier.classify_command_output('python -m unittest -f tests/test_x.py', promo_json, 1))
	# @used-by :mod:`unittest`
	def test_02_fallback_spike_surfaces_warning_without_blocking_merge_and_turn_timeouts_surface(self) -> None:
		from Df.Harness.Git.WorktreeMerger import WorktreeMerger
		from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wt, branch = _seed_merge_repo(base)
			store = base / 'runtime-store'
			store.mkdir(parents=True)
			(store / 'fallback.log').write_text(''.join((f'2026-12-23T01:00:0{i}+00:00 PreToolUse TimeoutError\n' for i in range(6))), encoding='utf-8')
			fake_snap = {'fallback_audit': {'new_timeout_count': 6, 'since': None, 'spike_detected': True, 'threshold': 5}, 'promoted': True, 'staged': False, 'valid': True}
			merger = WorktreeMerger(main_repo, wt, branch, 'main', run_tests=False, push=False, remove=False, test_runs=1, test_res={'ok': True}, post_merge_fn=None, promote_snapshot=False, snapshot_store=store)
			res = merger._WorktreeMerger__push_and_finish(fake_snap)
			self.assertTrue(res['valid'], res)
			self.assertTrue(res['landed'], res)
			self.assertTrue(any(('spike' in w.lower() for w in (res.get('warnings') or ()))), res)
			cid = 'bbbbbbbb-2222-4222-8222-222222222222'
			repo = HookTimingLogRepository(store)
			repo.append_record({'conversation_id': cid, 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'abc', 'ts': '2026-12-23T02:00:10+00:00'})
			repo.append_record({'conversation_id': cid, 'decision': 'timeout_fallback', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'abc', 'ts': '2026-12-23T02:00:20+00:00'})
			repo.append_record({'conversation_id': cid, 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'abc', 'ts': '2026-12-23T01:00:00+00:00'})
			repo.append_record({'conversation_id': 'cccccccc-3333-4333-8333-333333333333', 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'abc', 'ts': '2026-12-23T02:00:15+00:00'})
			tctx = {'conversation_id': cid, 'runtime_store_dir': store, 'turn': {'completed_at': '2026-12-23T02:01:00+00:00', 'conversation_id': cid, 'started_at': '2026-12-23T02:00:00+00:00', 'turn_id': f'ag-{cid}-0'}}
			found = CommandHygieneAuditSpecification.detect_cli_failures(tctx)
			self.assertEqual(['timeout_deny', 'timeout_fallback'], [f['kind'] for f in found], found)
			self.assertTrue(all((not f['harness_cli_only'] for f in found)))
	# @used-by :mod:`unittest`
	def test_03_repeated_infra_failures_trigger_crash_auditor_while_single_occurrence_does_not(self) -> None:
		from Df.Harness.Hook.CrashAuditor import CrashAuditor
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			root = base / 'proj'
			(root / '\ua616/data/turns').mkdir(parents=True)
			cid = 'dddddddd-4444-4444-8444-444444444444'
			promo_json = json.dumps({'error': 'canary failed', 'landed': False, 'stage': 'snapshot_promote', 'valid': False})
			single_rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Land'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py worktree-land C:/wt'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': f'Command exited with code 2.\n{promo_json}'},
			]
			turn_base = {'conversation_id': cid, 'issue_actions': [], 'start_step': 0, 'turn_id': f'ag-{cid}-0'}
			chk_one = CrashAuditor(root, _write_trace(base, 'one.jsonl', single_rows, cid), turn_base, {'key': 'tk1'}, 'All done cleanly.').run()
			self.assertTrue(chk_one['verified'], chk_one)
			two_rows = [
				*single_rows,
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py worktree-land C:/wt'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': f'Command exited with code 2.\n{promo_json}'},
			]
			nat_two = _write_trace(base, 'two.jsonl', two_rows, cid)
			chk_silent = CrashAuditor(root, nat_two, turn_base, {'key': 'tk2'}, 'All done cleanly.').run()
			self.assertFalse(chk_silent['verified'], chk_silent)
			disclosed = '# \U0001d678. Что сделано\n\nГотово.  \n\n# \U0001d678\U0001d678. Новые проблемы\n\n## 1. Повторный сбой snapshot_promote\n\nПовторный сбой snapshot_promote на шагах 1 и 3.  \n'
			chk_ok = CrashAuditor(root, nat_two, turn_base, {'key': 'tk2'}, disclosed).run()
			self.assertTrue(chk_ok['verified'], chk_ok)
			store = base / 'store-deny'
			repo = HookTimingLogRepository(store)
			repo.append_record({'conversation_id': cid, 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'abc', 'ts': '2026-12-23T03:00:10+00:00'})
			turn_td = {**turn_base, 'completed_at': '2026-12-23T03:05:00+00:00', 'runtime_store_dir': str(store), 'started_at': '2026-12-23T03:00:00+00:00'}
			self.assertTrue(CrashAuditor(root, _write_trace(base, 'empty.jsonl', [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Work'}], cid), turn_td, {'key': 'tk3'}, 'Done.').run()['verified'])
			repo.append_record({'conversation_id': cid, 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'abc', 'ts': '2026-12-23T03:00:20+00:00'})
			chk_td = CrashAuditor(root, _write_trace(base, 'empty2.jsonl', [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Work'}], cid), turn_td, {'key': 'tk4'}, 'Done.').run()
			self.assertFalse(chk_td['verified'], chk_td)
	# @used-by :mod:`unittest`
	def test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works(self) -> None:
		from Df.Harness.Git.WorktreeMerger import WorktreeMerger
		from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wt, branch = _seed_merge_repo(base)
			store = base / 'rt-store'
			store.mkdir(parents=True)
			(store / 'fallback.log').write_text(''.join((f'2026-12-23T01:00:0{i}+00:00 PreToolUse TimeoutError\n' for i in range(6))), encoding='utf-8')
			with patch('Df.Harness.Runtime.SnapshotPromoter.dfh_validate_staged_release', return_value=(True, 'ok')), patch('Df.Harness.Runtime.SnapshotPromoter.dfh_deploy_git_hooks', return_value=store / 'hooks'), patch('Df.Harness.Runtime.SnapshotPromoter.dfh_set_local_hooks_path'):
				res = WorktreeMerger(main_repo, wt, branch, 'main', run_tests=False, push=False, remove=False, test_runs=1, test_res={'ok': True}, post_merge_fn=None, promote_snapshot=True, snapshot_store=store).merge()
			self.assertTrue(res['valid'], res)
			self.assertTrue(res['landed'], res)
			self.assertTrue((res.get('runtime_snapshot') or {}).get('fallback_audit', {}).get('spike_detected'), res)
			self.assertTrue(any(('fail_on_fallback_spike=False' in w for w in (res.get('warnings') or ()))), res)
			cid = 'eeeeeeee-5555-4555-8555-555555555555'
			HookTimingLogRepository(store).append_record({'conversation_id': cid, 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'abc', 'ts': '2026-12-23T04:00:15+00:00'})
			rows = [{'created_at': '2026-12-23T04:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT', 'content': 'Work'}]
			tctx = {'native': _write_trace(base, 'rowwin.jsonl', rows, cid), 'runtime_store_dir': store, 'turn': {'conversation_id': cid, 'start_step': 0, 'turn_id': f'ag-{cid}-0'}}
			found = CommandHygieneAuditSpecification.detect_cli_failures(tctx)
			self.assertEqual(['timeout_deny'], [f['kind'] for f in found], found)
			batch_out = json.dumps({'results': [{'error': 'canary failed', 'stage': 'snapshot_promote', 'valid': False}], 'valid': False})
			self.assertEqual('snapshot_promote_failure', (CommandIncidentClassifier.classify_command_output('python scripts/harness.py worktree-batch-land a b', batch_out, 2) or {}).get('kind'))
			self.assertIsNone(CommandIncidentClassifier.classify_command_output('python scripts/harness.py worktree-land C:/wt', batch_out, True))
	# @used-by :mod:`unittest`
	def test_05_turn_scanner_window_priority_stage_disclosure_recovery_parity_truncation_and_ps_vars(self) -> None:
		from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
		from Df.Harness.Hook.CrashAuditor import CrashAuditor
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		from Df.Harness.lib.hook_crash_ops import dfh_build_violation_recovery_receipt
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			root = base / 'proj'
			tdir = root / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			store = base / 'store'
			cid = 'ffffffff-6666-4666-8666-666666666666'
			repo = HookTimingLogRepository(store)
			repo.append_record({'conversation_id': cid, 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'a', 'ts': '2026-12-23T05:00:05+00:00'})
			repo.append_record({'conversation_id': cid, 'decision': 'timeout_deny', 'elapsed_ms': 8500.0, 'event': 'PreToolUse', 'script': 'check_rules_and_server_gate.py', 'snapshot_sha': 'a', 'ts': '2026-12-23T05:00:15+00:00'})
			turn_done = {'completed': True, 'conversation_id': cid, 'request_timestamp': '2026-12-23T05:00:00+00:00', 'response_timestamp': '2026-12-23T05:01:00+00:00', 'start_step': 0, 'turn_id': f'ag-{cid}-0'}
			state_late = {'created_at': '2026-12-23T05:02:00+00:00', 'key': 'tk-r2', 'runtime_store_dir': str(store)}
			(tdir / 'tk-r2.json').write_text(json.dumps(state_late), encoding='utf-8')
			self.assertEqual(2, len(CommandHygieneAuditSpecification.detect_cli_failures({'turn': turn_done, 'turn_state': state_late})))
			turn_codex = {'completed': False, 'conversation_id': cid, 'runtime_store_dir': str(store), 'step_timestamps': {'0': '2026-12-23T05:00:00+00:00'}}
			self.assertEqual(2, len(CommandIncidentClassifier.collect_turn_timeout_incidents({'turn': turn_codex})))
			nat_empty = _write_trace(base, 'r2_empty.jsonl', [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Go'}], cid)
			self.assertFalse(CrashAuditor(root, nat_empty, turn_done, state_late, 'Done.').run()['verified'])
			rec, _ = dfh_build_violation_recovery_receipt(root, 'tk-r2', turn_done, 'Recovered timeout_deny incidents', lambda: '2026-12-23T05:03:00+00:00', native=nat_empty)
			(tdir / 'tk-r2-violation-recovery.json').write_text(json.dumps(rec), encoding='utf-8')
			self.assertTrue(CrashAuditor(root, nat_empty, turn_done, state_late, 'Done.').run()['verified'])
			plh_json = json.dumps({'error': 'health check failed', 'landed': False, 'stage': 'post_land_health', 'valid': False})
			plh_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Land'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': "$h = 'scripts/harness.py'; python $h worktree-land C:/wt"}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': f'Command exited with code 2.\n{plh_json}'}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py worktree-land C:/wt'}}]}, {'step_index': 4, 'type': 'GENERIC', 'content': f'Command exited with code 2.\n{plh_json}'}]
			discl_plh = '# \U0001d678. Что сделано\n\nГотово.  \n\n# \U0001d678\U0001d678. Новые проблемы\n\n## 1. Сбой worktree-land\n\nПовторный сбой worktree-land на стадии post_land_health.  \n'
			self.assertTrue(CrashAuditor(root, _write_trace(base, 'plh.jsonl', plh_rows, cid), {'conversation_id': cid, 'start_step': 0}, {'key': 'tk-plh'}, discl_plh).run()['verified'])
			trunc_out = 'Command exited with code 2.\n\nCommand output:\n{\n  "valid": false,\n  "stage": "snapshot_promote",\n  "error": "Canary failed",\n  "test_result": {\n    "stdout": "' + ('x' * 4000)
			self.assertEqual('snapshot_promote_failure', (CommandIncidentClassifier.classify_command_output("$h = 'scripts/harness.py'; python $h worktree-land C:/wt", trunc_out, 2) or {}).get('kind'))
			bg_log = base / 'bg.log'
			bg_log.write_text(json.dumps({'error': 'push rejected', 'landed': False, 'stage': 'push', 'valid': False}) + '\n', encoding='utf-8')
			self.assertEqual('push', (CommandIncidentClassifier.classify_command_output('python scripts/harness.py worktree-land C:/wt', f'Command exited with code 2.\nLog: file:///{bg_log.as_posix()}\n', 2) or {}).get('stage'))
if '__main__' == __name__:
	unittest.main()