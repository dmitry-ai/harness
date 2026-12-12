# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
from __future__ import annotations
from contextlib import closing, contextmanager
from pathlib import Path
from unittest import mock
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
# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_01_telemetry_repo_consolidates_launcher_and_fallback_budgets_idempotently_and_syncs_pointers()`
# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_02_handoff_launcher_turn_and_begin_live_wire_telemetry_consolidation_and_pointers()`
def _write_budget_sidecar(tdir: Path, turn_key: str, cid: str, *, steps: int, prod_writes: int=0, touched: list[str]=(), tracked_writes: int=0) -> Path:
	tdir.mkdir(parents=True, exist_ok=True)
	p = tdir / f'{turn_key}-budget.json'
	p.write_text(json.dumps({'conversation_id': cid, 'production_touched_files': list(touched), 'production_write_count': prod_writes, 'tool_step_count': steps, 'tracked_code_write_count': tracked_writes, 'turn_key': turn_key}), encoding='utf-8')
	return p
# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_04_prune_stale_open_reservations_handles_gt_max_existing_custom_folder_fn_and_codex_protection()`
# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_05_foreign_sync_batch_skip_exclusions_and_open_turn_syncer_post_sync_pruning()`
def _seed_summary_and_steps(backend: Path, proj: Path, cid: str, *, insert_summary: bool=True, status: str='CASCADE_RUN_STATUS_IDLE', not_fully_idle: int=0, killed: int=0, completed_reply: bool=False, create_steps_db: bool=True) -> None:
	backend.mkdir(parents=True, exist_ok=True)
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('DELETE FROM conversation_summaries WHERE conversation_id=?', (cid,))
		if insert_summary:
			conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([proj.resolve().as_uri()]), status, not_fully_idle, killed, 0, 'primary'))
		conn.commit()
	if create_steps_db:
		(backend / 'conversations').mkdir(parents=True, exist_ok=True)
		with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
			conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
			conn.execute('DELETE FROM steps')
			conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (b'',))
			if completed_reply:
				conn.execute('INSERT INTO steps VALUES(5, 15, 3, 0, ?)', (b'',))
			conn.commit()
# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_04_prune_stale_open_reservations_handles_gt_max_existing_custom_folder_fn_and_codex_protection()`
# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_05_foreign_sync_batch_skip_exclusions_and_open_turn_syncer_post_sync_pruning()`
# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_02_foreign_batch_routes_idle_pending_uncompleted_to_pruning_without_starving_later_completed()`
# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_03_open_turn_syncer_transitions_unreserved_and_reserved_abandoned_open_files_preserving_codex_and_prepared()`
def _write_state_and_res(tdir: Path, jdir: Path, tk: str, cid: str, step: int, *, platform: str='antigravity', backend: Path | None=None, status: str='open', extra: dict | None=None) -> None:
	from Df.Harness.lib.journal_reservations import dfh_read_turn_reservations, dfh_write_turn_reservations
	tdir.mkdir(parents=True, exist_ok=True)
	doc = {'conversation_id': cid, 'journal': str(jdir), 'key': tk, 'native_backend': str(backend) if None is not backend else '', 'native_start_step': 0, 'platform': platform, 'status': status, **(extra or {})}
	(tdir / f'{tk}.json').write_text(json.dumps(doc), encoding='utf-8')
	res = dfh_read_turn_reservations(jdir, include_released=True)
	res[tk] = {'conversation_id': cid, 'request_ids': [f'{cid}-0'], 'steps': [step]}
	dfh_write_turn_reservations(jdir, res)
# @used-by :mod:`unittest`
class TurnTelemetryAndStaleOpenPruningTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_telemetry_repo_consolidates_launcher_and_fallback_budgets_idempotently_and_syncs_pointers(self) -> None:
		from Df.Harness.Completion.TurnTelemetryRepository import TurnTelemetryRepository
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		cid = '11111111-1111-4111-8111-111111111101'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher, target, backend = (base / 'init', base / 'daily/proj', base / 'ag_be')
			l_turns, t_turns = (launcher / '\ua616/data/turns', target / '\ua616/data/turns')
			l_turns.mkdir(parents=True)
			t_turns.mkdir(parents=True)
			(t_turns / 'tgtkey01.json').write_text(json.dumps({'key': 'tgtkey01', 'conversation_id': cid, 'status': 'open'}), encoding='utf-8')
			TurnTelemetryRepository.consolidate_handoff_telemetry(target, t_turns, 'tgtkey01', cid, native_start_step=0, backend=backend)
			self.assertIsNone(ActiveTurnPointer.read(t_turns, cid))
			empty_res = TurnTelemetryRepository.consolidate_handoff_telemetry(target, t_turns, 'tgtkey01', cid, source_turns_dirs=(l_turns,), source_turn_keys=('lkey01',), native_start_step=0, backend=backend, launcher_turns_dir=l_turns)
			self.assertFalse((t_turns / 'tgtkey01-budget.json').exists(), empty_res)
			_write_budget_sidecar(l_turns, 'lkey01', cid, steps=5, prod_writes=2, touched=['a.py'], tracked_writes=2)
			_write_budget_sidecar(t_turns, f'{cid}-0', cid, steps=3, prod_writes=1, touched=['a.py', 'b.py'], tracked_writes=1)
			r1 = TurnTelemetryRepository.consolidate_handoff_telemetry(target, t_turns, 'tgtkey01', cid, source_turns_dirs=(l_turns,), source_turn_keys=('lkey01',), native_start_step=0, backend=backend, launcher_turns_dir=l_turns)
			self.assertEqual((8, 3, ['a.py', 'b.py'], 3), (r1['tool_step_count'], r1['production_write_count'], r1['production_touched_files'], r1['tracked_code_write_count']))
			r2 = TurnTelemetryRepository.consolidate_handoff_telemetry(target, t_turns, 'tgtkey01', cid, source_turns_dirs=(l_turns,), source_turn_keys=('lkey01',), native_start_step=0, backend=backend, launcher_turns_dir=l_turns)
			self.assertEqual(8, r2['tool_step_count'])
			_write_budget_sidecar(l_turns, 'lkey01', cid, steps=7, prod_writes=2, touched=['a.py'], tracked_writes=2)
			r3 = TurnTelemetryRepository.consolidate_handoff_telemetry(target, t_turns, 'tgtkey01', cid, source_turns_dirs=(l_turns,), source_turn_keys=('lkey01',), native_start_step=0, backend=backend, launcher_turns_dir=l_turns)
			self.assertEqual(10, r3['tool_step_count'])
			t_ptr = ActiveTurnPointer.read(t_turns, cid)
			l_ptr = ActiveTurnPointer.read(l_turns, cid)
			self.assertIsNotNone(t_ptr)
			self.assertIsNotNone(l_ptr)
			self.assertEqual(('tgtkey01', 0, str(target.resolve()), str(l_turns.resolve())), (t_ptr['turn_key'], t_ptr['native_start_step'], t_ptr['handoff_target_root'], t_ptr['launcher_turns_dir']))
			self.assertEqual(('tgtkey01', str(target.resolve())), (l_ptr['turn_key'], l_ptr['handoff_target_root']))
	# @used-by :mod:`unittest`
	def test_02_handoff_launcher_turn_and_begin_live_wire_telemetry_consolidation_and_pointers(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from agent_tools import completion
		from test_stop_emergency_capture_and_foreign_sync import _seed_ag_conversation
		cid, job_id = ('11111111-1111-4111-8111-111111111102', '~022129973205170743564')
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher, target, backend = (base / 'proposals/init', base / 'proposals/daily/2026/12/09/1 - demo', base / 'ag_be')
			for root in (launcher, target):
				(root / '\ua66e/\u227b').mkdir(parents=True)
				(root / '\ua66e/\u227a').mkdir(parents=True)
				(root / '\ua616/data/turns').mkdir(parents=True)
			(target / '\ua616/project.json').write_text(json.dumps({'job_id': job_id}), encoding='utf-8')
			req = f'/upwork-init https://upwork.com/jobs/{job_id}'
			_seed_ag_conversation(backend, launcher, cid, req, None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			beg_l = completion.begin(launcher, cid, platform='antigravity', backend=backend)
			_write_budget_sidecar(launcher / '\ua616/data/turns', beg_l['turn_key'], cid, steps=6, prod_writes=1, touched=['x.py'], tracked_writes=1)
			handed = completion.handoff_launcher_turn(launcher, target, job_id, conversation_id=cid)
			self.assertEqual(1, len(handed))
			l_ptr_mid = ActiveTurnPointer.read(launcher / '\ua616/data/turns', cid)
			self.assertIsNotNone(l_ptr_mid)
			self.assertEqual(str(target.resolve()), l_ptr_mid['handoff_target_root'])
			beg_t = completion.begin(target, cid, platform='antigravity', backend=backend)
			tgt_budget = json.loads((target / '\ua616/data/turns' / f"{beg_t['turn_key']}-budget.json").read_text(encoding='utf-8'))
			self.assertEqual((6, 1, ['x.py']), (tgt_budget['tool_step_count'], tgt_budget['production_write_count'], tgt_budget['production_touched_files']))
			t_ptr = ActiveTurnPointer.read(target / '\ua616/data/turns', cid)
			self.assertIsNotNone(t_ptr)
			self.assertEqual((beg_t['turn_key'], str(target.resolve())), (t_ptr['turn_key'], t_ptr['handoff_target_root']))
	# @used-by :mod:`unittest`
	def test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe(self) -> None:
		from Df.Harness.Journal.LivenessProbe import LivenessProbe
		from Df.Harness.lib import journal_integrity_ops as jio, journal_sync_ops as jso
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend, missing_be = (base / 'proj', base / 'ag_be', base / 'no_be')
			proj.mkdir()
			c_run, c_miss, c_kill, c_empty, c_done, c_nodb = (f'22222222-2222-4222-8222-22222222220{i}' for i in range(1, 7))
			_seed_summary_and_steps(backend, proj, c_run, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			_seed_summary_and_steps(backend, proj, c_miss, insert_summary=False, create_steps_db=False)
			_seed_summary_and_steps(backend, proj, c_kill, status='CASCADE_RUN_STATUS_IDLE', killed=1)
			_seed_summary_and_steps(backend, proj, c_empty, status='CASCADE_RUN_STATUS_IDLE', completed_reply=False)
			_seed_summary_and_steps(backend, proj, c_done, status='CASCADE_RUN_STATUS_IDLE', completed_reply=True)
			mk = lambda cid, be=backend: {'conversation_id': cid, 'native_backend': str(be), 'native_start_step': 0, 'platform': 'antigravity', 'status': 'open'}
			self.assertEqual((backend / 'conversation_summaries.db', True, False), (jio.dfh_resolve_ag_summary_db(mk(c_run), c_run), jso._antigravity_summary_is_idle(mk(c_done), c_done), jso._antigravity_summary_is_idle(mk(c_run), c_run)))
			self.assertTrue(jso._is_native_idle_for_sync(mk(c_done), c_done))
			self.assertEqual('running_live', jio.dfh_classify_ag_liveness(mk(c_run), c_run))
			self.assertEqual('summary_db_unavailable', jio.dfh_classify_ag_liveness(mk(c_nodb, missing_be), c_nodb))
			self.assertEqual('conversation_missing_or_killed', jio.dfh_classify_ag_liveness(mk(c_miss), c_miss))
			self.assertEqual('conversation_missing_or_killed', jio.dfh_classify_ag_liveness(mk(c_kill), c_kill))
			self.assertEqual('idle_no_completed_turns', jio.dfh_classify_ag_liveness(mk(c_empty), c_empty))
			self.assertEqual('idle_has_completed_turns', jio.dfh_classify_ag_liveness(mk(c_done), c_done))
			self.assertEqual((False, False, True, True, True, False), tuple((jio.dfh_is_ag_turn_abandoned(mk(c, b), c) for c, b in ((c_run, backend), (c_nodb, missing_be), (c_miss, backend), (c_kill, backend), (c_empty, backend), (c_done, backend)))))
			self.assertTrue(jio.dfh_is_conversation_running_live('krun', {'conversation_id': c_run}, {'krun': mk(c_run)}))
			self.assertFalse(jio.dfh_is_conversation_running_live('knodb', {'conversation_id': c_nodb}, {'knodb': mk(c_nodb, missing_be)}))
			err_unavail, live_unavail = LivenessProbe('knodb', {'conversation_id': c_nodb, 'steps': [1]}, 2, set(), {'knodb': mk(c_nodb, missing_be)}, {}, require_empty=False, turn_reason_fn=jio.dfh_turn_state_orphan_reason).run()
			self.assertIsNone(err_unavail)
			self.assertEqual('summary_db_unavailable', live_unavail['classification'])
			err_kill, live_kill = LivenessProbe('kkill', {'conversation_id': c_kill, 'steps': [1]}, 2, set(), {'kkill': mk(c_kill)}, {}, require_empty=False, turn_reason_fn=jio.dfh_turn_state_orphan_reason).run()
			self.assertIsNotNone(err_kill)
			self.assertIsNone(live_kill)
	# @used-by :mod:`unittest`
	def test_04_prune_stale_open_reservations_handles_gt_max_existing_custom_folder_fn_and_codex_protection(self) -> None:
		from Df.Harness.lib import journal_integrity_ops as jio, journal_reservations as jres
		from test_journal_integrity import _write_step_pair
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend, missing_be = (base / 'proj', base / 'ag_be', base / 'no_be')
			jdir, custom_tdir = (proj / '\ua66e', base / 'custom_turns_dir')
			_write_step_pair(jdir, 1)
			cids = [f'33333333-3333-4333-8333-33333333330{i}' for i in range(1, 8)]
			_seed_summary_and_steps(backend, proj, cids[0], status='CASCADE_RUN_STATUS_IDLE', killed=1)
			_seed_summary_and_steps(backend, proj, cids[1], insert_summary=False, create_steps_db=False)
			_seed_summary_and_steps(backend, proj, cids[2], status='CASCADE_RUN_STATUS_IDLE', completed_reply=False)
			_seed_summary_and_steps(backend, proj, cids[3], status='CASCADE_RUN_STATUS_IDLE', completed_reply=True)
			_seed_summary_and_steps(backend, proj, cids[4], status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			rows = [('ag_killed', cids[0], 2, 'antigravity', backend), ('ag_missing', cids[1], 3, 'antigravity', backend), ('ag_empty', cids[2], 4, 'antigravity', backend), ('ag_done', cids[3], 5, 'antigravity', backend), ('ag_live', cids[4], 6, 'antigravity', backend), ('ag_nodb', cids[5], 7, 'antigravity', missing_be), ('codex_le', cids[6], 1, 'codex', None)]
			for tk, cid, st, plat, be in rows:
				_write_state_and_res(custom_tdir, jdir, tk, cid, st, platform=plat, backend=be)
			lock_events = {'count': 0, 'depth': 0, 'max_depth': 0}
			orig_locked = jres.dfh_locked
			# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_04_prune_stale_open_reservations_handles_gt_max_existing_custom_folder_fn_and_codex_protection()`
			@contextmanager
			def _spy_locked(lp, *a, **kw):
				lock_events['count'] += 1
				lock_events['depth'] += 1
				lock_events['max_depth'] = max(lock_events['max_depth'], lock_events['depth'])
				try:
					with orig_locked(lp, *a, **kw):
						yield
				finally:
					lock_events['depth'] -= 1
			with mock.patch.object(jres, 'dfh_locked', side_effect=_spy_locked):
				pruned = jio.dfh_prune_stale_open_reservations(proj, jdir, folder_fn=lambda _r: custom_tdir, read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')))
			self.assertEqual(['ag_empty', 'ag_killed', 'ag_missing'], pruned)
			self.assertEqual((1, 1), (lock_events['count'], lock_events['max_depth']))
			rem = set(jres.dfh_iter_turn_reservations(jdir))
			self.assertEqual({'ag_done', 'ag_live', 'ag_nodb', 'codex_le'}, rem)
	# @used-by :mod:`unittest`
	def test_05_foreign_sync_batch_skip_exclusions_and_open_turn_syncer_post_sync_pruning(self) -> None:
		from Df.Harness.Journal.OpenTurnSyncer import OpenTurnSyncer
		from Df.Harness.lib import journal_reservations as jres, journal_sync_ops as jso
		from test_journal_integrity import _write_step_pair
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'ag_be')
			jdir, tdir = (proj / '\ua66e', proj / '\ua616/data/turns')
			_write_step_pair(jdir, 1)
			c_cur, c_kill, c_err, c_live, c_ok, c_cap = (f'44444444-4444-4444-8444-44444444440{i}' for i in range(1, 7))
			_seed_summary_and_steps(backend, proj, c_cur, status='CASCADE_RUN_STATUS_IDLE', killed=1)
			_seed_summary_and_steps(backend, proj, c_kill, status='CASCADE_RUN_STATUS_IDLE', killed=1)
			_seed_summary_and_steps(backend, proj, c_err, status='CASCADE_RUN_STATUS_IDLE', completed_reply=True)
			_seed_summary_and_steps(backend, proj, c_live, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			_seed_summary_and_steps(backend, proj, c_ok, status='CASCADE_RUN_STATUS_IDLE', completed_reply=True)
			_seed_summary_and_steps(backend, proj, c_cap, status='CASCADE_RUN_STATUS_IDLE', completed_reply=False)
			base_ts = time.time() - 600
			for idx, (tk, cid, step) in enumerate((('k_cur', c_cur, 2), ('k_kill', c_kill, 3), ('k_err', c_err, 4), ('k_live', c_live, 5), ('k_ok', c_ok, 6), ('k_cap', c_cap, 7))):
				_write_state_and_res(tdir, jdir, tk, cid, step, backend=backend)
				ts = base_ts + (6 - idx) * 10
				os.utime(tdir / f'{tk}.json', (ts, ts))
			# @used-by :meth:`TurnTelemetryAndStaleOpenPruningTests.test_05_foreign_sync_batch_skip_exclusions_and_open_turn_syncer_post_sync_pruning()`
			def _sync_stub(_r, cid, **_kw):
				if c_err == cid:
					raise ValueError('transient native read error')
				if c_ok == cid:
					jres.dfh_release_turn_steps(jdir, 'k_ok')
				return {'turns': [{'turn_key': 'k_ok', 'status': 'delivered'}] if c_ok == cid else [], 'valid': True}
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			jso.dfh_reconcile_foreign_open_reservations(proj, c_cur, folder_fn=lambda r: r / '\ua616/data/turns', dir_fn=lambda r, _j: r / '\ua66e', read_fn=read_fn, sync_fn=_sync_stub, max_entries=1, time_budget_s=5.0)
			mid = set(jres.dfh_iter_turn_reservations(jdir))
			self.assertNotIn('k_kill', mid)
			self.assertNotIn('k_ok', mid)
			self.assertEqual({'k_cap', 'k_cur', 'k_err', 'k_live'}, mid)
			full = OpenTurnSyncer(proj, folder_fn=lambda r: r / '\ua616/data/turns', dir_fn=lambda r, _j: r / '\ua66e', read_fn=read_fn, sync_fn=_sync_stub).run()
			self.assertEqual(['k_cap', 'k_cur'], full.get('pruned_stale_open_reservations'))
			self.assertEqual({'k_err', 'k_live'}, set(jres.dfh_iter_turn_reservations(jdir)))
if '__main__' == __name__:
	unittest.main()