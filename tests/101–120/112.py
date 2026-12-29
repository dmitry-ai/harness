# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideCli import EmergencyOverrideCli
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.lib import cli_registry_defs as defs, oc_db
import argparse
import atexit
import json
import os
import sqlite3
import tempfile
import unittest
# 2026-12-28
# "Implement Emergency Mode CLI commands and lazy registry wiring":
# https://github.com/dmitry-ai/harness/issues/1154
class T112(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(frozenset({'emergency-disable', 'emergency-enable', 'emergency-status'}), defs.EMERGENCY_COMMANDS)
		saved_reg, saved_grp = (dict(defs.REGISTRY), set(defs._LOADED_GROUPS))
		try:
			defs.REGISTRY.clear()
			defs._LOADED_GROUPS.clear()
			sub = argparse.ArgumentParser().add_subparsers(dest='cmd')
			self.assertTrue(defs.dfh_add_registered_parsers(sub, target_cmd='emergency-enable'))
			self.assertTrue(defs.EMERGENCY_COMMANDS.issubset(defs.REGISTRY))
			self.assertIn('emergency', defs._LOADED_GROUPS)
		finally:
			defs.REGISTRY.clear()
			defs.REGISTRY.update(saved_reg)
			defs._LOADED_GROUPS.clear()
			defs._LOADED_GROUPS.update(saved_grp)
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, tdir = self._tmp_project('cli_guards')
		cid = '11111111-1111-1111-1111-111111111111'
		short = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='too short'))
		self.assertFalse(short['valid'])
		self.assertFalse(short['enabled'])
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'arch', 'turn_key': 'tk1', 'turns_dir': str(tdir)})
		non_prim = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Production storefront HTTP 503 outage'))
		self.assertFalse(non_prim['valid'])
		self.assertFalse(non_prim['enabled'])
		self.assertIsNone(EmergencyOverrideStore.load_active(tdir, cid))
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, tdir = self._tmp_project('cli_lifecycle')
		cid = '22222222-2222-2222-2222-222222222222'
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk2', 'turns_dir': str(tdir)})
		(tdir / 'tk2.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk2', 'native_start_step': 14, 'status': 'open'}), encoding='utf-8')
		with patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			en = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Production HTTP 503 maintenance recovery'))
			st1 = EmergencyOverrideCli.exec_status(SimpleNamespace(backend=None, conversation=cid, project=root))
			dis = EmergencyOverrideCli.exec_disable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Storefront restored to HTTP 200'))
			st2 = EmergencyOverrideCli.exec_status(SimpleNamespace(backend=None, conversation=cid, project=root))
		self.assertTrue(en['valid'] and en['enabled'] and st1['valid'] and st1['active'] and ('emergency' == st1['mode']))
		self.assertEqual(('active', 1, 'agent_cli', 14), (en['record']['status'], en['record']['epoch'], en['record']['trigger_source'], en['record']['activated_step']))
		self.assertTrue(dis['valid'] and dis['revoked'] and st2['valid'] and (not st2['active']) and ('strict' == st2['mode']))
		self.assertEqual(('revoked', 2, 14), (dis['record']['status'], dis['record']['epoch'], dis['record']['revoked_step']))
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir = self._tmp_project('cli_no_pointer')
		cid = '33333333-3333-3333-3333-333333333333'
		with patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			en = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Pre-turn-begin production outage recovery'))
			self.assertTrue(en['valid'] and en['enabled'])
			self.assertEqual('active', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('status'))
			with patch.object(EmergencyOverrideStore, 'is_child_or_reviewer_payload', return_value=True):
				dis_blocked = EmergencyOverrideCli.exec_disable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Child attempt'))
			self.assertFalse(dis_blocked['valid'] or dis_blocked['revoked'])
			self.assertEqual('active', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('status'))
			dis_ok = EmergencyOverrideCli.exec_disable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Recovery complete'))
			self.assertTrue(dis_ok['valid'] and dis_ok['revoked'])
			self.assertIsNone(EmergencyOverrideStore.load_active(tdir, cid))
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root, tdir = self._tmp_project('cli_backend_child')
		cid, parent_cid = ('44444444-4444-4444-4444-444444444444', '55555555-5555-5555-5555-555555555555')
		be = root / 'ag_backend'
		be.mkdir(parents=True, exist_ok=True)
		with closing(sqlite3.connect(be / 'conversation_summaries.db')) as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, ?)', (cid, parent_cid))
			conn.commit()
		blocked = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=be, conversation=cid, project=root, reason='Child agent attempting emergency mode'))
		self.assertFalse(blocked['valid'] or blocked['enabled'])
		with patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=parent_cid):
			blocked2 = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Backend-omitted child attempt'))
		self.assertFalse(blocked2['valid'] or blocked2['enabled'])
		self.assertIsNone(EmergencyOverrideStore.load_active(tdir, cid))
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, tdir = self._tmp_project('cli_worktree_overlay')
		wt = root / '\ua616/data/worktrees/wt1'
		wt.mkdir(parents=True, exist_ok=True)
		cid = '66666666-6666-6666-6666-666666666666'
		with patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			en = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=wt, reason='Worktree unwrap outage recovery'))
		self.assertTrue(en['valid'] and en['enabled'])
		self.assertEqual('active', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('status'))
		self.assertFalse((wt / '\ua616/data/turns').exists())
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'role': 'arch', 'turn_key': 'tk_ov', 'turns_dir': str(tdir)})
		with patch.dict(os.environ, {'HARNESS_PATHS_FILE': str(root / 'custom-paths.json')}):
			ov_blocked = EmergencyOverrideCli.exec_disable(SimpleNamespace(backend=None, conversation=cid, project=root, reason='Overlay arch attempt'))
		self.assertFalse(ov_blocked['valid'] or ov_blocked['revoked'])
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, tdir = self._tmp_project('cli_platform_handoff')
		ho_tdir = root / 'target/\ua616/data/turns'
		ho_tdir.mkdir(parents=True, exist_ok=True)
		oc_cid = 'ses_primary_01'
		ActiveTurnPointer.write(tdir, oc_cid, {'canon_root': str(root), 'conversation_id': oc_cid, 'native_start_step': 27, 'role': 'primary', 'turn_key': 'tk_ho', 'turns_dir': str(ho_tdir)})
		(ho_tdir / 'tk_ho.json').write_text(json.dumps({'conversation_id': oc_cid, 'key': 'tk_ho', 'status': 'open'}), encoding='utf-8')
		with patch.dict(os.environ, {'CODEX_THREAD_ID': '99999999-9999-9999-9999-999999999999', 'OPENCODE_SESSION_ID': oc_cid}), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=oc_cid), patch.object(oc_db, 'dfh_oc_resolve_session_db', return_value=(None, None, oc_cid)):
			en = EmergencyOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=None, platform='opencode', project=root, reason='OpenCode platform env precedence check'))
		self.assertTrue(en['valid'] and en['enabled'])
		self.assertEqual((oc_cid, 27), (en['conversation_id'], en['record']['activated_step']))
		with patch.dict(os.environ, {'CODEX_THREAD_ID': '', 'OPENCODE_SESSION_ID': ''}):
			missing = EmergencyOverrideCli.exec_status(SimpleNamespace(backend=None, conversation=None, platform='antigravity', project=root))
		self.assertFalse(missing['valid'] or missing['active'])
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`T112.t2()`
	# @used-by :meth:`T112.t3()`
	# @used-by :meth:`T112.t4()`
	# @used-by :meth:`T112.t5()`
	# @used-by :meth:`T112.t6()`
	# @used-by :meth:`T112.t7()`
	@classmethod
	def _tmp_project(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		tdir = root / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)