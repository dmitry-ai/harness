# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Journal.IdleProbeCache import IdleProbeCache
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Journal.ReservationPreservationPolicy import ReservationPreservationPolicy
from Df.Harness.Journal.TurnSanitizer import TurnSanitizer
from Df.Harness.lib.completion_commands import dfh_begin
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_state_dir
from Df.Harness.lib.journal_integrity_ops import dfh_acknowledged_sequence_gaps, dfh_check_project_journal_problems, dfh_sync_begin_turn_state, dfh_validate_finalize_journal
from Df.Harness.lib.journal_reservations import dfh_iter_turn_reservations, dfh_reserve_turn_steps, dfh_reserve_turn_steps_with_prior
from Df.Harness.lib.journal_sync_ops import dfh_reconcile_foreign_open_reservations
from types import SimpleNamespace
import atexit
import importlib
import json
import os
import sqlite3
import tempfile
import time
import unittest
# 2027-01-01
# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
# https://github.com/dmitry-ai/harness/issues/1615
# 2027-01-01
# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
# https://github.com/dmitry-ai/harness/issues/1630
for _mod in ('Df.Harness.Completion.TurnTelemetryRepository', 'Df.Harness.Gate.ActiveTurnPointer', 'Df.Harness.Gate.EmergencyOverrideStore', 'Df.Harness.Gate.FreestyleOverrideStore', 'Df.Harness.Gate.LiteOverrideStore', 'Df.Harness.Git.GlobalIgnoreSyncer', 'Df.Harness.Journal.ForeignSyncQuarantine', 'Df.Harness.Journal.IntegrityAuditor', 'Df.Harness.Journal.JournalBaselineSpecification', 'Df.Harness.Journal.PendingIndex', 'Df.Harness.Perf.TelemetryDigestWriter', 'Df.Harness.Policy.ActivePolicyProjection', 'Df.Harness.Policy.PolicyCompilerService', 'Df.Harness.Policy.PresetPolicyReconciler', 'Df.Harness.Policy.TurnPolicyRepository', 'Df.Harness.lib.completion_commands', 'Df.Harness.lib.completion_core', 'Df.Harness.lib.completion_state', 'Df.Harness.lib.journal_records', 'Df.Harness.lib.path_resolve', 'agent_tools.issue_lifecycle'):
	importlib.import_module(_mod)
_REG = importlib.import_module('Df.Harness.lib.path_resolve').dfh_load_registry()
importlib.import_module('Df.Harness.Aspect.AspectCatalog').AspectCatalog.build_registry()
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
# @used-by pytest
class T236(unittest.TestCase):
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		root, tdir, jdir = T236._seed_ws('t1')
		now = time.time()
		fresh_iso, old_iso = ('2099-01-01T00:00:00+00:00', '2020-01-01T00:00:00+00:00')
		T236._write_turn(tdir, 'k_fi', {'cid': '11111111-1111-1111-1111-111111111111', 'jdir': jdir, 'steps': [660], 'updated_at': fresh_iso}, now - 60.0)
		T236._write_turn(tdir, 'k_fp', {'cid': '22222222-2222-2222-2222-222222222222', 'jdir': jdir, 'steps': [659], 'updated_at': fresh_iso}, now - 60.0)
		T236._write_turn(tdir, 'k_oi', {'cid': '33333333-3333-3333-3333-333333333333', 'jdir': jdir, 'steps': [655], 'updated_at': old_iso}, now - 90000.0)
		T236._write_turn(tdir, 'k_kl', {'cid': '44444444-4444-4444-4444-444444444444', 'jdir': jdir, 'steps': [650], 'updated_at': fresh_iso}, now - 10.0)
		T236._write_res(jdir, {'k_fi': ('11111111-1111-1111-1111-111111111111', 660), 'k_fp': ('22222222-2222-2222-2222-222222222222', 659), 'k_kl': ('44444444-4444-4444-4444-444444444444', 650), 'k_oi': ('33333333-3333-3333-3333-333333333333', 655)})
		skips = {'k_fi': LivenessProbe.STATE_IDLE_NO_COMPLETED, 'k_fp': 'idle_pending_uncompleted', 'k_kl': LivenessProbe.STATE_MISSING_OR_KILLED, 'k_oi': LivenessProbe.STATE_IDLE_NO_COMPLETED}
		lv = {'44444444-4444-4444-4444-444444444444': LivenessProbe.STATE_MISSING_OR_KILLED}
		with patch.object(LivenessProbe, 'classify_platform_liveness', side_effect=lambda _s, c: lv.get(c, LivenessProbe.STATE_IDLE_NO_COMPLETED)):
			pruned = LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=lambda _r: tdir, read_fn=T236._read_json, candidate_skips=skips)
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		self.assertEqual(['k_kl'], pruned)
		self.assertEqual(['k_fi', 'k_fp', 'k_oi'], sorted(dfh_iter_turn_reservations(jdir)))
		self.assertEqual('open', T236._read_json(tdir / 'k_fi.json')['status'])
		self.assertEqual('open', T236._read_json(tdir / 'k_oi.json')['status'])
		self.assertEqual({'44444444-4444-4444-4444-444444444444-0': 650}, T236._read_json(tdir / 'k_kl.json').get('reserved_step_map'))
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		root, _tdir, jdir = T236._seed_ws('t2')
		for st in (658, 661):
			T236._write_pair(jdir, st)
		cid = '6750d400-987f-4935-8d3f-2fc20d02d3ad'
		r0, r1 = (f'{cid}-0', f'{cid}-983')
		val = {'journal': str(jdir), 'journal_baseline': {'entries': {}}, 'key': 'k_revive', 'reserved_step_map': {r0: 660}, 'status': 'open'}
		turn = {'completed': False, 'requests': [{'id': r0}, {'id': r1}]}
		dfh_sync_begin_turn_state(root, val, {'conversation_id': cid}, turn, None, dir_fn=lambda _r, _j: jdir, recorded_fn=lambda _v: None, reserve_fn=dfh_reserve_turn_steps)
		self.assertEqual([660, 662], val['reserved_journal_steps'])
		self.assertEqual({r0: 660, r1: 662}, val['reserved_step_map'])
		self.assertEqual([660, 662], dfh_iter_turn_reservations(jdir)['k_revive']['steps'])
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		root, _tdir, jdir = T236._seed_ws('t3')
		for st in (660, 661):
			T236._write_pair(jdir, st)
		cid = '71ab5718-a2d7-4893-a764-1702435f95e9'
		r0 = f'{cid}-0'
		val = {'journal': str(jdir), 'journal_baseline': {'entries': {}}, 'key': 'k_occ', 'reserved_step_map': {r0: 660}, 'status': 'open'}
		turn = {'completed': False, 'requests': [{'id': r0}]}
		dfh_sync_begin_turn_state(root, val, {'conversation_id': cid}, turn, None, dir_fn=lambda _r, _j: jdir, recorded_fn=lambda _v: None, reserve_fn=dfh_reserve_turn_steps)
		self.assertEqual([662], val['reserved_journal_steps'])
		self.assertEqual({r0: 662}, val['reserved_step_map'])
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		root, tdir, jdir = T236._seed_ws('t4')
		cid = '71946c54-0f19-49be-a763-722805f9d344'
		T236._write_turn(tdir, 'k_san', {'cid': cid, 'jdir': jdir, 'steps': [659], 'updated_at': '2026-12-20T00:00:00+00:00'})
		T236._write_res(jdir, {'k_san': (cid, 659)})
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_NO_COMPLETED):
			keep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run()
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run(prune_idle=True)
		self.assertEqual([], keep['abandoned_turns'])
		self.assertEqual(['k_san'], rep['abandoned_turns'])
		doc = T236._read_json(tdir / 'k_san.json')
		self.assertEqual(('abandoned', 'turn_sanitize_pruned_idle'), (doc['status'], doc['abandoned_reason']))
		self.assertNotIn('reserved_journal_steps', doc)
		self.assertEqual({f'{cid}-0': 659}, doc.get('reserved_step_map'))
		T236._write_pair(jdir, 661)
		reclaimed = dfh_reserve_turn_steps_with_prior(jdir, 'k_san', {'conversation_id': cid, 'prior_step_map': doc['reserved_step_map'], 'request_ids': [f'{cid}-0']})
		self.assertEqual([659], reclaimed)
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		root, tdir, jdir = T236._seed_ws('t5')
		now = time.time()
		T236._write_turn(tdir, 'k_unres_fresh', {'cid': '55555555-5555-5555-5555-555555555555', 'jdir': jdir, 'steps': [655], 'updated_at': '2099-01-01T00:00:00+00:00'}, now - 30.0)
		T236._write_turn(tdir, 'k_sup', {'cid': '66666666-6666-6666-6666-666666666666', 'jdir': jdir, 'steps': [654], 'updated_at': '2099-01-01T00:00:00+00:00'}, now - 30.0)
		skips = {'k_sup': 'idle_superseded_uncompleted', 'k_unres_fresh': 'idle_pending_uncompleted'}
		LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=lambda _r: tdir, read_fn=T236._read_json, candidate_skips=skips)
		self.assertEqual('open', T236._read_json(tdir / 'k_unres_fresh.json')['status'])
		sup_doc = T236._read_json(tdir / 'k_sup.json')
		self.assertEqual('abandoned', sup_doc['status'])
		self.assertEqual({'66666666-6666-6666-6666-666666666666-0': 654}, sup_doc.get('reserved_step_map'))
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		root, tdir, jdir = T236._seed_ws('t6')
		cid_l = '77777777-7777-7777-7777-777777777777'
		(tdir / 'k_leg.json').write_text(json.dumps({'conversation_id': cid_l, 'journal': str(jdir), 'key': 'k_leg', 'platform': 'antigravity', 'requests': [{'id': f'{cid_l}-0'}], 'status': 'open', 'updated_at': '2020-01-01T00:00:00+00:00'}), encoding='utf-8')
		T236._write_res(jdir, {'k_leg': (cid_l, 657)})
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
			LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=lambda _r: tdir, read_fn=T236._read_json, candidate_skips={'k_leg': LivenessProbe.STATE_MISSING_OR_KILLED})
		self.assertEqual({f'{cid_l}-0': 657}, T236._read_json(tdir / 'k_leg.json').get('reserved_step_map'))
		T236._write_pair(jdir, 661)
		self.assertEqual([657], ReservationPreservationPolicy.reserve_for_state_path(jdir, 'k_leg', tdir / 'k_leg.json', {'cid': cid_l, 'req_ids': [f'{cid_l}-0']}))
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		root, tdir, jdir = T236._seed_ws('t7')
		T236._write_pair(jdir, 659)
		cid_a, cid_b = ('aaaaaaaa-1111-1111-1111-111111111111', 'bbbbbbbb-2222-2222-2222-222222222222')
		T236._write_turn(tdir, 'k_a', {'cid': cid_a, 'jdir': jdir, 'steps': [660], 'updated_at': '2020-01-01T00:00:00+00:00'}, time.time() - 900000.0)
		T236._write_res(jdir, {'k_a': (cid_a, 660)})
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_NO_COMPLETED):
			self.assertEqual([], LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=lambda _r: tdir, read_fn=T236._read_json, candidate_skips={'k_a': LivenessProbe.STATE_IDLE_NO_COMPLETED}))
		self.assertEqual([661], dfh_reserve_turn_steps(jdir, 'k_b', cid_b, [f'{cid_b}-0']))
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		root, tdir, jdir = T236._seed_ws('t8')
		for st in (1, 3):
			(jdir / f'≻/1–20').mkdir(parents=True, exist_ok=True)
			(jdir / f'≺/1–20').mkdir(parents=True, exist_ok=True)
			(jdir / f'≻/1–20/{st}.md').write_text('req', encoding='utf-8')
			(jdir / f'≺/1–20/{st}.md').write_text('res', encoding='utf-8')
		cid_a, cid_b = ('dddddddd-1111-1111-1111-111111111111', 'eeeeeeee-2222-2222-2222-222222222222')
		T236._write_turn(tdir, 'k_int', {'cid': cid_a, 'jdir': jdir, 'steps': [2], 'updated_at': '2020-01-01T00:00:00+00:00'})
		T236._write_res(jdir, {'k_int': (cid_a, 2)})
		pp = SimpleNamespace(journal_dir=jdir, rel_to_root=lambda p: Path(p).as_posix(), root=root)
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_NO_COMPLETED):
			self.assertEqual([], dfh_check_project_journal_problems(pp))
			self.assertEqual({1, 3}, dfh_validate_finalize_journal(root, jdir, {'requests': [{'native_conversation_id': cid_b}]}))
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		root, tdir, jdir = T236._seed_ws('t9')
		be = root / 'codex_home'
		(be / 'sessions').mkdir(parents=True)
		c_live, c_dead = ('11111111-aaaa-4aaa-8aaa-111111111111', '22222222-bbbb-4bbb-8bbb-222222222222')
		(be / 'sessions' / f'rollout-2026-{c_live}.jsonl').write_text('{}\n', encoding='utf-8')
		for tk, cid, st in (('k_cx_live', c_live, 2), ('k_cx_dead', c_dead, 4)):
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'journal': str(jdir), 'key': tk, 'native_backend': str(be), 'platform': 'codex', 'requests': [{'id': f'codex:{cid}:0'}], 'reserved_journal_steps': [st], 'status': 'open', 'updated_at': '2020-01-01T00:00:00+00:00'}), encoding='utf-8')
		rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run()
		self.assertEqual(['k_cx_dead'], rep['abandoned_turns'])
		self.assertEqual('open', T236._read_json(tdir / 'k_cx_live.json')['status'])
		self.assertTrue(ReservationPreservationPolicy.is_codex_session_alive({'native_backend': str(be)}, c_live))
		self.assertFalse(ReservationPreservationPolicy.is_codex_session_alive({'native_backend': str(be)}, c_dead))
		self.assertEqual('active_parallel_reservation', ReservationPreservationPolicy.parallel_classification({'native_backend': str(be), 'platform': 'codex', 'status': 'open'}, c_live, lambda _s, _c: ''))
		self.assertIsNone(ReservationPreservationPolicy.parallel_classification({'native_backend': str(be), 'platform': 'codex', 'status': 'open'}, c_dead, lambda _s, _c: ''))
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		root, tdir, jdir = T236._seed_ws('t10')
		p_cid = '33333333-cccc-4ccc-8ccc-333333333333'
		(tdir / 'k_prep.json').write_text(json.dumps({'conversation_id': p_cid, 'delivery': None, 'journal': str(jdir), 'key': 'k_prep', 'platform': 'antigravity', 'prepared': {'journal_steps': [5]}, 'status': 'prepared', 'updated_at': '2020-01-01T00:00:00+00:00'}), encoding='utf-8')
		res_map = {f'k_i{i}': (f'{i:08x}-0000-4000-8000-000000000000', 100 + i) for i in range(13)}
		for i, (tk, (cid, st)) in enumerate(res_map.items()):
			T236._write_turn(tdir, tk, {'cid': cid, 'jdir': jdir, 'steps': [st], 'updated_at': f'2026-12-31T00:00:{i:02d}+00:00'})
		T236._write_res(jdir, res_map)
		calls: list[str] = []
		with patch.object(LivenessProbe, 'classify_platform_liveness', side_effect=lambda _s, c: (calls.append(c) or (LivenessProbe.STATE_IDLE_HAS_COMPLETED if p_cid == c else LivenessProbe.STATE_IDLE_NO_COMPLETED))):
			synced = dfh_reconcile_foreign_open_reservations(root, 'ffffffff-0000-4000-8000-000000000000', journal_directory=jdir, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=T236._read_json, sync_fn=lambda _r, c, **_kw: {'turns': [{'turn_key': 'k_prep'}]})
			first_n = len(calls)
			dfh_reconcile_foreign_open_reservations(root, 'ffffffff-0000-4000-8000-000000000000', journal_directory=jdir, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=T236._read_json, sync_fn=lambda _r, c, **_kw: {'turns': [{'turn_key': 'k_prep'}]})
		self.assertEqual([p_cid], [x['conversation_id'] for x in synced])
		self.assertLessEqual(first_n, 12)
		self.assertLess(len(calls) - first_n, 10)
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t11(self) -> None:
		root, tdir, jdir = T236._seed_ws('t11')
		cid_s = '88888888-8888-8888-8888-888888888888'
		(tdir / 'k_san_leg.json').write_text(json.dumps({'conversation_id': cid_s, 'journal': str(jdir), 'key': 'k_san_leg', 'platform': 'antigravity', 'requests': [{'id': f'{cid_s}-0'}], 'status': 'open', 'updated_at': '2020-01-01T00:00:00+00:00'}), encoding='utf-8')
		T236._write_res(jdir, {'k_san_leg': (cid_s, 656)})
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED), patch('Df.Harness.Git.GlobalIgnoreSyncer.GlobalIgnoreSyncer.untrack_ignored_ephemeral', return_value=[]):
			TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run()
		self.assertEqual({f'{cid_s}-0': 656}, T236._read_json(tdir / 'k_san_leg.json').get('reserved_step_map'))
		T236._write_pair(jdir, 661)
		self.assertEqual([656], ReservationPreservationPolicy.reserve_for_state_path(jdir, 'k_san_leg', tdir / 'k_san_leg.json', {'cid': cid_s, 'req_ids': [f'{cid_s}-0']}))
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t12(self) -> None:
		root, tdir, jdir = T236._seed_ws('t12')
		T236._write_pair(jdir, 659)
		cid_b = 'bbbbbbbb-2222-2222-2222-222222222222'
		T236._write_turn(tdir, 'k_b', {'cid': cid_b, 'jdir': jdir, 'steps': [660], 'updated_at': '2020-01-01T00:00:00+00:00'})
		T236._write_res(jdir, {'k_b': (cid_b, 660)})
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
			self.assertEqual(['k_b'], LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=lambda _r: tdir, read_fn=T236._read_json, candidate_skips={'k_b': LivenessProbe.STATE_MISSING_OR_KILLED}))
		self.assertEqual(set(), dfh_acknowledged_sequence_gaps(jdir))
		self.assertEqual([660], dfh_reserve_turn_steps(jdir, 'k_c', 'cccccccc-3333-3333-3333-333333333333', ['c-0']))
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t13(self) -> None:
		root, tdir, jdir = T236._seed_ws('t13')
		self.assertIsNone(ReservationPreservationPolicy.parallel_classification({'native_reconciliation': {'valid': False}, 'platform': 'antigravity', 'status': 'open'}, 'c-bad', lambda _s, _c: 'running_live'))
		(jdir / '≻/1–20').mkdir(parents=True, exist_ok=True)
		(jdir / '≺/1–20').mkdir(parents=True, exist_ok=True)
		(jdir / '≻/1–20/1.md').write_text('req', encoding='utf-8')
		(jdir / '≺/1–20/1.md').write_text('res', encoding='utf-8')
		T236._write_res(jdir, {'k_b': ('bbbbbbbb-0000-4000-8000-000000000000', 3)})
		self.assertEqual([2], ReservationPreservationPolicy.acknowledge_interior_gaps(jdir, [2], 'deleted below active'))
		self.assertEqual({2}, dfh_acknowledged_sequence_gaps(jdir))
		T236._write_turn(tdir, 'k_alive', {'cid': '11111111-0000-4000-8000-000000000000', 'jdir': jdir, 'steps': [5], 'updated_at': '2026-12-31T00:00:00+00:00'})
		c1 = IdleProbeCache(tdir, 1000.0)
		c1.record_miss({'conversation_id': '11111111-0000-4000-8000-000000000000', 'reason': LivenessProbe.STATE_IDLE_NO_COMPLETED, 'turn_key': 'k_alive'})
		c1.flush()
		self.assertFalse((tdir / IdleProbeCache.CACHE_FILE).exists())
		self.assertTrue((tdir.parent / 'caches' / IdleProbeCache.CACHE_FILE).is_file())
		c2 = IdleProbeCache(tdir, 1010.0)
		c2.record_miss({'reason': LivenessProbe.STATE_MISSING_OR_KILLED, 'turn_key': 'k_alive'})
		c2.flush()
		self.assertFalse((tdir.parent / 'caches' / IdleProbeCache.CACHE_FILE).exists())
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t14(self) -> None:
		root, tdir, jdir = T236._seed_ws('t14')
		for d in (jdir / '≻/1–20', jdir / '≺/1–20'):
			d.mkdir(parents=True, exist_ok=True)
		for st in (1, 3):
			(jdir / f'≻/1–20/{st}.md').write_text('req', encoding='utf-8')
			(jdir / f'≺/1–20/{st}.md').write_text('res', encoding='utf-8')
		cid_a = 'dddddddd-1111-1111-1111-111111111111'
		T236._write_turn(tdir, 'k_int', {'cid': cid_a, 'jdir': jdir, 'steps': [2], 'updated_at': '2020-01-01T00:00:00+00:00'})
		T236._write_res(jdir, {'k_int': (cid_a, 2)})
		pp = SimpleNamespace(journal_dir=jdir, rel_to_root=lambda p: Path(p).as_posix(), root=root)
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
			self.assertEqual(['k_int'], LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=lambda _r: tdir, read_fn=T236._read_json, candidate_skips={'k_int': LivenessProbe.STATE_MISSING_OR_KILLED}))
		self.assertEqual({2}, dfh_acknowledged_sequence_gaps(jdir))
		self.assertEqual([], dfh_check_project_journal_problems(pp))
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t15(self) -> None:
		events, res = T236._run_begin_case('t15', False)
		self.assertEqual(['title:651', 'sync:22222222-2222-4222-8222-222222222222:True:True'], events)
		self.assertEqual(1, len(res.get('foreign_reconciliation') or ()))
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t16(self) -> None:
		root, tdir, jdir = T236._seed_ws('t16')
		be = root / 'be16'
		be.mkdir(parents=True, exist_ok=True)
		c_kl, c_ms, c_id, c_cu = ('11111111-aaaa-4111-8111-111111111111', '22222222-bbbb-4222-8222-222222222222', '33333333-cccc-4333-8333-333333333333', '44444444-dddd-4444-8444-444444444444')
		with sqlite3.connect(be / 'conversation_summaries.db') as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER)')
			conn.executemany('INSERT INTO conversation_summaries VALUES (?,?,?,?)', [(c_kl, 'CASCADE_RUN_STATUS_IDLE', 0, 1), (c_id, 'CASCADE_RUN_STATUS_IDLE', 0, 0), (c_cu, 'CASCADE_RUN_STATUS_IDLE', 0, 1)])
		for tk, cid, st in (('k_kl', c_kl, 650), ('k_ms', c_ms, 651), ('k_id', c_id, 652), ('k_cu', c_cu, 653)):
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'journal': str(jdir), 'key': tk, 'native_backend': str(be), 'platform': 'antigravity', 'requests': [{'id': f'{cid}-0'}], 'reserved_journal_steps': [st], 'status': 'open', 'updated_at': '2027-01-01T00:00:00+00:00'}), encoding='utf-8')
		T236._write_res(jdir, {'k_cu': (c_cu, 653), 'k_id': (c_id, 652), 'k_kl': (c_kl, 650), 'k_ms': (c_ms, 651)})
		pruned = LivenessProbe.prune_dead_open_reservations_fast(root, jdir, {'exclude_cids': {c_cu}, 'folder_fn': lambda _r: tdir, 'read_fn': T236._read_json})
		self.assertEqual(['k_kl', 'k_ms'], pruned)
		self.assertEqual(['k_cu', 'k_id'], sorted(dfh_iter_turn_reservations(jdir)))
		self.assertEqual('abandoned', T236._read_json(tdir / 'k_kl.json')['status'])
		self.assertEqual('open', T236._read_json(tdir / 'k_id.json')['status'])
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t17(self) -> None:
		events, res = T236._run_begin_case('t17', True)
		self.assertEqual(['title:651'], events)
		self.assertNotIn('foreign_reconciliation', res)
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t10()`
	# @used-by :meth:`T236.t11()`
	# @used-by :meth:`T236.t12()`
	# @used-by :meth:`T236.t14()`
	# @used-by :meth:`T236.t16()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t5()`
	# @used-by :meth:`T236.t6()`
	# @used-by :meth:`T236.t7()`
	# @used-by :meth:`T236.t9()`
	@staticmethod
	def _read_json(path: Path) -> dict:
		return json.loads(path.read_text(encoding='utf-8'))
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :meth:`T236.t15()`
	# @used-by :meth:`T236.t17()`
	@staticmethod
	def _run_begin_case(tag: str, defer: bool) -> tuple[list[str], dict]:
		root, tdir, jdir = T236._seed_ws(tag)
		cid_c, cid_f = ('11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222')
		T236._write_turn(tdir, 'k_f15', {'cid': cid_f, 'jdir': jdir, 'steps': [650], 'updated_at': '2027-01-01T00:00:00+00:00'})
		T236._write_res(jdir, {'k_f15': (cid_f, 650)})
		events: list[str] = []
		nat = {'active_turn_id': f'ag-{cid_c}-0', 'conversation_id': cid_c, 'native_backend': str(root / 'be'), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'aborted': False, 'completed': False, 'owned': True, 'requests': [{'id': f'{cid_c}-0', 'native_step': 0, 'text': '/df--freestyle'}], 'start_step': 0, 'turn_id': f'ag-{cid_c}-0'}]}
		# @used-by :meth:`T236._run_begin_case()`
		def _sync(_r, c=None, **_kw):
			events.append(f'sync:{c}:{any(("k_f15" != p.stem and "-" not in p.stem for p in tdir.glob("*.json")))}:{(tdir / f"{cid_c}-freestyle.json").is_file()}')
			return {'turns': [{'turn_key': 'k_f15'}], 'valid': True}
		ok_chk = lambda *_a, **_kw: {'verified': True, 'violations': []}
		ops = {'code_lifecycle_status': ok_chk, 'directory': lambda _r, _j=None: jdir, 'folder': lambda _r: tdir, 'issue_first_status': ok_chk, 'native': lambda _r, _c, **_kw: nat, 'policy': lambda: {}, 'policy_registry': AspectCatalog.build_registry(), 'sync': _sync, 'tdd_status': ok_chk, 'title_sync_fn': lambda _c, t, **_kw: events.append(f'title:{t}') or {'synced': True, 'title': t}}
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		with patch.object(LivenessProbe, 'resolve_ag_summary_db', return_value=None), patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_HAS_COMPLETED), patch('Df.Harness.lib.completion_state.dfh_instruction_snapshot', return_value={}), patch('Df.Harness.lib.completion_state.dfh_similar_projects_metadata', return_value=([], [])), patch('Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.capture_begin_quota'), patch('Df.Harness.lib.completion_commands.dfh_load_registry', return_value=_REG):
			res = dfh_begin(root, cid_c, platform='antigravity', journal_directory=jdir, defer_foreign_reconcile=defer, ops=ops)
		return (events, res)
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236._run_begin_case()`
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t10()`
	# @used-by :meth:`T236.t11()`
	# @used-by :meth:`T236.t12()`
	# @used-by :meth:`T236.t13()`
	# @used-by :meth:`T236.t14()`
	# @used-by :meth:`T236.t16()`
	# @used-by :meth:`T236.t2()`
	# @used-by :meth:`T236.t3()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t5()`
	# @used-by :meth:`T236.t6()`
	# @used-by :meth:`T236.t7()`
	# @used-by :meth:`T236.t8()`
	# @used-by :meth:`T236.t9()`
	@staticmethod
	def _seed_ws(name: str) -> tuple[Path, Path, Path]:
		root = _TD_ROOT / name
		tdir, jdir = (root / 'ꘖ/data/turns', root / 'ꙮ')
		for d in (tdir, jdir / '≻/641–660', jdir / '≺/641–660', jdir / '≻/661–680', jdir / '≺/661–680'):
			d.mkdir(parents=True, exist_ok=True)
		return (root, tdir, jdir)
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236.t11()`
	# @used-by :meth:`T236.t12()`
	# @used-by :meth:`T236.t2()`
	# @used-by :meth:`T236.t3()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t6()`
	# @used-by :meth:`T236.t7()`
	@staticmethod
	def _write_pair(jdir: Path, step: int) -> None:
		bucket = '641–660' if 660 >= step else '661–680'
		(jdir / f'≻/{bucket}/{step}.md').write_text('req', encoding='utf-8')
		(jdir / f'≺/{bucket}/{step}.md').write_text('res', encoding='utf-8')
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236._run_begin_case()`
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t10()`
	# @used-by :meth:`T236.t11()`
	# @used-by :meth:`T236.t12()`
	# @used-by :meth:`T236.t13()`
	# @used-by :meth:`T236.t14()`
	# @used-by :meth:`T236.t16()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t6()`
	# @used-by :meth:`T236.t7()`
	# @used-by :meth:`T236.t8()`
	@staticmethod
	def _write_res(jdir: Path, items: dict[str, tuple[str, int]]) -> None:
		sdir = dfh_state_dir(jdir)
		sdir.mkdir(parents=True, exist_ok=True)
		res = {tk: {'conversation_id': cid, 'request_ids': [f'{cid}-0'], 'steps': [st]} for tk, (cid, st) in items.items()}
		(sdir / TURN_RESERVATIONS_FILE).write_text(json.dumps({'journal': str(jdir), 'reservations': res, 'version': 1}), encoding='utf-8')
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236._run_begin_case()`
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t10()`
	# @used-by :meth:`T236.t12()`
	# @used-by :meth:`T236.t13()`
	# @used-by :meth:`T236.t14()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t5()`
	# @used-by :meth:`T236.t7()`
	# @used-by :meth:`T236.t8()`
	@staticmethod
	def _write_turn(tdir: Path, tk: str, spec: dict, mtime: float | None=None) -> Path:
		fp, cid = (tdir / f'{tk}.json', spec['cid'])
		doc = {'conversation_id': cid, 'journal': str(spec['jdir']), 'key': tk, 'platform': 'antigravity', 'requests': [{'id': f'{cid}-0'}], 'reserved_journal_steps': list(spec['steps']), 'status': 'open', 'updated_at': spec['updated_at']}
		fp.write_text(json.dumps(doc), encoding='utf-8')
		if None is not mtime:
			os.utime(fp, (mtime, mtime))
		return fp