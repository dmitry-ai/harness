# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Journal.ReservationPreservationPolicy import ReservationPreservationPolicy
from Df.Harness.Journal.TurnSanitizer import TurnSanitizer
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_state_dir
from Df.Harness.lib.journal_integrity_ops import dfh_sync_begin_turn_state
from Df.Harness.lib.journal_reservations import dfh_iter_turn_reservations, dfh_reserve_turn_steps, dfh_reserve_turn_steps_with_prior
import atexit
import importlib
import json
import os
import tempfile
import time
import unittest
for _mod in ('Df.Harness.Gate.ActiveTurnPointer', 'Df.Harness.Gate.LiteOverrideStore', 'Df.Harness.Journal.JournalBaselineSpecification', 'Df.Harness.lib.journal_records', 'Df.Harness.lib.path_resolve'):
	importlib.import_module(_mod)
importlib.import_module('Df.Harness.lib.path_resolve').dfh_load_registry()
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
		self.assertEqual(['k_kl', 'k_oi'], pruned)
		self.assertEqual(['k_fi', 'k_fp'], sorted(dfh_iter_turn_reservations(jdir)))
		self.assertEqual('open', T236._read_json(tdir / 'k_fi.json')['status'])
		self.assertEqual({'33333333-3333-3333-3333-333333333333-0': 655}, T236._read_json(tdir / 'k_oi.json').get('reserved_step_map'))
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
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_NO_COMPLETED):
			rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run()
		self.assertEqual(['k_san'], rep['abandoned_turns'])
		doc = T236._read_json(tdir / 'k_san.json')
		self.assertEqual('abandoned', doc['status'])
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
		T236._write_pair(jdir, 661)
		cid_l, cid_s = ('77777777-7777-7777-7777-777777777777', '88888888-8888-8888-8888-888888888888')
		for tk, cid, st_num in (('k_leg', cid_l, 657), ('k_san_leg', cid_s, 656)):
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'journal': str(jdir), 'key': tk, 'platform': 'antigravity', 'requests': [{'id': f'{cid}-0'}], 'status': 'open', 'updated_at': '2020-01-01T00:00:00+00:00'}), encoding='utf-8')
		T236._write_res(jdir, {'k_leg': (cid_l, 657), 'k_san_leg': (cid_s, 656)})
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
			LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=lambda _r: tdir, read_fn=T236._read_json, candidate_skips={'k_leg': LivenessProbe.STATE_MISSING_OR_KILLED})
			TurnSanitizer(root, min_age_hours=24.0, apply=True, journal_directory=jdir, now_ts=1798243200.0).run()
		self.assertEqual({f'{cid_l}-0': 657}, T236._read_json(tdir / 'k_leg.json').get('reserved_step_map'))
		self.assertEqual({f'{cid_s}-0': 656}, T236._read_json(tdir / 'k_san_leg.json').get('reserved_step_map'))
		self.assertEqual([657], ReservationPreservationPolicy.reserve_for_state_path(jdir, 'k_leg', tdir / 'k_leg.json', {'cid': cid_l, 'req_ids': [f'{cid_l}-0']}))
		self.assertEqual([656], ReservationPreservationPolicy.reserve_for_state_path(jdir, 'k_san_leg', tdir / 'k_san_leg.json', {'cid': cid_s, 'req_ids': [f'{cid_s}-0']}))
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t5()`
	# @used-by :meth:`T236.t6()`
	@staticmethod
	def _read_json(path: Path) -> dict:
		return json.loads(path.read_text(encoding='utf-8'))
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t2()`
	# @used-by :meth:`T236.t3()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t5()`
	# @used-by :meth:`T236.t6()`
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
	# @used-by :meth:`T236.t2()`
	# @used-by :meth:`T236.t3()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t6()`
	@staticmethod
	def _write_pair(jdir: Path, step: int) -> None:
		bucket = '641–660' if 660 >= step else '661–680'
		(jdir / f'≻/{bucket}/{step}.md').write_text('req', encoding='utf-8')
		(jdir / f'≺/{bucket}/{step}.md').write_text('res', encoding='utf-8')
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t6()`
	@staticmethod
	def _write_res(jdir: Path, items: dict[str, tuple[str, int]]) -> None:
		sdir = dfh_state_dir(jdir)
		sdir.mkdir(parents=True, exist_ok=True)
		res = {tk: {'conversation_id': cid, 'request_ids': [f'{cid}-0'], 'steps': [st]} for tk, (cid, st) in items.items()}
		(sdir / TURN_RESERVATIONS_FILE).write_text(json.dumps({'journal': str(jdir), 'reservations': res, 'version': 1}), encoding='utf-8')
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`T236.t1()`
	# @used-by :meth:`T236.t4()`
	# @used-by :meth:`T236.t5()`
	@staticmethod
	def _write_turn(tdir: Path, tk: str, spec: dict, mtime: float | None=None) -> Path:
		fp, cid = (tdir / f'{tk}.json', spec['cid'])
		doc = {'conversation_id': cid, 'journal': str(spec['jdir']), 'key': tk, 'platform': 'antigravity', 'requests': [{'id': f'{cid}-0'}], 'reserved_journal_steps': list(spec['steps']), 'status': 'open', 'updated_at': spec['updated_at']}
		fp.write_text(json.dumps(doc), encoding='utf-8')
		if None is not mtime:
			os.utime(fp, (mtime, mtime))
		return fp