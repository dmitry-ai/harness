# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Retain terminal conflict step reservations as released_conflict for journal-sync adoption":
# https://github.com/dmitry-ai/harness/issues/501
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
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
from agent_tools import completion, journal, journal_integrity, metadata
from test_journal_integrity import _write_step_pair, _write_turn_json
from test_stop_emergency_capture_and_foreign_sync import _reserve_foreign, _seed_ag_conversation, _wire
_CID_A = 'aaaa1111-2222-3333-4444-555555555501'
_CID_B = 'bbbb1111-2222-3333-4444-555555555502'
_CID_C = 'cccc1111-2222-3333-4444-555555555503'
# @used-by :meth:`ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
# @used-by :meth:`ConflictReservationAdoptTests.test_stale_released_conflict_pruning_and_acknowledged_gap_rejection()`
def _patch_reservation_steps(jdir: Path, turn_key: str, steps: list[int]) -> None:
	res_f = journal.state_dir(jdir) / journal.TURN_RESERVATIONS_FILE
	raw = json.loads(res_f.read_text(encoding='utf-8'))
	raw['reservations'][turn_key]['steps'] = list(steps)
	res_f.write_text(json.dumps(raw, indent=2), encoding='utf-8')
# @used-by :meth:`ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
def _patch_turn_failed_readiness(proj: Path, turn_key: str, steps: list[int]) -> None:
	st_path = proj / '\ua616/data/turns' / f'{turn_key}.json'
	st = json.loads(st_path.read_text(encoding='utf-8'))
	st['reserved_journal_steps'] = list(steps)
	st['readiness_check'] = {'verified': False, 'checked_at': '2026-12-01T10:00:30+00:00', 'detail': 'Gate failed'}
	st_path.write_text(json.dumps(st), encoding='utf-8')
# @used-by :meth:`ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
# @used-by :meth:`ConflictReservationAdoptTests.test_steered_unprepared_turn_still_preserves_active_prefix_step()`
def _seed_multi_req_conversation(backend: Path, proj: Path, cid: str, req_specs: list[tuple[int, str]], reply_text: str | None, *, status: str='CASCADE_RUN_STATUS_IDLE', not_fully_idle: int=0) -> None:
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	logs = backend / 'brain' / cid / '.system_generated/logs'
	logs.mkdir(parents=True, exist_ok=True)
	rows = [{'step_index': idx, 'type': 'USER_INPUT', 'content': text, 'created_at': '2026-12-01T10:00:00Z'} for idx, text in req_specs]
	last_idx = req_specs[-1][0]
	if None is not reply_text:
		rows.append({'step_index': last_idx + 2, 'type': 'PLANNER_RESPONSE', 'content': reply_text, 'tool_calls': [], 'created_at': '2026-12-01T10:01:00Z'})
	(logs / 'transcript_full.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT OR REPLACE INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([proj.resolve().as_uri()]), status, not_fully_idle, 0, last_idx, 'primary'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
		conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('DELETE FROM steps')
		for idx, text in req_specs:
			conn.execute('INSERT INTO steps VALUES(?, 14, 3, 0, ?)', (idx, _wire(19, _wire(2, text.encode('utf-8')))))
		if None is not reply_text:
			conn.execute('INSERT INTO steps VALUES(?, 15, 3, 0, ?)', (last_idx + 2, b''))
		conn.commit()
# @used-by :meth:`ConflictReservationAdoptTests.test_all_open_prune_then_all_open_adopt_conflict_reuses_reserved_steps()`
# @used-by :meth:`ConflictReservationAdoptTests.test_cli_journal_sync_conflict_then_adopt_restores_reserved_steps()`
# @used-by :meth:`ConflictReservationAdoptTests.test_concurrent_mutators_preserve_unrelated_released_conflict_and_drop_overlapping_wholesale()`
# @used-by :meth:`ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
# @used-by :meth:`ConflictReservationAdoptTests.test_publisher_and_record_answer_reuse_released_conflict_only_when_free_and_adopting()`
# @used-by :meth:`ConflictReservationAdoptTests.test_stale_released_conflict_pruning_and_acknowledged_gap_rejection()`
# @used-by :meth:`ConflictReservationAdoptTests.test_steered_unprepared_turn_still_preserves_active_prefix_step()`
def _setup_project(base: Path) -> tuple[Path, Path, Path]:
	proj, backend = (base / 'proj', base / 'ag_backend')
	jdir = proj / '\ua66e'
	(jdir / '\u227b').mkdir(parents=True)
	(jdir / '\u227a').mkdir(parents=True)
	(proj / '\ua616/data/turns').mkdir(parents=True)
	return (proj, backend, jdir)
# @used-by :mod:`unittest`
class ConflictReservationAdoptTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_all_open_prune_then_all_open_adopt_conflict_reuses_reserved_steps(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, backend, jdir = _setup_project(Path(td).resolve())
			beg_a = _reserve_foreign(backend, proj, _CID_A, 'Conflict request A', None)
			beg_b = _reserve_foreign(backend, proj, _CID_B, 'Running request B', None)
			st_a_p = proj / '\ua616/data/turns' / f"{beg_a['turn_key']}.json"
			st_a = json.loads(st_a_p.read_text(encoding='utf-8'))
			st_a.update({'status': 'conflict', 'delivery': {'verified': False, 'retryable': False, 'conflict_evidence': '\ua616/data/turns/conflicts/a.txt'}})
			st_a_p.write_text(json.dumps(st_a), encoding='utf-8')
			_seed_ag_conversation(backend, proj, _CID_A, 'Conflict request A', 'Direct reply A.')
			res1 = completion.sync(proj, None, all_open=True)
			self.assertEqual([beg_a['turn_key']], res1['pruned_conflict_reservations'])
			self.assertNotIn(beg_a['turn_key'], journal.iter_turn_reservations(jdir))
			self.assertEqual('released_conflict', journal.iter_turn_reservations(jdir, include_released=True)[beg_a['turn_key']]['status'])
			self.assertIn(beg_b['turn_key'], journal.iter_turn_reservations(jdir))
			res2 = completion.sync(proj, None, adopt_conflict=True, all_open=True)
			self.assertTrue(res2['valid'], res2)
			self.assertEqual(1, res2['synced_count'])
			self.assertEqual([1], res2['synced'][0]['result']['turns'][0]['journal_steps'])
			self.assertNotIn(beg_a['turn_key'], journal.iter_turn_reservations(jdir, include_released=True))
			self.assertIn(beg_b['turn_key'], journal.iter_turn_reservations(jdir))
	# @used-by :mod:`unittest`
	def test_cli_journal_sync_conflict_then_adopt_restores_reserved_steps(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, _, jdir = _setup_project(base)
			home = base / 'home'
			backend = home / '.gemini/antigravity'
			env = {**os.environ, 'USERPROFILE': str(home), 'HOME': str(home), 'APPDATA': str(home / 'AppData/Roaming'), 'HARNESS_TEST_NO_FSYNC': '1', 'GIT_OPTIONAL_LOCKS': '0', 'PYTHONIOENCODING': 'utf-8'}
			_write_step_pair(jdir, 1)
			beg_a = _reserve_foreign(backend, proj, _CID_A, 'CLI conflict prompt', 'CLI direct bypass reply.  \n', patch_state={'readiness_check': {'verified': False, 'detail': 'CLI gate fail'}})
			beg_b = _reserve_foreign(backend, proj, _CID_B, 'CLI active prompt', None)
			self.assertEqual(([2], [3]), (beg_a['reserved_journal_steps'], beg_b['reserved_journal_steps']))
			cmd = [sys.executable, str(SCRIPTS / 'harness.py'), 'journal-sync', str(proj), '--conversation', _CID_A, '--platform', 'antigravity']
			r1 = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=False)
			self.assertEqual(2, r1.returncode, r1.stdout + r1.stderr)
			self.assertEqual('conflict', json.loads(r1.stdout)['turns'][0]['status'])
			r2 = subprocess.run([*cmd, '--adopt-conflict'], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=False)
			self.assertEqual(0, r2.returncode, r2.stdout + r2.stderr)
			data2 = json.loads(r2.stdout)
			self.assertEqual('delivered', data2['turns'][0]['status'])
			self.assertEqual([2], data2['turns'][0]['journal_steps'])
			self.assertNotIn(beg_a['turn_key'], journal.iter_turn_reservations(jdir, include_released=True))
			self.assertIn(beg_b['turn_key'], journal.iter_turn_reservations(jdir))
	# @used-by :mod:`unittest`
	def test_concurrent_mutators_preserve_unrelated_released_conflict_and_drop_overlapping_wholesale(self) -> None:
		from Df.Harness.Completion.NarrowReconciler import NarrowReconciler
		with tempfile.TemporaryDirectory() as td:
			proj, _, jdir = _setup_project(Path(td).resolve())
			_write_step_pair(jdir, 1)
			journal.reserve_turn_steps(jdir, 'k-keep', _CID_A, [f'{_CID_A}-0', f'{_CID_A}-2'])
			journal.reserve_turn_steps(jdir, 'k-ovl', _CID_B, [f'{_CID_B}-0', f'{_CID_B}-2'])
			self.assertTrue(journal.mark_conflict_reservation_released(jdir, 'k-keep'))
			self.assertTrue(journal.mark_conflict_reservation_released(jdir, 'k-ovl'))
			new_steps = journal.reserve_turn_steps(jdir, 'k-open', _CID_C, [f'{_CID_C}-0', f'{_CID_C}-2'])
			self.assertEqual([2, 3], new_steps)
			all_after_res = journal.iter_turn_reservations(jdir, include_released=True)
			self.assertEqual(('released_conflict', [2, 3]), (all_after_res['k-keep']['status'], all_after_res['k-keep']['steps']))
			self.assertEqual([4, 5], all_after_res['k-ovl']['steps'])
			val_keep = {'key': 'k-keep', 'status': 'open', 'journal': str(jdir), 'requests': [{'id': f'{_CID_A}-0', 'text': 'a0'}, {'id': f'{_CID_A}-2', 'text': 'a2'}]}
			nat_keep = {'turns': [{'turn_id': 't1', 'requests': [{'id': f'{_CID_A}-0', 'text': 'a0'}]}, {'turn_id': 't2', 'requests': [{'id': f'{_CID_A}-2', 'text': 'a2'}]}]}
			NarrowReconciler(proj, nat_keep, nat_keep['turns'][0], val_keep, recovered=True, same_req_fn=lambda a, b, _r: a == b, journal_dir_fn=lambda _r, j: Path(j)).run()
			keep_after_trim = journal.iter_turn_reservations(jdir, include_released=True)['k-keep']
			self.assertEqual(('released_conflict', [2, 3]), (keep_after_trim['status'], keep_after_trim['steps']))
			journal.record_answer(jdir, ['Commit step 5'], 'Reply step 5.  \n', 'native-commit5', ['other-5'], adopt_steps=[5])
			all_after_pub = journal.iter_turn_reservations(jdir, include_released=True)
			self.assertNotIn('k-ovl', all_after_pub)
			self.assertIn('k-keep', all_after_pub)
			journal.release_turn_steps(jdir, 'k-open')
			self.assertIn('k-keep', journal.iter_turn_reservations(jdir, include_released=True))
			self.assertTrue(journal.release_turn_steps(jdir, 'k-keep'))
			self.assertEqual({}, journal.iter_turn_reservations(jdir, include_released=True))
	# @used-by :mod:`unittest`
	def test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, backend, jdir = _setup_project(Path(td).resolve())
			for st in (1, 2, 3, 5, 6):
				_write_step_pair(jdir, st)
			reqs_a = [(0, 'Initial task'), (2, 'Retry one'), (4, 'Retry two')]
			_seed_multi_req_conversation(backend, proj, _CID_A, reqs_a, None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			tk_a = completion.begin(proj, _CID_A, platform='antigravity', backend=backend)['turn_key']
			_patch_reservation_steps(jdir, tk_a, [4, 7, 8])
			_patch_turn_failed_readiness(proj, tk_a, [4, 7, 8])
			_seed_multi_req_conversation(backend, proj, _CID_A, reqs_a, 'Direct bypass answer.  \n', status='CASCADE_RUN_STATUS_IDLE', not_fully_idle=0)
			beg_b = _reserve_foreign(backend, proj, _CID_B, 'Sync the bypass turn', None)
			self.assertEqual([9], beg_b['reserved_journal_steps'])
			sync_conf = completion.sync(proj, _CID_A, platform='antigravity', backend=backend)
			self.assertFalse(sync_conf['valid'])
			self.assertEqual('conflict', sync_conf['turns'][0]['status'])
			self.assertNotIn(tk_a, journal.iter_turn_reservations(jdir))
			self.assertEqual([], journal_integrity.orphaned_reservation_issues(jdir, project_root=proj))
			rel_map = journal.iter_turn_reservations(jdir, include_released=True)
			self.assertEqual(('released_conflict', [4, 7, 8]), (rel_map[tk_a]['status'], rel_map[tk_a]['steps']))
			pruned = journal_integrity.prune_terminal_conflict_reservations(proj, jdir, folder_fn=lambda r: r / '\ua616/data/turns', read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')))
			self.assertEqual([], pruned)
			beg_c = _reserve_foreign(backend, proj, _CID_C, 'Another active turn', None)
			self.assertEqual([10], beg_c['reserved_journal_steps'])
			adopted = completion.sync(proj, _CID_A, platform='antigravity', backend=backend, adopt_conflict=True)
			self.assertTrue(adopted['valid'], adopted)
			self.assertEqual([4, 7, 8], adopted['turns'][0]['journal_steps'])
			hdr, _ = metadata.extract_leading_metadata_header((jdir / '\u227a/1\u201320/4.md').read_text(encoding='utf-8'))
			self.assertEqual([4, 7, 8], hdr['Journal']['Step'])
			self.assertNotIn(tk_a, journal.iter_turn_reservations(jdir, include_released=True))
			self.assertIn(beg_b['turn_key'], journal.iter_turn_reservations(jdir))
			self.assertIn(beg_c['turn_key'], journal.iter_turn_reservations(jdir))
	# @used-by :mod:`unittest`
	def test_publisher_and_record_answer_reuse_released_conflict_only_when_free_and_adopting(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, _, j1 = _setup_project(base / 'p1')
			_write_step_pair(j1, 1)
			journal.reserve_turn_steps(j1, 'k-a', _CID_A, [f'{_CID_A}-0'])
			journal.reserve_turn_steps(j1, 'k-b', _CID_B, [f'{_CID_B}-0'])
			journal.mark_conflict_reservation_released(j1, 'k-a')
			non_adopt = journal.record_answer(j1, ['Req A'], 'Resp A.  \n', 'native-k-a', [f'{_CID_A}-0'], reserved_turn_key='k-a', adopt_conflict=False)
			self.assertEqual([4], non_adopt)
			_, _, j2 = _setup_project(base / 'p2')
			_write_step_pair(j2, 1)
			journal.reserve_turn_steps(j2, 'k-a', _CID_A, [f'{_CID_A}-0'])
			journal.reserve_turn_steps(j2, 'k-b', _CID_B, [f'{_CID_B}-0'])
			journal.mark_conflict_reservation_released(j2, 'k-a')
			by_rids = journal.record_answer(j2, ['Req A'], 'Resp A.  \n', 'native-k-other', [f'{_CID_A}-0'], reserved_turn_key='k-other', adopt_conflict=True)
			self.assertEqual([2], by_rids)
			self.assertNotIn('k-a', journal.iter_turn_reservations(j2, include_released=True))
			_, _, j3 = _setup_project(base / 'p3')
			_write_step_pair(j3, 1)
			journal.reserve_turn_steps(j3, 'k-a', _CID_A, [f'{_CID_A}-0'])
			journal.mark_conflict_reservation_released(j3, 'k-a')
			self.assertEqual([2], journal.reserve_turn_steps(j3, 'k-live', _CID_B, [f'{_CID_B}-0']))
			collided = journal.record_answer(j3, ['Req A'], 'Resp A.  \n', 'native-k-a', [f'{_CID_A}-0'], reserved_turn_key='k-a', adopt_conflict=True)
			self.assertEqual([3], collided)
			self.assertEqual([2], journal.iter_turn_reservations(j3)['k-live']['steps'])
	# @used-by :mod:`unittest`
	def test_stale_released_conflict_pruning_and_acknowledged_gap_rejection(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, backend, jdir = _setup_project(Path(td).resolve())
			_write_step_pair(jdir, 1)
			beg_a = _reserve_foreign(backend, proj, _CID_A, 'Abandoned conflict req', 'Reply A.', patch_state={'readiness_check': {'verified': False, 'detail': 'Failed'}})
			beg_b = _reserve_foreign(backend, proj, _CID_B, 'Active B', None)
			self.assertEqual(([2], [3]), (beg_a['reserved_journal_steps'], beg_b['reserved_journal_steps']))
			self.assertFalse(completion.sync(proj, _CID_A, platform='antigravity', backend=backend)['valid'])
			(journal.state_dir(jdir) / journal_integrity.SEQUENCE_RECOVERY_FILE).write_text(json.dumps({'acknowledged_gaps': [2], 'reason': 'Explicitly abandoned step 2'}), encoding='utf-8')
			direct_adopt = completion.sync(proj, _CID_A, platform='antigravity', backend=backend, adopt_conflict=True)
			self.assertTrue(direct_adopt['valid'], direct_adopt)
			self.assertEqual([4], direct_adopt['turns'][0]['journal_steps'])
			for tk, idx in (('k-miss', 0), ('k-deliv', 2), ('k-rec', 4), ('k-gap', 6), ('k-occ', 8)):
				journal.reserve_turn_steps(jdir, tk, _CID_C, [f'{_CID_C}-{idx}'])
				journal.mark_conflict_reservation_released(jdir, tk)
			_write_turn_json(proj, 'k-deliv', {'key': 'k-deliv', 'status': 'delivered'})
			_write_turn_json(proj, 'k-rec', {'key': 'k-rec', 'status': 'conflict', 'journal_record': {'journal_steps': [1]}})
			_write_turn_json(proj, 'k-gap', {'key': 'k-gap', 'status': 'conflict'})
			_write_turn_json(proj, 'k-occ', {'key': 'k-occ', 'status': 'conflict'})
			_patch_reservation_steps(jdir, 'k-gap', [2])
			_patch_reservation_steps(jdir, 'k-occ', [1])
			pruned = journal_integrity.prune_terminal_conflict_reservations(proj, jdir, folder_fn=lambda r: r / '\ua616/data/turns', read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')))
			self.assertEqual(['k-deliv', 'k-gap', 'k-miss', 'k-occ', 'k-rec'], sorted(pruned))
			self.assertEqual({beg_b['turn_key']}, set(journal.iter_turn_reservations(jdir, include_released=True)))
	# @used-by :mod:`unittest`
	def test_steered_unprepared_turn_still_preserves_active_prefix_step(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, backend, jdir = _setup_project(Path(td).resolve())
			_seed_multi_req_conversation(backend, proj, _CID_A, [(0, 'First prompt')], None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			beg_a = completion.begin(proj, _CID_A, platform='antigravity', backend=backend)
			self.assertEqual([1], beg_a['reserved_journal_steps'])
			_seed_ag_conversation(backend, proj, _CID_B, 'Other chat', 'Other reply.  \n', status='CASCADE_RUN_STATUS_IDLE', not_fully_idle=0)
			self.assertEqual([2], completion.sync(proj, _CID_B, platform='antigravity', backend=backend)['turns'][0]['journal_steps'])
			_seed_multi_req_conversation(backend, proj, _CID_A, [(0, 'First prompt'), (2, 'Steered follow-up')], 'Combined answer.  \n', status='CASCADE_RUN_STATUS_IDLE', not_fully_idle=0)
			synced = completion.sync(proj, _CID_A, platform='antigravity', backend=backend)
			self.assertTrue(synced['valid'], synced)
			self.assertEqual([1, 3], synced['turns'][0]['journal_steps'])
if '__main__' == __name__:
	unittest.main()
