# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-12 "Align LivenessProbe tail completion with TurnScanner and transition abandoned turns": https://github.com/dmitry-ai/harness/issues/684
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for p in (SCRIPTS, TESTS):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))
# @used-by :meth:`LivenessTailAndAbandonedTurnsTests.test_01_liveness_probe_rejects_intermediate_step15_with_trailing_error_and_tool_call_tail()`
# @used-by :meth:`LivenessTailAndAbandonedTurnsTests.test_02_foreign_batch_routes_idle_pending_uncompleted_to_pruning_without_starving_later_completed()`
# @used-by :meth:`LivenessTailAndAbandonedTurnsTests.test_03_open_turn_syncer_transitions_unreserved_and_reserved_abandoned_open_files_preserving_codex_and_prepared()`
# @used-by :meth:`LivenessTailAndAbandonedTurnsTests.test_05_retires_superseded_and_unowned_committed_prepared_turns_from_pending_index()`
def _seed_ag_trace(backend: Path, proj: Path, cid: str, *, req_steps: list[int], db_steps: list[tuple[int, int, int]], tx_rows: list[dict] | None, status: str='CASCADE_RUN_STATUS_IDLE', not_fully_idle: int=0, killed: int=0) -> None:
	from test_stop_emergency_capture_and_foreign_sync import _wire
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT OR REPLACE INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([proj.resolve().as_uri()]), status, not_fully_idle, killed, req_steps[-1] if req_steps else -1, 'primary'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('DELETE FROM steps')
		for idx, stype, stat in db_steps:
			payload = _wire(19, _wire(2, f'Prompt {idx}'.encode('utf-8'))) if 14 == stype else b''
			conn.execute('INSERT INTO steps VALUES(?, ?, ?, 0, ?)', (idx, stype, stat, payload))
		conn.commit()
	if None is not tx_rows:
		logs = backend / 'brain' / cid / '.system_generated/logs'
		logs.mkdir(parents=True, exist_ok=True)
		(logs / 'transcript_full.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in tx_rows)), encoding='utf-8')
# @used-by :mod:`unittest`
class LivenessTailAndAbandonedTurnsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_liveness_probe_rejects_intermediate_step15_with_trailing_error_and_tool_call_tail(self) -> None:
		from Df.Harness.Journal.LivenessProbe import LivenessProbe
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'ag_be')
			proj.mkdir()
			c_err, c_tool, c_ok, c_eq = (f'55555555-5555-4555-8555-55555555550{i}' for i in range(1, 5))
			_seed_ag_trace(backend, proj, c_err, req_steps=[10, 50], db_steps=[(10, 14, 3), (20, 15, 3), (50, 14, 3), (60, 15, 3), (70, 17, 3)], tx_rows=[{'step_index': 10, 'type': 'USER_INPUT', 'content': 'p1'}, {'step_index': 60, 'type': 'PLANNER_RESPONSE', 'content': 'calling', 'tool_calls': [{'name': 'read'}]}])
			_seed_ag_trace(backend, proj, c_tool, req_steps=[0], db_steps=[(0, 14, 3), (12, 15, 3)], tx_rows=[{'step_index': 0, 'type': 'USER_INPUT', 'content': 'p'}, {'step_index': 12, 'type': 'PLANNER_RESPONSE', 'content': 'thinking', 'tool_calls': [{'name': 'shell'}]}])
			long_body = 'Completed detailed report.  \n' * 600
			_seed_ag_trace(backend, proj, c_ok, req_steps=[10, 50], db_steps=[(10, 14, 3), (20, 15, 3), (50, 14, 3), (90, 15, 3)], tx_rows=[{'step_index': 10, 'type': 'USER_INPUT', 'content': 'p1'}, {'step_index': 90, 'type': 'PLANNER_RESPONSE', 'content': long_body, 'tool_calls': []}])
			_seed_ag_trace(backend, proj, c_eq, req_steps=[10, 50], db_steps=[(10, 14, 3), (20, 15, 3), (50, 14, 3)], tx_rows=[{'step_index': 20, 'type': 'PLANNER_RESPONSE', 'content': 'old', 'tool_calls': []}, {'step_index': 50, 'type': 'USER_INPUT', 'content': 'p2'}])
			mk = lambda cid, starts: {'conversation_id': cid, 'native_backend': str(backend), 'native_start_step': starts[0], 'platform': 'antigravity', 'requests': [{'native_step': s} for s in starts], 'status': 'open'}
			self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.classify_antigravity_liveness(mk(c_err, [10, 50]), c_err))
			self.assertTrue(LivenessProbe.is_ag_turn_abandoned(mk(c_err, [10, 50]), c_err))
			self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.classify_antigravity_liveness(mk(c_tool, [0]), c_tool))
			self.assertEqual(LivenessProbe.STATE_IDLE_HAS_COMPLETED, LivenessProbe.classify_antigravity_liveness(mk(c_ok, [10, 50]), c_ok))
			self.assertFalse(LivenessProbe.is_ag_turn_abandoned(mk(c_ok, [10, 50]), c_ok))
			self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.classify_antigravity_liveness(mk(c_eq, [10, 50]), c_eq))
	# @used-by :mod:`unittest`
	def test_02_foreign_batch_routes_idle_pending_uncompleted_to_pruning_without_starving_later_completed(self) -> None:
		from Df.Harness.lib import journal_reservations as jres, journal_sync_ops as jso
		from test_journal_integrity import _write_step_pair
		from test_turn_telemetry_and_stale_open_pruning import _write_state_and_res
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'ag_be')
			jdir, tdir = (proj / '\ua66e', proj / '\ua616/data/turns')
			_write_step_pair(jdir, 1)
			c_ab = '66666666-6666-4666-8666-666666666601'
			c_pend = '66666666-6666-4666-8666-666666666602'
			c_done = '66666666-6666-4666-8666-666666666603'
			_seed_ag_trace(backend, proj, c_ab, req_steps=[0], db_steps=[(0, 14, 3), (5, 15, 3), (10, 17, 3)], tx_rows=[{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': 'mid', 'tool_calls': [{'name': 'grep'}]}])
			_seed_ag_trace(backend, proj, c_pend, req_steps=[0], db_steps=[(0, 14, 3), (8, 15, 3)], tx_rows=[{'step_index': 8, 'type': 'PLANNER_RESPONSE', 'content': 'Final text', 'tool_calls': []}])
			_seed_ag_trace(backend, proj, c_done, req_steps=[0], db_steps=[(0, 14, 3), (9, 15, 3)], tx_rows=[{'step_index': 9, 'type': 'PLANNER_RESPONSE', 'content': 'Ready answer.', 'tool_calls': []}])
			_write_state_and_res(tdir, jdir, 'tk_ab', c_ab, 2, backend=backend, extra={'native_turn_id': f'ag-{c_ab}-0', 'reserved_journal_steps': [2]})
			_write_state_and_res(tdir, jdir, 'tk_pend', c_pend, 3, backend=backend, extra={'native_turn_id': f'ag-{c_pend}-0', 'reserved_journal_steps': [3]})
			_write_state_and_res(tdir, jdir, 'tk_done', c_done, 4, backend=backend, extra={'native_turn_id': f'ag-{c_done}-0', 'reserved_journal_steps': [4]})
			now_ts = time.time()
			for offset, tk in ((30, 'tk_ab'), (20, 'tk_pend'), (10, 'tk_done')):
				os.utime(tdir / f'{tk}.json', (now_ts - 100 + offset, now_ts - 100 + offset))
			calls: list[str] = []
			# @used-by :meth:`LivenessTailAndAbandonedTurnsTests.test_02_foreign_batch_routes_idle_pending_uncompleted_to_pruning_without_starving_later_completed()`
			def _sync_stub(_r, cid, **_kw):
				calls.append(cid)
				if c_pend == cid:
					r = {'conversation_id': cid, 'pending_native_turn': f'ag-{c_pend}-0', 'turns': [], 'valid': True}
				else:
					jres.dfh_release_turn_steps(jdir, 'tk_done')
					r = {'conversation_id': cid, 'turns': [{'status': 'delivered', 'turn_key': 'tk_done'}], 'valid': True}
				return r
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			synced = jso.dfh_reconcile_foreign_open_reservations(proj, 'ffffffff-ffff-4fff-8fff-ffffffffffff', folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=read_fn, sync_fn=_sync_stub, max_entries=1, time_budget_s=5.0)
			self.assertNotIn(c_ab, calls)
			self.assertEqual([c_pend, c_done], calls)
			self.assertEqual(['tk_done'], [item['turn_key'] for item in synced])
			self.assertEqual({}, jres.dfh_iter_turn_reservations(jdir))
			for tk in ('tk_ab', 'tk_pend'):
				st_after = read_fn(tdir / f'{tk}.json')
				self.assertEqual('abandoned', st_after['status'], st_after)
				self.assertNotIn('reserved_journal_steps', st_after)
				self.assertTrue(bool(st_after.get('abandoned_at')), st_after)
	# @used-by :mod:`unittest`
	def test_03_open_turn_syncer_transitions_unreserved_and_reserved_abandoned_open_files_preserving_codex_and_prepared(self) -> None:
		from Df.Harness.Journal.OpenTurnSyncer import OpenTurnSyncer
		from Df.Harness.lib import journal_reservations as jres
		from test_journal_integrity import _write_step_pair, _write_turn_json
		from test_turn_telemetry_and_stale_open_pruning import _write_state_and_res
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'ag_be')
			jdir, tdir = (proj / '\ua66e', proj / '\ua616/data/turns')
			_write_step_pair(jdir, 1)
			c_res, c_unres, c_prep, c_codex, c_fail = (f'77777777-7777-4777-8777-77777777770{i}' for i in range(1, 6))
			_seed_ag_trace(backend, proj, c_res, req_steps=[0], db_steps=[(0, 14, 3), (4, 15, 3), (6, 17, 3)], tx_rows=[])
			_seed_ag_trace(backend, proj, c_unres, req_steps=[0], db_steps=[(0, 14, 3), (5, 17, 3)], tx_rows=[])
			_seed_ag_trace(backend, proj, c_prep, req_steps=[0], db_steps=[(0, 14, 3)], tx_rows=[])
			_seed_ag_trace(backend, proj, c_fail, req_steps=[0], db_steps=[(0, 14, 3), (5, 15, 3)], tx_rows=[{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': 'Done.', 'tool_calls': []}])
			_write_state_and_res(tdir, jdir, 'tk_res', c_res, 2, backend=backend, extra={'reserved_journal_steps': [2]})
			_write_turn_json(proj, 'tk_unres', {'conversation_id': c_unres, 'journal': str(jdir), 'key': 'tk_unres', 'native_backend': str(backend), 'native_start_step': 0, 'platform': 'antigravity', 'status': 'open'})
			_write_state_and_res(tdir, jdir, 'tk_prep', c_prep, 3, backend=backend, status='prepared', extra={'delivery': None, 'prepared': {'response_sha256': 'x'}})
			_write_state_and_res(tdir, jdir, 'tk_codex', c_codex, 4, platform='codex', backend=None)
			_write_state_and_res(tdir, jdir, 'tk_fail', c_fail, 5, backend=backend, extra={'readiness_check': {'detail': 'Failed gate', 'verified': False}})
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			# @used-by :meth:`LivenessTailAndAbandonedTurnsTests.test_03_open_turn_syncer_transitions_unreserved_and_reserved_abandoned_open_files_preserving_codex_and_prepared()`
			def _sync_stub(_r, cid, **_kw):
				return {'conversation_id': cid, 'pending_native_turn': f'ag-{cid}-0', 'turns': [], 'valid': True}
			res = OpenTurnSyncer(proj, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=read_fn, sync_fn=_sync_stub).run()
			self.assertEqual(['tk_res'], res['pruned_stale_open_reservations'])
			self.assertEqual('abandoned', read_fn(tdir / 'tk_res.json')['status'])
			self.assertEqual('abandoned', read_fn(tdir / 'tk_unres.json')['status'])
			self.assertEqual('prepared', read_fn(tdir / 'tk_prep.json')['status'])
			self.assertEqual('open', read_fn(tdir / 'tk_codex.json')['status'])
			self.assertEqual('open', read_fn(tdir / 'tk_fail.json')['status'])
			self.assertEqual({'tk_codex', 'tk_fail', 'tk_prep'}, set(jres.dfh_iter_turn_reservations(jdir)))
	# @used-by :mod:`unittest`
	def test_04_abandoned_turn_terminal_in_budget_and_reopenable_on_live_begin(self) -> None:
		from Df.Harness.Completion.BudgetEvaluator import BudgetEvaluator
		from Df.Harness.lib import completion_state as cs, hook_pre_invocation_ops as hpi
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'ag_be')
			tdir, jdir = (proj / '\ua616/data/turns', proj / '\ua66e')
			tdir.mkdir(parents=True)
			(jdir / '\u227b').mkdir(parents=True)
			(jdir / '\u227a').mkdir(parents=True)
			(proj / '\ua616/project.json').write_text(json.dumps({'job_id': '~123'}), encoding='utf-8')
			cid = '88888888-8888-4888-8888-888888888801'
			tk = 'abandoned0000000000000000000000000000001'
			state_doc = {'abandoned_at': '2026-12-12T09:00:00+00:00', 'abandoned_reason': 'idle_no_completed_turns', 'conversation_id': cid, 'delegation_check': {'tool_step_count': 42}, 'journal': str(jdir), 'key': tk, 'native_backend': str(backend), 'native_start_step': 0, 'native_turn_id': f'ag-{cid}-0', 'platform': 'antigravity', 'project_root': str(proj), 'requests': [{'id': f'{cid}-0', 'native_step': 0, 'project_binding': {'kind': 'antigravity-workspace-uris', 'native_step': -1, 'root': str(proj)}, 'text': 'Retry'}], 'status': 'abandoned'}
			(tdir / f'{tk}.json').write_text(json.dumps(state_doc), encoding='utf-8')
			bud = BudgetEvaluator(proj, {'delegation': {'tool_step_count': 3}, 'turn_id': f'ag-{cid}-5'}).run()
			self.assertEqual(3, bud['window_5h_tool_steps'])
			self.assertFalse(hpi.dfh_turn_step_already_covered(tdir, backend, cid, 0))
			native = {'conversation_id': cid, 'native_backend': str(backend), 'platform': 'antigravity', 'source_file': str(backend / 'tx.jsonl')}
			turn = {'completed': False, 'requests': state_doc['requests'], 'start_step': 0, 'turn_id': f'ag-{cid}-0'}
			_, loaded = cs.dfh_load_turn_state(proj, native, turn, ops={'budget_status': lambda *_a, **_kw: {'verified': True}, 'compaction_status': lambda *_a, **_kw: {'verified': True}, 'exec5_status': lambda *_a, **_kw: {'verified': True}, 'http_fetch_status': lambda *_a, **_kw: {'verified': True}, 'instruction_snapshot': lambda *_a, **_kw: {}, 'issue_first_status': lambda *_a, **_kw: {'verified': True}, 'key': lambda *_a, **_kw: tk, 'policy': lambda: {}, 'tdd_status': lambda *_a, **_kw: {'verified': True}})
			self.assertEqual('open', loaded['status'])
			self.assertNotIn('abandoned_at', loaded)
			self.assertNotIn('abandoned_reason', loaded)
	# 2026-12-12 "Retire superseded and unowned committed prepared turns from pending-sync": https://github.com/dmitry-ai/harness/issues/685
	# @used-by :mod:`unittest`
	def test_05_retires_superseded_and_unowned_committed_prepared_turns_from_pending_index(self) -> None:
		from Df.Harness.lib import journal_core as jcore, journal_sync_ops as jso
		from test_journal_integrity import _write_step_pair, _write_turn_json
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'ag_be')
			jdir, tdir = (proj / '\ua66e', proj / '\ua616/data/turns')
			_write_step_pair(jdir, 1)
			_write_step_pair(jdir, 2)
			c_sup, c_unown, c_norm = (f'99999999-9999-4999-8999-99999999990{i}' for i in range(1, 4))
			for cid in (c_sup, c_unown, c_norm):
				_seed_ag_trace(backend, proj, cid, req_steps=[0], db_steps=[(0, 14, 3), (5, 15, 3)], tx_rows=[{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': 'Done.', 'tool_calls': []}])
			ag_dir = jcore.dfh_state_dir(jdir) / 'answer-groups'
			ag_dir.mkdir(parents=True, exist_ok=True)
			(ag_dir / 'native-tk_other.json').write_text(json.dumps({'journal': str(jdir), 'request_ids': [f'{c_sup}-0', f'{c_sup}-10'], 'status': 'complete', 'steps': [1, 2], 'turn': 'native-tk_other'}), encoding='utf-8')
			(ag_dir / 'native-tk_unown.json').write_text(json.dumps({'journal': str(jdir), 'request_ids': [f'{c_unown}-0'], 'status': 'complete', 'steps': [2], 'turn': 'native-tk_unown'}), encoding='utf-8')
			_write_turn_json(proj, 'tk_sup', {'conversation_id': c_sup, 'delivery': None, 'journal': str(jdir), 'key': 'tk_sup', 'native_backend': str(backend), 'native_start_step': 10, 'platform': 'antigravity', 'prepared': {'journal_steps': [1]}, 'requests': [{'id': f'{c_sup}-10', 'native_step': 10}], 'status': 'prepared'})
			_write_turn_json(proj, 'tk_unown', {'conversation_id': c_unown, 'delivery': None, 'journal': str(jdir), 'key': 'tk_unown', 'native_backend': str(backend), 'native_start_step': 0, 'platform': 'antigravity', 'prepared': {'journal_steps': [2]}, 'requests': [{'id': f'{c_unown}-0', 'native_step': 0}], 'status': 'prepared'})
			_write_turn_json(proj, 'tk_norm', {'conversation_id': c_norm, 'delivery': None, 'journal': str(jdir), 'key': 'tk_norm', 'native_backend': str(backend), 'native_start_step': 0, 'platform': 'antigravity', 'prepared': {'journal_steps': [3]}, 'requests': [{'id': f'{c_norm}-0', 'native_step': 0}], 'status': 'prepared'})
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			jso.dfh_rebuild_pending_index(proj, folder_fn=lambda _r: tdir, read_fn=read_fn)
			# @used-by :meth:`LivenessTailAndAbandonedTurnsTests.test_05_retires_superseded_and_unowned_committed_prepared_turns_from_pending_index()`
			def _sync_stub(_r, cid, **_kw):
				if c_unown == cid:
					raise ValueError('Native conversation has no user turns owned by this project')
				return {'conversation_id': cid, 'pending_native_turn': None, 'turns': [{'status': 'delivered', 'turn_key': 'tk_other'}] if c_sup == cid else [], 'valid': True}
			jso.dfh_reconcile_foreign_open_reservations(proj, 'ffffffff-ffff-4fff-8fff-ffffffffffff', folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=read_fn, sync_fn=_sync_stub)
			self.assertEqual('abandoned', read_fn(tdir / 'tk_sup.json')['status'])
			self.assertEqual('abandoned', read_fn(tdir / 'tk_unown.json')['status'])
			self.assertEqual('prepared', read_fn(tdir / 'tk_norm.json')['status'])
			idx_entries = (jso.dfh_read_index_doc(tdir) or {}).get('entries') or {}
			self.assertEqual(['tk_norm'], sorted(idx_entries.keys()))
if '__main__' == __name__:
	unittest.main()
