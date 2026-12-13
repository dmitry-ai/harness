# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import json
import sqlite3
import unittest
from test_agent_tools import TemporaryCase
import check_pre_invocation
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
# 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699
class AbandonedActiveTurnPointerCleanupTests(TemporaryCase):
	# @used-by :mod:`unittest`
	def test_01_prune_abandoned_clears_matching_pointers_and_preserves_newer_turn(self):
		proj = (self.root / 'proj_ab').resolve()
		turns_dir, jdir = (proj / '\ua616/data/turns', proj / '\ua66e')
		turns_dir.mkdir(parents=True)
		jdir.mkdir(parents=True)
		ag_cid = '22222222-2222-2222-2222-222222222222'
		tk_oc, tk_ag, tk_old, tk_newer = ('a' * 40, 'b' * 40, 'c' * 40, 'd' * 40)
		for tk, plat, cid in ((tk_oc, 'opencode', 'ses_Ab01'), (tk_ag, 'antigravity', ag_cid), (tk_old, 'opencode', 'ses_New02')):
			(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'platform': plat, 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(turns_dir, 'ses_Ab01', {'canon_root': str(proj), 'platform': 'opencode', 'role': 'primary', 'session_id': 'ses_Ab01', 'turn_key': tk_oc, 'turns_dir': str(turns_dir)})
		ActiveTurnPointer.write(turns_dir, ag_cid, {'canon_root': str(proj), 'role': 'primary', 'turn_key': tk_ag, 'turns_dir': str(turns_dir)})
		ActiveTurnPointer.write(turns_dir, 'ses_New02', {'canon_root': str(proj), 'platform': 'opencode', 'role': 'primary', 'session_id': 'ses_New02', 'turn_key': tk_newer, 'turns_dir': str(turns_dir)})
		skips = {tk_oc: 'idle_pending_uncompleted', tk_ag: 'idle_pending_uncompleted', tk_old: 'idle_superseded_uncompleted'}
		LivenessProbe.prune_stale_open_reservations(proj, jdir, folder_fn=lambda _: turns_dir, read_fn=lambda p: json.loads(Path(p).read_text(encoding='utf-8')), candidate_skips=skips)
		for tk in (tk_oc, tk_ag, tk_old):
			self.assertEqual('abandoned', json.loads((turns_dir / f'{tk}.json').read_text(encoding='utf-8'))['status'])
		self.assertIsNone(ActiveTurnPointer.read(turns_dir, 'ses_Ab01'))
		self.assertIsNone(ActiveTurnPointer.read(turns_dir, ag_cid))
		kept = ActiveTurnPointer.read(turns_dir, 'ses_New02')
		self.assertIsNotNone(kept)
		self.assertEqual(tk_newer, kept['turn_key'])
	# @used-by :mod:`unittest`
	def test_02_active_turn_pointer_rejects_stale_pointer_to_abandoned_turn(self):
		proj = (self.root / 'proj_stale').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		db = (self.root / 'OpenCode-A6/data/opencode/opencode.db').resolve()
		db.parent.mkdir(parents=True)
		conn = sqlite3.connect(db)
		try:
			conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT)')
			conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER)')
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?)', ('ses_StaleAb1', None, proj.as_posix()))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?)', ('u1', 'ses_StaleAb1', 'user', 5))
			conn.commit()
		finally:
			conn.close()
		tk = dfh_expected_turn_key(db.parent, 'ses_StaleAb1', 5, platform='opencode')
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_StaleAb1', 'key': tk, 'native_backend': str(db.parent), 'native_start_step': 5, 'native_turn_id': 'oc-ses_StaleAb1-5', 'platform': 'opencode', 'status': 'abandoned'}), encoding='utf-8')
		ActiveTurnPointer.write(turns_dir, 'ses_StaleAb1', {'backend': str(db.parent), 'canon_root': str(proj), 'db_path': str(db), 'native_start_step': 5, 'platform': 'opencode', 'role': 'primary', 'session_id': 'ses_StaleAb1', 'state_sig': [0, 0], 'turn_id': 'oc-ses_StaleAb1-5', 'turn_key': tk, 'turns_dir': str(turns_dir)})
		pay = {'conversationId': 'ses_StaleAb1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_StaleAb1'}
		with mock.patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', return_value={'fallback': True}) as m_fb:
			res = ActiveTurnPointer.resolve_turn_context(pay)
		self.assertEqual({'fallback': True}, res)
		self.assertEqual(1, m_fb.call_count)
	# @used-by :mod:`unittest`
	def test_03_unmocked_opencode_fallback_does_not_resurrect_abandoned_pointer(self):
		proj = (self.root / 'proj_oc_nores').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		db = (self.root / 'OpenCode-A6/data/opencode/opencode.db').resolve()
		db.parent.mkdir(parents=True)
		conn = sqlite3.connect(db)
		try:
			conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT)')
			conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, data TEXT)')
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?)', ('ses_AbNoRes1', None, proj.as_posix()))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?)', ('u1', 'ses_AbNoRes1', 'user', 7, 100, '{"text":"hello"}'))
			conn.commit()
		finally:
			conn.close()
		tk = dfh_expected_turn_key(db.parent, 'ses_AbNoRes1', 7, platform='opencode')
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_AbNoRes1', 'key': tk, 'native_backend': str(db.parent), 'native_start_step': 7, 'native_turn_id': 'oc-ses_AbNoRes1-7', 'platform': 'opencode', 'status': 'abandoned'}), encoding='utf-8')
		pay = {'conversationId': 'ses_AbNoRes1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_AbNoRes1'}
		res = ActiveTurnPointer.resolve_turn_context(pay)
		self.assertIsNotNone(res)
		self.assertIsNone(ActiveTurnPointer.read(turns_dir, 'ses_AbNoRes1'))
	# @used-by :mod:`unittest`
	def test_04_unmocked_antigravity_fallback_does_not_resurrect_abandoned_pointer(self):
		proj = (self.root / 'proj_ag_nores').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		cid = '33333333-3333-3333-3333-333333333333'
		backend = (self.root / 'ag_be').resolve()
		conv_db = backend / 'conversations' / f'{cid}.db'
		conv_db.parent.mkdir(parents=True)
		(backend / 'brain' / cid).mkdir(parents=True)
		conn = sqlite3.connect(conv_db)
		try:
			conn.execute('CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, status INTEGER)')
			conn.execute('INSERT INTO steps VALUES (3, 14, 5)')
			conn.commit()
		finally:
			conn.close()
		tk = dfh_expected_turn_key(backend, cid, 3)
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_backend': str(backend), 'native_start_step': 3, 'native_turn_id': f'ag-{cid}-3', 'platform': 'antigravity', 'status': 'abandoned'}), encoding='utf-8')
		pay = {'conversationId': cid, 'cwd': str(proj)}
		res = ActiveTurnPointer.resolve_turn_context(pay, backend_override=backend)
		self.assertIsNotNone(res)
		self.assertIsNone(ActiveTurnPointer.read(turns_dir, cid))
	# @used-by :mod:`unittest`
	def test_05_handed_off_sync_skips_abandoned_target_in_gate_and_fast_exit(self):
		launcher, target = ((self.root / 'proj_launcher').resolve(), (self.root / 'proj_target').resolve())
		l_turns, t_turns = (launcher / '\ua616/data/turns', target / '\ua616/data/turns')
		l_turns.mkdir(parents=True)
		t_turns.mkdir(parents=True)
		cid, tk = ('44444444-4444-4444-4444-444444444444', 'e' * 40)
		(l_turns / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'handed_off_to': {'project_root': str(target)}, 'key': tk, 'native_start_step': 4, 'status': 'handed_off'}), encoding='utf-8')
		(t_turns / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_start_step': 4, 'status': 'abandoned'}), encoding='utf-8')
		skip, h_dir, t_st, _ = check_pre_invocation._fast_handoff_target(l_turns, target, tk)
		self.assertTrue(skip)
		self.assertIsNone(h_dir)
		self.assertIsNone(t_st)
		PreInvocationGate._PreInvocationGate__sync_handed_off_pointer({'backend': (self.root / 'be').resolve(), 'canon_root': launcher, 'conversation_id': cid, 'platform': 'antigravity', 't_path': None}, 4)
		self.assertIsNone(ActiveTurnPointer.read(l_turns, cid))
		self.assertIsNone(ActiveTurnPointer.read(t_turns, cid))
if '__main__' == __name__:
	unittest.main()