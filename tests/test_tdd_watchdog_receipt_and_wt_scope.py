# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import os
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class TddWatchdogReceiptAndWtScopeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_watchdog_emits_started_ts_worktree_scope_root_and_unittest_targets(self) -> None:
		from Df.Harness.TestRunner.WatchdogRunner import WatchdogRunner
		recorded: list[tuple[str, dict, Path | None]] = []
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_r = base / 'code'
			wt_r = base / '\ua616/data/worktrees/wt-alpha'
			(main_r / '.git').mkdir(parents=True)
			(wt_r / 'tests').mkdir(parents=True)
			(wt_r / 'scripts').mkdir(parents=True)
			(wt_r / 'tests/test_sample.py').write_text('pass\n', encoding='utf-8')
			env = {**os.environ, 'PYTHONPATH': str(wt_r / 'scripts')}
			cmd = [sys.executable, '-m', 'unittest', '-f', 'tests.test_sample']
			with patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.has_run_id', return_value=False), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record', side_effect=lambda kind, data, **kw: recorded.append((kind, dict(data), kw.get('target_path')))):
				WatchdogRunner._WatchdogRunner__emit_fallback_receipt(cmd, 'rid-1', 1, False, 0.2, main_r, env, started_ts='2026-12-14T10:00:05.120000+00:00')
			self.assertEqual(1, len(recorded))
			kind, data, target_p = recorded[0]
			self.assertEqual('test_run', kind)
			self.assertEqual('2026-12-14T10:00:05.120000+00:00', data.get('started_ts'))
			self.assertEqual(wt_r.resolve(), Path(str(data['scope_root'])).resolve())
			self.assertEqual(wt_r.resolve(), Path(str(target_p)).resolve())
			self.assertTrue(any(('test_sample' in str(t) for t in (data.get('targets') or ()))), data)
	# @used-by :mod:`unittest`
	def test_02_receipt_adapter_preserves_subsecond_step_boundary_and_blocks_same_step_race(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = base / 'repo'
			(repo / '.git').mkdir(parents=True)
			wt = base / '\ua616/data/worktrees/wt-sub'
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			(wt / '.git').write_text(f'gitdir: {repo}/.git/worktrees/wt-sub\n', encoding='utf-8')
			test_f, prod_f = (wt / 'tests/test_x.py', wt / 'scripts/x.py')
			test_f.write_text('pass\n', encoding='utf-8')
			prod_f.write_text('pass\n', encoding='utf-8')
			ev_test = EventsExtractor.build_file_write_event(9, test_f, cwd=repo, sub_step=0)
			ev_cmd = EventsExtractor.build_command_event(10, 'python -m unittest -f tests.test_x', 'Command exited with code 1.\n', cwd=repo, sub_step=0)
			ev_prod = EventsExtractor.build_file_write_event(11, prod_f, cwd=repo, sub_step=0)
			step_ts = {9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z'}
			rec = {'kind': 'test_run', 'runner': 'watchdog', 'scope_root': str(repo), 'argv': ['python', '-m', 'unittest', '-f', str(test_f)], 'exit_code': 1, 'timed_out': False, 'is_full_suite': False, 'targets': [str(test_f)], 'started_ts': '2026-12-14T10:00:05.200000+00:00', 'ts': '2026-12-14T10:00:05.800000+00:00'}
			merged = ReceiptEventAdapter.merge_tdd_events([ev_test, ev_cmd, ev_prod], [rec], step_timestamps=step_ts, has_run_command=True)
			rec_evs = [e for e in merged if e.get('from_receipt')]
			self.assertEqual(1, len(rec_evs))
			self.assertEqual(10, rec_evs[0]['step'])
			self.assertIn('wt-sub', rec_evs[0]['cwd'].lower())
			res_ok = Evaluator(merged, require_final_full_green=False, project_root=base).evaluate()
			self.assertTrue(res_ok['verified'], res_ok['violations'])
			ev_race_test = EventsExtractor.build_file_write_event(5, test_f, cwd=wt, sub_step=0)
			ev_race_cmd = EventsExtractor.build_command_event(5, f'python -m unittest -f {test_f}', 'Command exited with code 1.\nFAIL\n', cwd=wt, sub_step=0)
			ev_after_prod = EventsExtractor.build_file_write_event(6, prod_f, cwd=wt, sub_step=0)
			race_rec = {'kind': 'test_run', 'runner': 'watchdog', 'scope_root': str(wt), 'exit_code': 1, 'timed_out': False, 'is_full_suite': False, 'targets': [str(test_f)], 'started_ts': '2026-12-14T10:00:05.100000+00:00', 'ts': '2026-12-14T10:00:05.500000+00:00'}
			merged_race = ReceiptEventAdapter.merge_tdd_events([ev_race_test, ev_race_cmd, ev_after_prod], [race_rec], step_timestamps={5: '2026-12-14T10:00:05Z', 6: '2026-12-14T10:00:06Z'}, has_run_command=True)
			res_race = Evaluator(merged_race, require_final_full_green=False, project_root=base).evaluate()
			self.assertFalse(res_race['verified'], 'Same-step parallel receipt must not bypass parallel Red race rejection')
	# @used-by :mod:`unittest`
	def test_03_worktree_command_matches_is_symmetric_live_vs_deleted(self) -> None:
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_r = base / 'code'
			wt_r = base / '\ua616/data/worktrees/wt-sym'
			(main_r / '.git').mkdir(parents=True)
			wt_r.mkdir(parents=True)
			ev_narrow = {'cwd': str(main_r), 'cmd': 'python -m unittest -f tests/test_a.py', 'test_info': {'target_paths': ['tests/test_a.py']}}
			ev_full = {'cwd': str(main_r), 'cmd': 'harness.py run-tests', 'test_info': {'target_paths': []}}
			live_key = str(wt_r)
			dead_key = f'{main_r}::wt:wt-sym'
			self.assertEqual(WorktreeScope.worktree_command_matches(ev_narrow, live_key, False), WorktreeScope.worktree_command_matches(ev_narrow, dead_key, False))
			self.assertFalse(WorktreeScope.worktree_command_matches(ev_narrow, live_key, False))
			self.assertIsNone(WorktreeScope.worktree_command_matches(ev_full, live_key, True))
			self.assertIsNone(WorktreeScope.worktree_command_matches(ev_full, dead_key, True))
	# @used-by :mod:`unittest`
	def test_04_same_second_non_test_command_does_not_capture_test_receipt(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-cmd')
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			test_f, prod_f = (wt / 'tests/test_y.py', wt / 'scripts/y.py')
			test_f.write_text('pass\n', encoding='utf-8')
			prod_f.write_text('pass\n', encoding='utf-8')
			ev_test = EventsExtractor.build_file_write_event(9, test_f, cwd=wt, sub_step=0)
			ev_tcmd = EventsExtractor.build_command_event(10, f'python -m unittest -f {test_f}', 'Command exited with code 1.\n', cwd=wt, sub_step=0)
			ev_prod = EventsExtractor.build_file_write_event(11, prod_f, cwd=wt, sub_step=0)
			ev_git = EventsExtractor.build_command_event(11, 'git --no-optional-locks status', 'Command exited with code 0.\n', cwd=wt, sub_step=0)
			step_ts = {9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z'}
			rec = {'kind': 'test_run', 'runner': 'watchdog', 'scope_root': str(wt), 'exit_code': 1, 'timed_out': False, 'is_full_suite': False, 'targets': [str(test_f)], 'started_ts': '2026-12-14T10:00:05.150000+00:00', 'ts': '2026-12-14T10:00:05.400000+00:00'}
			merged = ReceiptEventAdapter.merge_tdd_events([ev_test, ev_tcmd, ev_prod, ev_git], [rec], step_timestamps=step_ts, has_run_command=True)
			rec_evs = [e for e in merged if e.get('from_receipt')]
			self.assertEqual(1, len(rec_evs))
			self.assertEqual(10, rec_evs[0]['step'])
			self.assertFalse(rec_evs[0]['same_step_concurrent'])
	# @used-by :mod:`unittest`
	def test_05_f1_f5_receipt_started_ts_propagation_and_flag_relative_wt_root(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			turns = base / '\ua616/data/turns'
			wt = base / '\ua616/data/worktrees/wt-rel'
			turns.mkdir(parents=True)
			wt.mkdir(parents=True)
			rec_env = ExecutionReceiptRepository.record('test_run', {'runner': 'pytest', 'exit_code': 1}, turns_dir=turns, env={'HARNESS_RECEIPT_STARTED_TS': '2026-12-14T10:00:05.111000+00:00'}, from_runner=True)
			self.assertEqual('2026-12-14T10:00:05.111000+00:00', (rec_env or {}).get('started_ts'))
			rec_el = ExecutionReceiptRepository.record('test_run', {'runner': 'pytest', 'exit_code': 0, 'elapsed': 2.5}, turns_dir=turns, env={}, from_runner=True)
			self.assertIsNotNone((rec_el or {}).get('started_ts'))
			self.assertLess(ExecutionReceiptRepository.parse_iso_ts(rec_el['started_ts']), ExecutionReceiptRepository.parse_iso_ts(rec_el['ts']))
			self.assertEqual(wt.resolve(), WorktreeScope.extract_worktree_root(f'--rootdir={wt}/tests'))
			self.assertEqual(wt.resolve(), WorktreeScope.extract_worktree_root('\ua616/data/worktrees/wt-rel/tests/test_a.py', cwd=base))
	# @used-by :mod:`unittest`
	def test_06_f2_f3_f4_wrapper_opencode_subagent_race_and_same_second_tie_break(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-tie').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			tf, pf = (wt / 'tests/test_t.py', wt / 'scripts/t.py')
			tf.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			ev_w = EventsExtractor.build_file_write_event(9, tf, cwd=wt, sub_step=0)
			ev_r = EventsExtractor.build_command_event(10, f'python -m unittest -f {tf}', '', cwd=wt, sub_step=0)
			ev_p = EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0)
			ev_g = EventsExtractor.build_command_event(12, f'python -m unittest -f {tf}', '', cwd=wt, sub_step=0)
			ev_wrap = EventsExtractor.build_command_event(14, 'Invoke-CustomTest', '', cwd=wt, sub_step=0)
			st_ts = {9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z', 12: '2026-12-14T10:00:05Z', 14: '2026-12-14T10:00:08Z'}
			r_red = {'kind': 'test_run', 'runner': 'watchdog', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(tf)], 'started_ts': '2026-12-14T10:00:05.100000+00:00'}
			r_grn = {'kind': 'test_run', 'runner': 'watchdog', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(tf)], 'started_ts': '2026-12-14T10:00:05.600000+00:00'}
			r_wrap = {'kind': 'test_run', 'runner': 'watchdog', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(tf)], 'started_ts': '2026-12-14T10:00:08.100000+00:00'}
			m_tie = ReceiptEventAdapter.merge_tdd_events([ev_w, ev_r, ev_p, ev_g, ev_wrap], [r_red, r_grn, r_wrap], step_timestamps=st_ts, has_run_command=True)
			rec_steps = [e['step'] for e in m_tie if e.get('from_receipt')]
			self.assertEqual([10, 12, 14], rec_steps)
			self.assertTrue(Evaluator(m_tie, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			oc_evs = [EventsExtractor.build_file_write_event(1, tf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, f'python -m unittest -f {tf}', 'FAIL\n', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(2, 'harness.py run-tests', '', cwd=wt, sub_step=0)]
			oc_rec = {'kind': 'test_run', 'platform': 'opencode', 'runner': 'watchdog', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [], 'started_ts': '2026-12-14T10:00:06.100000+00:00', 'ts': '2026-12-14T10:00:08.000000+00:00'}
			m_oc = ReceiptEventAdapter.merge_tdd_events(oc_evs, [oc_rec], step_timestamps={1: '2026-12-14T10:00:05Z', 2: '2026-12-14T10:00:06Z'}, has_run_command=True)
			self.assertEqual([2], [e['step'] for e in m_oc if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_oc, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			sub_evs = [EventsExtractor.build_file_write_event(5, tf, cwd=wt, sub_step=1, subagent_id='sub-race'), EventsExtractor.build_command_event(5, f'python -m unittest -f {tf}', '', cwd=wt, sub_step=1, subagent_id='sub-race'), EventsExtractor.build_file_write_event(6, pf, cwd=wt, sub_step=0)]
			sub_rec = {'kind': 'test_run', 'conversation_id': 'prim', 'actor_conversation_id': 'sub-race', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(tf)], 'started_ts': '2026-12-14T10:00:05.200000+00:00'}
			m_sub = ReceiptEventAdapter.merge_tdd_events(sub_evs, [sub_rec], step_timestamps={5: '2026-12-14T10:00:05Z', 6: '2026-12-14T10:00:06Z'}, has_run_command=True)
			self.assertFalse(Evaluator(m_sub, require_final_full_green=False, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_07_r2_opencode_pretool_start_ts_subagent_multirow_and_dirty_tail(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r2a').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			tf, pf = (wt / 'tests/test_r2.py', wt / 'scripts/r2.py')
			tf.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			oc_pre_evs = [EventsExtractor.build_command_event(1, f'pytest {tf}', '', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(2, tf, cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(4, pf, cwd=wt, sub_step=0)]
			oc_pre_rec = {'kind': 'test_run', 'platform': 'opencode', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(tf)], 'started_ts': '2026-12-14T10:00:01.500000+00:00', 'ts': '2026-12-14T10:00:02.000000+00:00'}
			m_pre = ReceiptEventAdapter.merge_tdd_events(oc_pre_evs, [oc_pre_rec], step_timestamps={1: '2026-12-14T10:00:01Z', 2: '2026-12-14T10:00:03Z', 3: '2026-12-14T10:00:04Z', 4: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([1], [e['step'] for e in m_pre if e.get('from_receipt')])
			self.assertFalse(Evaluator(m_pre, require_final_full_green=False, project_root=wt).evaluate()['verified'])
			sub_evs = [EventsExtractor.build_file_write_event(5, tf, cwd=wt, sub_step=0, subagent_id='sub-m'), EventsExtractor.build_file_write_event(5, tf, cwd=wt, sub_step=1, subagent_id='sub-m'), EventsExtractor.build_command_event(5, f'pytest {tf}', '', cwd=wt, sub_step=1, subagent_id='sub-m'), EventsExtractor.build_file_write_event(6, pf, cwd=wt, sub_step=0)]
			sub_rec = {'kind': 'test_run', 'conversation_id': 'prim', 'actor_conversation_id': 'sub-m', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(tf)], 'started_ts': '2026-12-14T10:00:05.200000+00:00'}
			m_sub = ReceiptEventAdapter.merge_tdd_events(sub_evs, [sub_rec], step_timestamps={5: '2026-12-14T10:00:05Z', 6: '2026-12-14T10:00:06Z'}, has_run_command=True)
			self.assertFalse(Evaluator(m_sub, require_final_full_green=False, project_root=wt).evaluate()['verified'])
			tail_evs = [EventsExtractor.build_file_write_event(1, tf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, f'pytest {tf}', 'FAIL\n', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, 'pytest', '', cwd=wt, sub_step=3), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=4)]
			tail_rec = {'kind': 'test_run', 'platform': 'opencode', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [], 'started_ts': '2026-12-14T10:00:01.400000+00:00'}
			m_tail = ReceiptEventAdapter.merge_tdd_events(tail_evs, [tail_rec], step_timestamps={1: '2026-12-14T10:00:01Z'}, has_run_command=True)
			self.assertFalse(Evaluator(m_tail, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_08_r2_same_second_attribute_matching_without_blind_bijection(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r2b').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			tf, pf = (wt / 'tests/test_b.py', wt / 'scripts/b.py')
			tf.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			ts_map = {9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z', 12: '2026-12-14T10:00:05Z'}
			evs_a = [EventsExtractor.build_file_write_event(9, tf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(10, f'python -m unittest -f {tf}', 'Command exited with code 1.\nFAIL\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, 'pytest', '', cwd=wt, sub_step=0)]
			rec_a = {'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [], 'started_ts': '2026-12-14T10:00:05.700000+00:00'}
			m_a = ReceiptEventAdapter.merge_tdd_events(evs_a, [rec_a], step_timestamps=ts_map, has_run_command=True)
			self.assertEqual([12], [e['step'] for e in m_a if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_a, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			evs_b = [EventsExtractor.build_file_write_event(9, tf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(10, 'pytest', '', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, f'python -m unittest -f {tf}', 'Command exited with code 1.\nFAIL\n', cwd=wt, sub_step=0)]
			recs_b = [{'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [], 'started_ts': '2026-12-14T10:00:05.100000+00:00'}, {'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [], 'started_ts': '2026-12-14T10:00:05.200000+00:00'}]
			m_b = ReceiptEventAdapter.merge_tdd_events(evs_b, recs_b, step_timestamps=ts_map, has_run_command=True)
			self.assertEqual([10, 10], [e['step'] for e in m_b if e.get('from_receipt')])
			evs_c = [EventsExtractor.build_file_write_event(9, tf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(10, f'pytest {tf}', 'FAIL\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, 'Invoke-CustomTest', '', cwd=wt, sub_step=0)]
			rec_c = {'kind': 'test_run', 'runner': 'watchdog', 'command_text': 'Invoke-CustomTest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [], 'started_ts': '2026-12-14T10:00:05.800000+00:00'}
			m_c = ReceiptEventAdapter.merge_tdd_events(evs_c, [rec_c], step_timestamps=ts_map, has_run_command=True)
			self.assertEqual([12], [e['step'] for e in m_c if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_c, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_09_r3_opencode_creation_ts_consumed_cmds_worktree_land_anchor_and_scoring(self) -> None:
		from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as OcScanner
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt = (base / '\ua616/data/worktrees/wt-r3').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, tb, pf = (wt / 'tests/test_alpha.py', wt / 'tests/test_beta.py', wt / 'scripts/m.py')
			for fp in (ta, tb, pf):
				fp.write_text('pass\n', encoding='utf-8')
			oc_dir, sid = (base / 'oc_db', 'ses_R3Ts001')
			oc_dir.mkdir(parents=True)
			conn = sqlite3.connect(str(oc_dir / 'opencode.db'))
			try:
				conn.execute('CREATE TABLE session_v2 (id TEXT, parent_id TEXT, title TEXT, directory TEXT, time_created INTEGER, time_updated INTEGER, model TEXT)')
				conn.execute('CREATE TABLE session_message (id TEXT, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
				conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)')
				conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?)', (sid, '', 'T', str(base), 1700000000000, 1700000010000, ''))
				conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('m0', sid, 'user', 0, 1700000000000, 1700000000000, json.dumps({'text': 'Fix'})))
				conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('m1', sid, 'assistant', 1, 1700000001000, 1700000009000, json.dumps({'finish': 'stop', 'time': {'created': 1700000001000, 'completed': 1700000009000}})))
				conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('m1', sid, 0, 'text', '', 1700000001000, 1700000009000, json.dumps({'text': 'Done'})))
				conn.commit()
			finally:
				conn.close()
			scanned = OcScanner(base, sid, backend=oc_dir).scan()['turns'][0]
			self.assertEqual('2023-11-14T22:13:21.000Z', scanned['step_timestamps'][1])
			self.assertEqual('2023-11-14T22:13:29.000Z', scanned['response_timestamp'])
			same_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, f'pytest {ta}', '', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, f'pytest {ta}', '', cwd=wt, sub_step=3)]
			same_recs = [{'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:01.100000+00:00'}, {'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:01.600000+00:00'}]
			m_same = ReceiptEventAdapter.merge_tdd_events(same_evs, same_recs, step_timestamps={1: '2026-12-14T10:00:01Z'}, has_run_command=True)
			self.assertEqual([1, 3], [e['sub_step'] for e in m_same if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_same, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			land_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, f'pytest {ta}', 'FAIL\n', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, f'harness.py worktree-land {wt}', '', cwd=wt, sub_step=3), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=4)]
			land_rec = {'kind': 'worktree_land', 'main_repo': str(base), 'worktree_path': str(wt), 'ok': True, 'exit_code': 0, 'ts': '2026-12-14T10:00:01.700000+00:00'}
			m_land = ReceiptEventAdapter.merge_tdd_events(land_evs, [land_rec], step_timestamps={1: '2026-12-14T10:00:01Z'}, has_run_command=True)
			self.assertFalse(Evaluator(m_land, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_10_r3_target_stem_and_exit_code_contradiction_scoring(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r3s').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, tb, pf = (wt / 'tests/test_alpha.py', wt / 'tests/test_beta.py', wt / 'scripts/m.py')
			for fp in (ta, tb, pf):
				fp.write_text('pass\n', encoding='utf-8')
			ts_map = {10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z', 12: '2026-12-14T10:00:05Z'}
			evs_stem = [EventsExtractor.build_command_event(10, f'pytest {ta}', '', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, tb, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, f'pytest {tb}', '', cwd=wt, sub_step=0)]
			rec_b = {'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(tb)], 'started_ts': '2026-12-14T10:00:05.600000+00:00'}
			m_stem = ReceiptEventAdapter.merge_tdd_events(evs_stem, [rec_b], step_timestamps=ts_map, has_run_command=True)
			self.assertEqual([12], [e['step'] for e in m_stem if e.get('from_receipt')])
			evs_rc = [EventsExtractor.build_command_event(10, f'python -m unittest -f {tb}', 'Command exited with code 1.\nFAIL\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, f'python -m unittest -f {tb}', '', cwd=wt, sub_step=0)]
			rec_pass = {'kind': 'test_run', 'runner': 'watchdog', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': False, 'targets': [str(tb)], 'started_ts': '2026-12-14T10:00:05.800000+00:00'}
			m_rc = ReceiptEventAdapter.merge_tdd_events(evs_rc, [rec_pass], step_timestamps=ts_map, has_run_command=True)
			self.assertEqual([12], [e['step'] for e in m_rc if e.get('from_receipt')])
	# @used-by :mod:`unittest`
	def test_11_r4_generic_rows_full_suite_targets_and_multi_receipt_land_dirty_tail(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r4a').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, tb, pf = (wt / 'tests/test_alpha.py', wt / 'tests/test_beta.py', wt / 'scripts/m.py')
			for fp in (ta, tb, pf):
				fp.write_text('pass\n', encoding='utf-8')
			race_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, f'pytest {ta}', '', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(3, pf, cwd=wt, sub_step=0)]
			race_rec = {'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.250000+00:00'}
			m_race = ReceiptEventAdapter.merge_tdd_events(race_evs, [race_rec], step_timestamps={1: '2026-12-14T10:00:05.000Z', 2: '2026-12-14T10:00:05.050Z', 3: '2026-12-14T10:00:06.000Z'}, has_run_command=True)
			self.assertEqual([1], [e['step'] for e in m_race if e.get('from_receipt')])
			self.assertFalse(Evaluator(m_race, require_final_full_green=False, project_root=wt).evaluate()['verified'])
			fs_evs = [EventsExtractor.build_file_write_event(9, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(10, f'pytest {ta}', 'FAIL\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, 'pytest', '', cwd=wt, sub_step=0)]
			fs_rec = {'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta), str(tb)], 'started_ts': '2026-12-14T10:00:05.800000+00:00'}
			m_fs = ReceiptEventAdapter.merge_tdd_events(fs_evs, [fs_rec], step_timestamps={9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z', 12: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([12], [e['step'] for e in m_fs if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_fs, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			ml_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, f'pytest {ta}', 'FAIL\n', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, f'harness.py worktree-land {wt}', '', cwd=wt, sub_step=3), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=4), EventsExtractor.build_command_event(1, 'git --no-optional-locks status', 'Command exited with code 0.\n', cwd=wt, sub_step=5)]
			ml_recs = [{'kind': 'test_run', 'runner': 'unittest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(wt / 'tests')], 'started_ts': '2026-12-14T10:00:01.400000+00:00'}, {'kind': 'worktree_land', 'main_repo': str(wt.parents[3]), 'worktree_path': str(wt), 'ok': True, 'exit_code': 0, 'ts': '2026-12-14T10:00:01.700000+00:00'}]
			m_ml = ReceiptEventAdapter.merge_tdd_events(ml_evs, ml_recs, step_timestamps={1: '2026-12-14T10:00:01Z'}, has_run_command=True)
			self.assertEqual([3, 3], [e['sub_step'] for e in m_ml if e.get('from_receipt')])
			self.assertFalse(Evaluator(m_ml, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt = (base / '\ua616/data/worktrees/wt-r4b').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, pf = (wt / 'tests/test_sub.py', wt / 'scripts/s.py')
			ta.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			sub_evs = [EventsExtractor.build_file_write_event(10, ta, cwd=wt, sub_step=0, subagent_id='sub-ok'), EventsExtractor.build_command_event(10, f'pytest {ta}', '', cwd=wt, sub_step=1, subagent_id='sub-ok'), EventsExtractor.build_file_write_event(10, pf, cwd=wt, sub_step=2, subagent_id='sub-ok'), EventsExtractor.build_command_event(10, 'pytest', '', cwd=wt, sub_step=3, subagent_id='sub-ok')]
			sub_recs = [{'kind': 'test_run', 'conversation_id': 'prim', 'actor_conversation_id': 'sub-ok', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.200000+00:00'}, {'kind': 'test_run', 'conversation_id': 'prim', 'actor_conversation_id': 'sub-ok', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:12.200000+00:00'}]
			m_sub = ReceiptEventAdapter.merge_tdd_events(sub_evs, sub_recs, step_timestamps={5: '2026-12-14T10:00:05Z', 10: '2026-12-14T10:00:10Z', 11: '2026-12-14T10:00:11Z'}, has_run_command=True)
			self.assertEqual([10, 10], [e['step'] for e in m_sub if e.get('from_receipt')])
			self.assertEqual([1, 3], [e['sub_step'] for e in m_sub if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_sub, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			turns_dir = base / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			(turns_dir / 'execution-receipts.jsonl').write_text(json.dumps({'kind': 'test_run', 'conversation_id': '11111111-1111-1111-1111-111111111111', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.250000+00:00', 'ts': '2026-12-14T10:00:05.400000+00:00'}) + '\n', encoding='utf-8')
			tr = base / '11111111-1111-1111-1111-111111111111/transcript_full.jsonl'
			tr.parent.mkdir(parents=True)
			rows = [{'type': 'USER_INPUT', 'step_index': 0, 'created_at': '2026-12-14T10:00:00Z', 'content': 'Fix'}, {'type': 'PLANNER_RESPONSE', 'step_index': 1, 'created_at': '2026-12-14T10:00:05Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(ta), 'Content': 'pass\n'}}, {'name': 'run_command', 'args': {'CommandLine': f'pytest {ta}'}}]}, {'type': 'GENERIC', 'step_index': 2, 'created_at': '2026-12-14T10:00:05.050Z', 'content': 'Created file.'}, {'type': 'PLANNER_RESPONSE', 'step_index': 3, 'created_at': '2026-12-14T10:00:06Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(pf), 'Content': 'x = 1\n'}}]}]
			tr.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			ext_evs = EventsExtractor(tr, cwd=wt, turns_dir=turns_dir).extract()
			self.assertFalse(Evaluator(ext_evs, require_final_full_green=False, project_root=base).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_13_r5_pretool_subagent_spawn_run_tests_argv_and_custom_wrapper_penalty(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r5').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, pf = (wt / 'tests/test_r5.py', wt / 'scripts/r5.py')
			ta.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			pre_evs = [EventsExtractor.build_command_event(1, 'harness.py turn-begin', '', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(3, ta, cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(6, pf, cwd=wt, sub_step=0)]
			sub_red = {'kind': 'test_run', 'conversation_id': 'prim', 'actor_conversation_id': 'sub-pre', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.200000+00:00'}
			m_pre = ReceiptEventAdapter.merge_tdd_events(pre_evs, [sub_red], step_timestamps={1: '2026-12-14T10:00:01Z', 3: '2026-12-14T10:00:03Z', 5: '2026-12-14T10:00:05Z', 6: '2026-12-14T10:00:06Z'}, has_run_command=True)
			self.assertEqual([5], [e['step'] for e in m_pre if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_pre, require_final_full_green=False, project_root=wt).evaluate()['verified'])
			rt_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, 'pytest', 'FAIL\n', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, 'python harness.py run-tests', '', cwd=wt, sub_step=3)]
			rt_recs = [{'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:01.100000+00:00'}, {'kind': 'test_run', 'runner': 'pytest', 'argv': ['harness.py', 'run-tests'], 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:01.700000+00:00'}]
			m_rt = ReceiptEventAdapter.merge_tdd_events(rt_evs, rt_recs, step_timestamps={1: '2026-12-14T10:00:01Z'}, has_run_command=True)
			self.assertEqual([1, 3], [e['sub_step'] for e in m_rt if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_rt, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			cw_evs = [EventsExtractor.build_file_write_event(9, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(10, f'pytest {ta}', 'Command exited with code 0.\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, 'Invoke-CustomTest', '', cwd=wt, sub_step=0)]
			cw_rec = {'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.700000+00:00'}
			m_cw = ReceiptEventAdapter.merge_tdd_events(cw_evs, [cw_rec], step_timestamps={9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z', 12: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([12], [e['step'] for e in m_cw if e.get('from_receipt')])
	# @used-by :mod:`unittest`
	def test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt = (base / '\ua616/data/worktrees/wt-r6').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, pf = (wt / 'tests/test_only.py', wt / 'scripts/only.py')
			ta.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			sub_cid = '22222222-2222-2222-2222-222222222222'
			turns_dir = base / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			(turns_dir / 'execution-receipts.jsonl').write_text(json.dumps({'kind': 'test_run', 'conversation_id': '11111111-1111-1111-1111-111111111111', 'actor_conversation_id': sub_cid, 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.200000+00:00', 'ts': '2026-12-14T10:00:05.400000+00:00'}) + '\n', encoding='utf-8')
			tr = base / sub_cid / 'transcript_full.jsonl'
			tr.parent.mkdir(parents=True)
			rows = [{'type': 'USER_INPUT', 'step_index': 0, 'created_at': '2026-12-14T10:00:00Z', 'content': 'Fix'}, {'type': 'PLANNER_RESPONSE', 'step_index': 1, 'created_at': '2026-12-14T10:00:05Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(ta), 'Content': 'pass\n'}}, {'name': 'run_command', 'args': {'CommandLine': f'pytest {ta}'}}]}, {'type': 'PLANNER_RESPONSE', 'step_index': 2, 'created_at': '2026-12-14T10:00:06Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(pf), 'Content': 'x = 1\n'}}]}]
			tr.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			self.assertFalse(Evaluator(EventsExtractor(tr, cwd=wt, turns_dir=turns_dir).extract(), require_final_full_green=False, project_root=base).evaluate()['verified'])
			oc_child = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, f'pytest {ta}', 'FAIL\n', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, 'pytest', '', cwd=wt, sub_step=3), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=4)]
			oc_recs = [{'kind': 'test_run', 'platform': 'opencode', 'conversation_id': 'prim', 'actor_conversation_id': 'oc-child', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.300000+00:00'}]
			m_oc = ReceiptEventAdapter.merge_tdd_events(oc_child, oc_recs, step_timestamps={1: '2026-12-14T10:00:05Z'}, has_run_command=True, self_actor_id='oc-child')
			self.assertFalse(Evaluator(m_oc, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			nt_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, 'python harness.py git-read status', '', cwd=wt, sub_step=1), EventsExtractor.build_command_event(1, f'git diff {ta}', '', cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, f'python harness.py test-watchdog -- python -m unittest {ta}', '', cwd=wt, sub_step=3), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=4)]
			wd_rec = {'kind': 'test_run', 'runner': 'watchdog', 'argv': ['python', '-m', 'unittest', str(ta)], 'command_text': f'python -m unittest {ta}', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.500000+00:00'}
			m_wd = ReceiptEventAdapter.merge_tdd_events(nt_evs, [wd_rec], step_timestamps={1: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([3], [e['sub_step'] for e in m_wd if e.get('from_receipt')])
			self.assertFalse(Evaluator(m_wd, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_15_r7_dir_argv_opencode_primary_subagent_and_custom_wrapper_compat(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r7').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, pf = (wt / 'tests/test_alpha.py', wt / 'scripts/alpha.py')
			ta.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			dir_evs = [EventsExtractor.build_file_write_event(9, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(10, f'pytest {ta}', '', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, f'pytest {ta.parent}', '', cwd=wt, sub_step=0)]
			dir_recs = [{'kind': 'test_run', 'runner': 'pytest', 'argv': ['pytest', str(ta)], 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.100000+00:00'}, {'kind': 'test_run', 'runner': 'pytest', 'argv': ['pytest', str(wt / 'tests')], 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.800000+00:00'}]
			m_dir = ReceiptEventAdapter.merge_tdd_events(dir_evs, dir_recs, step_timestamps={9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z', 12: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([10, 12], [e['step'] for e in m_dir if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_dir, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			prim_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0)]
			prim_rec = {'kind': 'test_run', 'platform': 'opencode', 'conversation_id': 'prim', 'actor_conversation_id': 'sub-1', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.200000+00:00'}
			m_prim = ReceiptEventAdapter.merge_tdd_events(prim_evs, [prim_rec], step_timestamps={1: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual(['RED_VERIFIED'], [st['state'] for st in Evaluator(m_prim, require_final_full_green=False, project_root=wt).evaluate()['scopes'].values()])
			cw_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(1, 'pytest', '', cwd=wt, sub_step=1), EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=2), EventsExtractor.build_command_event(1, 'Invoke-CustomTest', '', cwd=wt, sub_step=3)]
			cw_recs = [{'kind': 'test_run', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.100000+00:00'}, {'kind': 'test_run', 'runner': 'watchdog', 'command_text': 'Invoke-CustomTest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:05.700000+00:00'}]
			m_cw = ReceiptEventAdapter.merge_tdd_events(cw_evs, cw_recs, step_timestamps={1: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([1, 3], [e['sub_step'] for e in m_cw if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_cw, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_16_r8_command_parser_wrappers_and_receipt_enrichment(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.TestRunner.WatchdogRunner import WatchdogRunner
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt = (base / '\ua616/data/worktrees/wt-r8').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, pf = (wt / 'tests/test_r8.py', wt / 'scripts/r8.py')
			ta.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			turns_dir = base / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'prim-r8', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir), 'HARNESS_RECEIPT_COMMAND_TEXT': "python 'C:/my proj/custom_runner.py'", 'HARNESS_RECEIPT_STARTED_TS': '2026-12-14T10:00:05.000000+00:00'}
			rec_w = ExecutionReceiptRepository.record('test_run', {'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'argv': ['pytest', str(ta)]}, target_path=wt, env=env, from_runner=True)
			self.assertEqual("python 'C:/my proj/custom_runner.py'", (rec_w or {}).get('command_text'))
			rec_l = ExecutionReceiptRepository.record('worktree_land', {'main_repo': str(base), 'worktree_path': str(wt), 'ok': True, 'exit_code': 0}, target_path=wt, env=env, from_runner=True)
			self.assertEqual('2026-12-14T10:00:05.000000+00:00', (rec_l or {}).get('started_ts'))
			wrap_evs = [EventsExtractor.build_file_write_event(9, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(10, 'pytest', 'FAIL\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(11, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(12, 'python harness.py test-watchdog --timeout 60 python "C:/my proj/custom_runner.py"', '', cwd=wt, sub_step=0), EventsExtractor.build_command_event(13, 'git log --grep="test-watchdog -- Invoke-CustomTest"', '', cwd=wt, sub_step=0)]
			m_wrap = ReceiptEventAdapter.merge_tdd_events(wrap_evs, [rec_w], step_timestamps={9: '2026-12-14T10:00:04Z', 10: '2026-12-14T10:00:05Z', 11: '2026-12-14T10:00:05Z', 12: '2026-12-14T10:00:05Z', 13: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([12], [e['step'] for e in m_wrap if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_wrap, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			sp_dir = wt / 'my dir'
			sp_dir.mkdir()
			sp_script = sp_dir / 'ok_runner.py'
			sp_script.write_text('import sys; sys.exit(0)\n', encoding='utf-8')
			res_wd = WatchdogRunner([sys.executable, str(sp_script)], cwd=wt, env={'ANTIGRAVITY_CONVERSATION_ID': 'prim-wd', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}).run()
			self.assertTrue(res_wd['ok'])
			wd_recs = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='test_run', conversation_id='prim-wd')
			self.assertTrue(wd_recs and "'" in str(wd_recs[-1].get('command_text') or ''), wd_recs)
	# @used-by :mod:`unittest`
	def test_17_r8_subagent_steps_opencode_isolation_and_child_trace_generic_skip(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib import completion_child_trace, hook_opencode_pretool_ops
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r8b').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta = wt / 'tests/test_r8b.py'
			ta.write_text('pass\n', encoding='utf-8')
			sub_evs = [EventsExtractor.build_command_event(1, 'git status', '', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(2, ta, cwd=wt, sub_step=0)]
			sub_red = {'kind': 'test_run', 'platform': 'opencode', 'conversation_id': 'prim-r8', 'actor_conversation_id': 'sub-r8', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:02.500000+00:00'}
			m_sub = ReceiptEventAdapter.merge_tdd_events(sub_evs, [sub_red], step_timestamps={1: '2026-12-14T10:00:01Z', 2: '2026-12-14T10:00:02Z'}, has_run_command=True, self_actor_id='prim-r8', subagent_steps={2})
			self.assertEqual([2], [e['step'] for e in m_sub if e.get('from_receipt')])
			self.assertEqual(['RED_VERIFIED'], [st['state'] for st in Evaluator(m_sub, require_final_full_green=False, project_root=wt).evaluate()['scopes'].values()])
			par_rec = {'kind': 'test_run', 'platform': 'opencode', 'conversation_id': 'prim-r8', 'actor_conversation_id': 'prim-r8', 'runner': 'pytest', 'scope_root': str(wt), 'exit_code': 1, 'is_full_suite': False, 'targets': [str(ta)], 'started_ts': '2026-12-14T10:00:02.500000+00:00'}
			m_iso = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0)], [par_rec], step_timestamps={1: '2026-12-14T10:00:02Z'}, has_run_command=True, self_actor_id='child-r8')
			self.assertEqual('prim-r8', [e.get('subagent_id') for e in m_iso if e.get('from_receipt')][0])
			seg = {'step_timestamps': {}}
			completion_child_trace._record_child_step_ts({'type': 'GENERIC', 'created_at': '2026-12-14T10:00:09Z'}, 9, seg)
			self.assertEqual({}, seg['step_timestamps'])
			ev_cw = hook_opencode_pretool_ops._build_oc_tdd_cmd_event(1, 1, 'python harness.py test-watchdog -- Invoke-CustomTest', ['out'], wt)
			self.assertIsNotNone(ev_cw)
			self.assertEqual(1, (ev_cw or {}).get('sub_step'))
			self.assertIsNone(hook_opencode_pretool_ops._build_oc_tdd_cmd_event(1, 0, 'git status --short', ['out'], wt))
	# @used-by :mod:`unittest`
	def test_18_r9_standard_runners_compound_wrapper_and_classify_invocation(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib import hook_opencode_pretool_ops
		with tempfile.TemporaryDirectory() as td:
			wt = (Path(td).resolve() / '\ua616/data/worktrees/wt-r9').resolve()
			(wt / 'tests').mkdir(parents=True)
			(wt / 'scripts').mkdir(parents=True)
			ta, pf = (wt / 'tests/test_r9.py', wt / 'scripts/r9.py')
			ta.write_text('pass\n', encoding='utf-8')
			pf.write_text('pass\n', encoding='utf-8')
			cases = [('cargo clippy', 'cargo test', 'cargo test', True), ('go vet ./...', 'go test ./...', 'go test ./...', True), ('npm install', 'npm test', 'npm test', True), ('dotnet build', 'dotnet test', 'dotnet test', True), ('python3.12 -m pip list', 'python3.12 -m pytest', 'python3.12 -m pytest', True), ('pwsh -File build.ps1 -SkipTests', 'pwsh -File build.ps1', 'pwsh -File build.ps1', True), (f'venv/Scripts/pytest.exe {ta}', 'venv/Scripts/pytest.exe', 'venv/Scripts/pytest.exe', True)]
			for bad_cmd, good_cmd, rec_cmd, is_full in cases:
				evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(2, 'pytest', 'FAIL\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(3, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(4, bad_cmd, 'exit 0\n', cwd=wt, sub_step=0), EventsExtractor.build_command_event(5, good_cmd, 'exit 0\n', cwd=wt, sub_step=0)]
				rec = {'kind': 'test_run', 'runner': 'watchdog', 'command_text': rec_cmd, 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': is_full, 'targets': [], 'started_ts': '2026-12-14T10:00:05.000000+00:00'}
				merged = ReceiptEventAdapter.merge_tdd_events(evs, [rec], step_timestamps={1: '2026-12-14T10:00:01Z', 2: '2026-12-14T10:00:02Z', 3: '2026-12-14T10:00:03Z', 4: '2026-12-14T10:00:05Z', 5: '2026-12-14T10:00:05Z'}, has_run_command=True)
				self.assertEqual([5], [e['step'] for e in merged if e.get('from_receipt')], bad_cmd)
			comp_evs = [EventsExtractor.build_file_write_event(1, ta, cwd=wt, sub_step=0), EventsExtractor.build_command_event(2, 'pytest', 'FAIL\n', cwd=wt, sub_step=0), EventsExtractor.build_file_write_event(3, pf, cwd=wt, sub_step=0), EventsExtractor.build_command_event(4, 'git --no-optional-locks status; python harness.py test-watchdog -- python ./custom_runner.py', '', cwd=wt, sub_step=0)]
			comp_rec = {'kind': 'test_run', 'runner': 'pytest', 'command_text': 'python ./custom_runner.py', 'scope_root': str(wt), 'exit_code': 0, 'is_full_suite': True, 'targets': [str(ta)], 'argv': ['pytest', str(ta)], 'started_ts': '2026-12-14T10:00:05.000000+00:00'}
			m_comp = ReceiptEventAdapter.merge_tdd_events(comp_evs, [comp_rec], step_timestamps={1: '2026-12-14T10:00:01Z', 2: '2026-12-14T10:00:05Z', 3: '2026-12-14T10:00:05Z', 4: '2026-12-14T10:00:05Z'}, has_run_command=True)
			self.assertEqual([4], [e['step'] for e in m_comp if e.get('from_receipt')])
			self.assertTrue(Evaluator(m_comp, require_final_full_green=True, project_root=wt).evaluate()['verified'])
			self.assertIsNone(hook_opencode_pretool_ops._build_oc_tdd_cmd_event(1, 0, '$h="scripts/harness.py"; python $h git-read status', ['out'], wt))
if '__main__' == __name__:
	unittest.main()