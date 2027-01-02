# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Journal.TurnSanitizer import TurnSanitizer
from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_state_dir
from Df.Harness.lib.journal_reservations import dfh_prune_stale_reservations_batch
import atexit
import importlib
import json
import os
# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
import sqlite3
import tempfile
import unittest
# 2026-12-26 "Batch reservation pruning in TurnSanitizer and warm up T10.t2 imports": https://github.com/dmitry-ai/harness/issues/959
for _mod in ('Df.Harness.Gate.ActiveTurnPointer', 'Df.Harness.Gate.LiteOverrideStore'):
	importlib.import_module(_mod)
importlib.import_module('Df.Harness.lib.path_resolve').dfh_load_registry()
# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
class T10(unittest.TestCase):
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t1')
		tdir, _ = T10._seed_project(root)
		old_iso, fresh_iso = ('2026-12-20T00:00:00+00:00', '2026-12-25T23:00:00+00:00')
		f_conf = T10._write_turn(tdir, 'k-conf', '11111111-1111-1111-1111-111111111111', 'conflict', old_iso)
		f_old = T10._write_turn(tdir, 'k-old', '22222222-2222-2222-2222-222222222222', 'open', old_iso)
		T10._write_turn(tdir, 'k-live', '33333333-3333-3333-3333-333333333333', 'open', old_iso)
		T10._write_turn(tdir, 'k-fresh', '44444444-4444-4444-4444-444444444444', 'open', fresh_iso)
		T10._write_turn(tdir, 'k-excl', '55555555-5555-5555-5555-555555555555', 'open', old_iso)
		T10._write_turn(tdir, 'k-db', '66666666-6666-6666-6666-666666666666', 'open', old_iso)
		T10._write_turn(tdir, 'k-done', '77777777-7777-7777-7777-777777777777', 'open', old_iso)
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		T10._write_turn(tdir, 'k-idle', '88888888-8888-8888-8888-888888888888', 'open', old_iso)
		lv_map = {'22222222-2222-2222-2222-222222222222': LivenessProbe.STATE_MISSING_OR_KILLED, '33333333-3333-3333-3333-333333333333': LivenessProbe.STATE_RUNNING_LIVE, '66666666-6666-6666-6666-666666666666': LivenessProbe.STATE_SUMMARY_DB_UNAVAILABLE, '77777777-7777-7777-7777-777777777777': LivenessProbe.STATE_IDLE_HAS_COMPLETED}
		with patch.object(LivenessProbe, 'classify_platform_liveness', side_effect=lambda _s, c: lv_map.get(c, LivenessProbe.STATE_IDLE_NO_COMPLETED)):
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=False, exclude_cids=('55555555-5555-5555-5555-555555555555',), now_ts=1798243200.0).run()
		self.assertEqual(['k-conf', 'k-old'], sorted(rep['abandoned_turns']))
		self.assertEqual('conflict', json.loads(f_conf.read_text(encoding='utf-8'))['status'])
		self.assertEqual('open', json.loads(f_old.read_text(encoding='utf-8'))['status'])
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t2')
		tdir, jdir = T10._seed_project(root)
		now_ts, old_iso, fresh_iso = (1798243200.0, '2026-12-20T00:00:00+00:00', '2026-12-25T23:00:00+00:00')
		f_conf = T10._write_turn(tdir, 'k-conf', '11111111-1111-1111-1111-111111111111', 'conflict', old_iso, steps=[299])
		T10._write_turn(tdir, 'k-fresh', '44444444-4444-4444-4444-444444444444', 'open', fresh_iso, steps=[553])
		res_p = T10._write_res(jdir, {'k-conf': {'conversation_id': '11111111-1111-1111-1111-111111111111', 'status': 'released_conflict', 'steps': [299]}, 'k-fresh': {'conversation_id': '44444444-4444-4444-4444-444444444444', 'status': 'open', 'steps': [553]}, 'k-orphan': {'conversation_id': '99999999-9999-9999-9999-999999999999', 'status': 'open', 'steps': [424]}})
		sc = T10._seed_quota(tdir, now_ts - 600.0, with_inst=True)
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_NO_COMPLETED):
			dry = TurnSanitizer(root, min_age_hours=24.0, apply=False, journal_directory=jdir, now_ts=now_ts).run()
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=now_ts).run()
		self.assertTrue(rep['valid'] and rep['applied'])
		self.assertEqual(dry['pruned_reservations'], rep['pruned_reservations'])
		self.assertEqual('abandoned', json.loads(f_conf.read_text(encoding='utf-8'))['status'])
		self.assertEqual(['k-fresh'], list(json.loads(res_p.read_text(encoding='utf-8'))['reservations']))
		self.assertFalse((sc / 'quota-cache.json').exists())
		self.assertTrue((sc / 'quota-cache-A7.json').is_file())
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t3')
		tdir, _ = T10._seed_project(root)
		now_ts = 1798243200.0
		T10._write_turn(tdir, 'k-open', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'open', '2026-12-25T23:30:00+00:00')
		p_keep = T10._write_ctx(tdir, 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', {'role': 'primary', 'turn_key': 'k-open'})
		p_dead = T10._write_ctx(tdir, 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', {'role': 'primary', 'turn_key': 'k-gone'})
		p_child_old = T10._write_ctx(tdir, 'cccccccc-cccc-cccc-cccc-cccccccccccc', {'role': 'child'}, now_ts - 7200.0)
		p_child_new = T10._write_ctx(tdir, 'dddddddd-dddd-dddd-dddd-dddddddddddd', {'role': 'child'}, now_ts - 60.0)
		# 2027-01-02
		# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1684
		lv_fn = lambda _s, c: LivenessProbe.STATE_RUNNING_LIVE if 'dddddddd-dddd-dddd-dddd-dddddddddddd' == c else LivenessProbe.STATE_IDLE_NO_COMPLETED
		with patch.object(LivenessProbe, 'classify_platform_liveness', side_effect=lv_fn):
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, now_ts=now_ts).run()
		self.assertTrue(p_keep.is_file() and p_child_new.is_file())
		self.assertFalse(p_dead.exists() or p_child_old.exists())
		self.assertEqual(2, len(rep['removed_active_contexts']))
		dfh_ensure_builtin_plugins(target_cmd='turn-sanitize')
		self.assertIn('turn-sanitize', REGISTRY)
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		base = self._tmp_root('t4')
		root, target = (base / 'launcher', base / 'target')
		tdir, _ = T10._seed_project(root)
		t_tdir, _ = T10._seed_project(target)
		now_ts = 1798243200.0
		T10._write_turn(tdir, 'k-prep', '11111111-1111-1111-1111-111111111111', 'prepared', '2026-12-20T00:00:00+00:00')
		T10._write_turn(t_tdir, 'k-h', '22222222-2222-2222-2222-222222222222', 'open', '2026-12-25T23:30:00+00:00')
		p_prep = T10._write_ctx(tdir, '11111111-1111-1111-1111-111111111111', {'role': 'primary', 'turn_key': 'k-prep'})
		p_hand = T10._write_ctx(tdir, '22222222-2222-2222-2222-222222222222', {'handoff_target_root': str(target), 'role': 'primary', 'turn_key': 'k-h'})
		p_child_live = T10._write_ctx(tdir, '33333333-3333-3333-3333-333333333333', {'role': 'child'}, now_ts - 7200.0)
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_RUNNING_LIVE):
			rep = TurnSanitizer(root, min_age_hours=0.0, apply=True, now_ts=now_ts).run()
		self.assertEqual([], rep['removed_active_contexts'])
		self.assertTrue(p_prep.is_file() and p_hand.is_file() and p_child_live.is_file())
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t5')
		tdir, jdir = T10._seed_project(root)
		now_ts = 1798243200.0
		T10._write_turn(tdir, 'k-fresh-conf', '11111111-1111-1111-1111-111111111111', 'conflict', '2026-12-25T23:30:00+00:00')
		res_p = T10._write_res(jdir, {'k-fresh-conf': {'conversation_id': '11111111-1111-1111-1111-111111111111', 'status': 'released_conflict', 'steps': [555]}})
		sc = T10._seed_quota(tdir, now_ts - 7200.0, with_inst=False)
		fresh_tmp, old_chk = (tdir / '.inflight.tmp', tdir / 'k-dead-checkpoint-recovery.json')
		fresh_tmp.write_text('x', encoding='utf-8')
		old_chk.write_text('{}', encoding='utf-8')
		os.utime(fresh_tmp, (now_ts - 10.0, now_ts - 10.0))
		os.utime(old_chk, (now_ts - 90000.0, now_ts - 90000.0))
		# 2027-01-02
		# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1684
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_RUNNING_LIVE):
			dry = TurnSanitizer(root, min_age_hours=24.0, apply=False, now_ts=now_ts).run()
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, now_ts=now_ts).run()
		self.assertEqual(['k-dead-checkpoint-recovery.json'], dry['expired_sidecars'])
		self.assertEqual(dry['expired_sidecars'], rep['expired_sidecars'])
		self.assertTrue(fresh_tmp.is_file() and (sc / 'quota-cache.json').is_file() and (not old_chk.exists()))
		self.assertIn('k-fresh-conf', json.loads(res_p.read_text(encoding='utf-8'))['reservations'])
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		dfh_ensure_builtin_plugins(target_cmd='turn-sanitize')
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t6')
		T10._seed_project(root)
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		rep = REGISTRY['turn-sanitize']['handler'](SimpleNamespace(apply=False, exclude_conversation=[], journal=None, min_age_hours=24.0, project=str(root), prune_idle=False))
		self.assertTrue(rep['valid'])
		self.assertFalse(rep['applied'])
		self.assertIn('--prune-idle', {a[0] for a in REGISTRY['turn-sanitize']['specs']})
	# 2026-12-26 "Batch reservation pruning in TurnSanitizer and warm up T10.t2 imports": https://github.com/dmitry-ai/harness/issues/959
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t7')
		tdir, jdir = T10._seed_project(root)
		T10._write_turn(tdir, 'k-done', '11111111-1111-1111-1111-111111111111', 'abandoned', '2026-12-20T00:00:00+00:00')
		res_p = T10._write_res(jdir, {'k-done': {'conversation_id': '11111111-1111-1111-1111-111111111111', 'status': 'released_conflict', 'steps': [11]}, 'k-miss': {'conversation_id': '22222222-2222-2222-2222-222222222222', 'status': 'open', 'steps': [12]}})
		with patch('Df.Harness.Journal.TurnSanitizer.dfh_prune_stale_reservations_batch', wraps=dfh_prune_stale_reservations_batch) as m_batch, patch('Df.Harness.Journal.TurnSanitizer.dfh_get_existing_step_ids', side_effect=AssertionError('unexpected scan')):
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run()
		self.assertEqual(['k-done', 'k-miss'], rep['pruned_reservations'])
		self.assertFalse(res_p.exists())
		self.assertEqual(1, m_batch.call_count)
		T10._write_res(jdir, {'k-race': {'conversation_id': '33333333-3333-3333-3333-333333333333', 'status': 'open', 'steps': [13]}})
		with patch('Df.Harness.Journal.TurnSanitizer.dfh_prune_stale_reservations_batch', side_effect=lambda d, c, **kw: dfh_prune_stale_reservations_batch(d, {'k-race': {'conversation_id': '33333333-3333-3333-3333-333333333333', 'steps': [99]}}, **kw)):
			rep_race = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run()
		self.assertEqual([], rep_race['pruned_reservations'])
		self.assertIn('k-race', json.loads(res_p.read_text(encoding='utf-8'))['reservations'])
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t8')
		tdir, jdir = T10._seed_project(root)
		old_iso, now_ts = ('2026-11-26T00:00:00+00:00', 1798243200.0)
		f_comm = T10._write_turn(tdir, 'k-comm', '11111111-1111-1111-1111-111111111111', 'open', old_iso, requests=[{'id': 'c1-0'}, {'id': 'c1-1'}])
		f_part = T10._write_turn(tdir, 'k-part', '22222222-2222-2222-2222-222222222222', 'open', old_iso, requests=[{'id': 'c2-0'}, {'id': 'c2-1'}])
		f_live = T10._write_turn(tdir, 'k-live', '33333333-3333-3333-3333-333333333333', 'open', old_iso, requests=[{'id': 'c3-0'}])
		f_un = T10._write_turn(tdir, 'k-un', '44444444-4444-4444-4444-444444444444', 'open', old_iso, requests=[{'id': 'c4-0'}])
		p_ctx = T10._write_ctx(tdir, '11111111-1111-1111-1111-111111111111', {'role': 'primary', 'turn_key': 'k-comm'})
		for g_name, g_rids, g_steps in (('native-k-comm', ['c1-0', 'c1-1'], [287, 288]), ('native-k-part', ['c2-0'], [289]), ('native-k-live', ['c3-0'], [290])):
			T10._write_group(jdir, g_name, g_rids, g_steps)
		lv_fn = lambda _s, c: LivenessProbe.STATE_RUNNING_LIVE if '33333333-3333-3333-3333-333333333333' == c else LivenessProbe.STATE_IDLE_HAS_COMPLETED
		with patch.object(LivenessProbe, 'classify_platform_liveness', side_effect=lv_fn):
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=now_ts).run()
		self.assertEqual(['k-comm'], rep['abandoned_turns'])
		comm_doc = json.loads(f_comm.read_text(encoding='utf-8'))
		self.assertEqual(('abandoned', 'turn_sanitize_already_committed'), (comm_doc['status'], comm_doc['abandoned_reason']))
		self.assertFalse(p_ctx.exists())
		self.assertTrue(all(('open' == json.loads(fp.read_text(encoding='utf-8'))['status'] for fp in (f_part, f_live, f_un))))
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root, now_ts, cid = (self._tmp_root('t9'), 1798243200.0, '11111111-1111-1111-1111-111111111111')
		tdir, jdir = T10._seed_project(root)
		be = root / 'be'
		be.mkdir()
		with closing(sqlite3.connect(be / 'conversation_summaries.db')) as conn:
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, 0, 1)', (cid, 'CASCADE_RUN_STATUS_IDLE'))
			conn.commit()
		T10._write_turn(tdir, 'k-old', cid, 'open', '2026-12-20T00:00:00+00:00', backend=be, platform='Antigravity')
		p_child = T10._write_ctx(tdir, '22222222-2222-2222-2222-222222222222', {'native_backend': str(be), 'platform': 'Antigravity', 'role': 'child'}, now_ts - 7200.0)
		rel_ign = 'ꘖ/data/turns/subagent-concurrency/quota-cache.json'
		with patch('Df.Harness.Runtime.SettingsLoader.SettingsLoader.run', side_effect=ValueError('Missing addons_profiles_json')), patch('Df.Harness.Git.GlobalIgnoreSyncer.GlobalIgnoreSyncer.untrack_ignored_ephemeral', return_value=[rel_ign]) as m_untrack:
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=now_ts).run()
		self.assertEqual(['k-old'], rep['abandoned_turns'])
		self.assertFalse(p_child.exists())
		self.assertEqual([rel_ign], rep['untracked_ignored_files'])
		self.assertEqual(1, m_untrack.call_count)
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`T10.t1()`
	# @used-by :meth:`T10.t2()`
	# @used-by :meth:`T10.t3()`
	# @used-by :meth:`T10.t4()`
	# @used-by :meth:`T10.t5()`
	# @used-by :meth:`T10.t6()`
	# @used-by :meth:`T10.t7()`
	# @used-by :meth:`T10.t8()`
	# @used-by :meth:`T10.t9()`
	@staticmethod
	def _seed_project(root: Path) -> tuple[Path, Path]:
		tdir, jdir = (root / 'ꘖ/data/turns', root / 'ꙮ')
		tdir.mkdir(parents=True, exist_ok=True)
		(jdir / '≻/1–20').mkdir(parents=True, exist_ok=True)
		(jdir / '≺/1–20').mkdir(parents=True, exist_ok=True)
		return (tdir, jdir)
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`T10.t2()`
	# @used-by :meth:`T10.t5()`
	@staticmethod
	def _seed_quota(tdir: Path, mtime: float, *, with_inst: bool=False) -> Path:
		sc = tdir / 'subagent-concurrency'
		sc.mkdir(parents=True, exist_ok=True)
		(sc / 'quota-cache.json').write_text('{}', encoding='utf-8')
		os.utime(sc / 'quota-cache.json', (mtime, mtime))
		if with_inst:
			(sc / 'quota-cache-A7.json').write_text('{}', encoding='utf-8')
		return sc
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
	# @used-by :meth:`T10.t1()`
	# @used-by :meth:`T10.t2()`
	# @used-by :meth:`T10.t3()`
	# @used-by :meth:`T10.t4()`
	# @used-by :meth:`T10.t5()`
	# @used-by :meth:`T10.t6()`
	# @used-by :meth:`T10.t7()`
	# @used-by :meth:`T10.t8()`
	# @used-by :meth:`T10.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`T10.t3()`
	# @used-by :meth:`T10.t4()`
	# @used-by :meth:`T10.t8()`
	# @used-by :meth:`T10.t9()`
	@staticmethod
	def _write_ctx(tdir: Path, cid: str, payload: dict, mtime: float | None=None) -> Path:
		fp = tdir / f'{cid}-active-context.json'
		fp.write_text(json.dumps({'conversation_id': cid, **payload}), encoding='utf-8')
		if None is not mtime:
			os.utime(fp, (mtime, mtime))
		return fp
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`T10.t8()`
	@staticmethod
	def _write_group(jdir: Path, turn_name: str, req_ids: list[str], steps: list[int]) -> Path:
		gp = dfh_state_dir(jdir) / 'answer-groups' / f'{turn_name}.json'
		gp.parent.mkdir(parents=True, exist_ok=True)
		gp.write_text(json.dumps({'journal': str(jdir), 'request_ids': req_ids, 'status': 'complete', 'steps': steps, 'turn': turn_name}), encoding='utf-8')
		return gp
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`T10.t2()`
	# @used-by :meth:`T10.t5()`
	# @used-by :meth:`T10.t7()`
	@staticmethod
	def _write_res(jdir: Path, entries: dict) -> Path:
		res_p = dfh_state_dir(jdir) / TURN_RESERVATIONS_FILE
		res_p.parent.mkdir(parents=True, exist_ok=True)
		res_p.write_text(json.dumps({'reservations': entries}, indent=2), encoding='utf-8')
		return res_p
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`T10.t1()`
	# @used-by :meth:`T10.t2()`
	# @used-by :meth:`T10.t3()`
	# @used-by :meth:`T10.t4()`
	# @used-by :meth:`T10.t5()`
	# @used-by :meth:`T10.t7()`
	# @used-by :meth:`T10.t8()`
	# @used-by :meth:`T10.t9()`
	@staticmethod
	def _write_turn(tdir: Path, key: str, cid: str, status: str, ts_iso: str, *, backend: Path | None=None, platform: str='antigravity', requests: list[dict] | None=None, steps: list[int] | None=None) -> Path:
		fp = tdir / f'{key}.json'
		doc = {'conversation_id': cid, 'key': key, 'platform': platform, 'started_at': ts_iso, 'status': status, 'updated_at': ts_iso}
		if None is not backend:
			doc['native_backend'] = str(backend)
		if None is not requests:
			doc['requests'] = requests
		if None is not steps:
			doc['reserved_journal_steps'] = steps
		fp.write_text(json.dumps(doc), encoding='utf-8')
		return fp
