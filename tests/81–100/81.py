# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Completion.TurnTelemetryRepository import TurnTelemetryRepository
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
from Df.Harness.Issue.IssueScopeContextResolver import IssueScopeContextResolver
from Df.Harness.Issue.SessionDetector import SessionDetector as _warm_sd
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
from agent_tools import path_registry as _warm_pr
import atexit
import check_pre_invocation
import json
import shutil
import sqlite3
import tempfile
import unittest
# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
# @used-by :mod:`unittest`
class T81(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t81_')).resolve()
	# 2026-12-30
	# "Pre-seed SQLite fixtures and warm hook budget in T81":
	# https://github.com/dmitry-ai/harness/issues/1329
	_WARM = (_warm_pr.load_registry(), _warm_sd(env={'ANTIGRAVITY_CONVERSATION_ID': 'warm'}).detect(), dfh_evaluate_hot_hook_transitive_budgets(_WT, ['scripts/check_pre_invocation.py', 'scripts/Df/Harness/Hook/PreInvocationGate.py', 'scripts/Df/Harness/Gate/ActiveTurnPointer.py', 'scripts/pre_invocation_oc_fast.py']), IssueScopeContextResolver.resolve({'consumable': [(_TMP_ROOT / 'warm.md', b'')], 'env': {}, 'repo_slug': 'acme/warm'}), ActiveTurnPointer.read(_TMP_ROOT, 'warm'))
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._TMP_ROOT / 'c1'
		tdir, ag_be = (root / 'ꘖ/data/turns', root / 'user\\.gemini\\antigravity')
		tdir.mkdir(parents=True, exist_ok=True)
		cid, oc_cid = ('11111111-1111-4111-8111-111111111111', 'ses_demo1234')
		check_pre_invocation._fast_sync_primary_pointer(root, tdir, ag_be, cid, 0, {'key': 'tk1', 'status': 'open'}, '')
		self.assertEqual('antigravity', ActiveTurnPointer.read(tdir, cid)['platform'])
		check_pre_invocation._fast_write_child_context(root, ag_be, '22222222-2222-4222-8222-222222222222')
		self.assertEqual('antigravity', ActiveTurnPointer.read(tdir, '22222222-2222-4222-8222-222222222222')['platform'])
		p_ag = PreInvocationGate._PreInvocationGate__pointer_doc({'backend': ag_be, 'conversation_id': cid, 'platform': 'antigravity'}, root, tdir, 'tk1', 0, handoff_target=None, launcher_turns=None, turn_id=None)
		self.assertEqual('antigravity', p_ag['platform'])
		ActiveTurnPointer._ActiveTurnPointer__cache_fallback_pointers(tdir, {'backend': ag_be, 'canon_root': root, 'handoff_target_root': None, 'launcher_turns_dir': None, 'native_start_step': 0, 'session_id': cid, 't_path': None, 'turn_id': f'ag-{cid}-0', 'turn_key': 'tk1', 'turns_dir': tdir})
		self.assertEqual('antigravity', ActiveTurnPointer.read(tdir, cid)['platform'])
		(tdir / f'{cid}-active-context.json').write_text(json.dumps({'backend': str(ag_be), 'conversation_id': cid, 'role': 'primary', 'turn_id': f'ag-{cid}-0', 'turn_key': 'tk1'}), encoding='utf-8')
		TurnTelemetryRepository.sync_active_pointer(root, tdir, 'tk1', cid, native_start_step=0, backend=ag_be)
		self.assertEqual('antigravity', ActiveTurnPointer.read(tdir, cid)['platform'])
		TurnTelemetryRepository.sync_handoff_pointer(tdir, root, tdir, oc_cid, 'tk-oc', backend=root / 'oc', turn_id=f'oc-{oc_cid}-1')
		self.assertEqual('opencode', ActiveTurnPointer.read(tdir, oc_cid)['platform'])
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-30
		# "Pre-seed SQLite fixtures and warm hook budget in T81":
		# https://github.com/dmitry-ai/harness/issues/1329
		root, tdir, bf = self._SEEDS['t2']
		cid, ag_be = ('11111111-1111-4111-8111-111111111111', root / '.gemini/antigravity')
		(tdir / 'tk-open.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk-open', 'native_backend': str(ag_be), 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		res = IssueScopeContextResolver.resolve({'consumable': [(bf, b'body\n')], 'env': {}, 'repo_slug': None})
		self.assertEqual((root, tdir, cid, 'antigravity', 'tk-open'), (res['project_root'], res['turns_dir'], res['conversation_id'], res['platform'], res['turn_key']))
		self.assertEqual(str(ag_be), str(res['backend']))
		res_repo = IssueScopeContextResolver.resolve({'consumable': [(bf, b'body\n')], 'env': {}, 'repo_slug': 'acme/demo'})
		self.assertEqual(root, res_repo['code_repo'])
		(tdir / f'{cid}-active-context.json').write_text(json.dumps({'backend': str(ag_be), 'conversation_id': cid, 'role': 'primary', 'turn_id': f'ag-{cid}-0', 'turn_key': 'tk-open'}), encoding='utf-8')
		res_leg = IssueScopeContextResolver.resolve({'conversation_id': cid, 'env': {}, 'project_root': root})
		self.assertEqual('antigravity', res_leg['platform'])
		res_env = IssueScopeContextResolver.resolve({'conversation_id': cid, 'env': {'ANTIGRAVITY_CONVERSATION_ID': cid}, 'project_root': root})
		self.assertEqual('antigravity', res_env['platform'])
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-30
		# "Pre-seed SQLite fixtures and warm hook budget in T81":
		# https://github.com/dmitry-ai/harness/issues/1329
		(root, tdir, bf), (h_root, h_tdir, _) = self._SEEDS['t3']
		cid, child_cid = ('11111111-1111-4111-8111-111111111111', '33333333-3333-4333-8333-333333333333')
		(h_tdir / 'tk-h.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk-h', 'native_backend': str(h_root / 'be'), 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, cid, {'backend': str(root / 'be'), 'handoff_target_root': str(h_root), 'platform': 'antigravity', 'role': 'primary', 'turn_key': 'tk-old'})
		ActiveTurnPointer.write(h_tdir, cid, {'backend': str(h_root / 'be'), 'platform': 'antigravity', 'role': 'primary', 'turn_key': 'tk-h'})
		ActiveTurnPointer.write(tdir, child_cid, {'backend': str(root / 'be'), 'platform': 'antigravity', 'role': 'child'})
		res_h = IssueScopeContextResolver.resolve({'conversation_id': cid, 'env': {}, 'project_root': root})
		self.assertEqual((h_tdir, 'tk-h'), (res_h['turns_dir'], res_h['turn_key']))
		with patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			res_ch = IssueScopeContextResolver.resolve({'conversation_id': child_cid, 'env': {'ANTIGRAVITY_CONVERSATION_ID': child_cid}, 'project_root': root})
		self.assertEqual((h_tdir, 'tk-h'), (res_ch['turns_dir'], res_ch['turn_key']))
		(h_tdir / 'tk-h.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk-h', 'status': 'delivered'}), encoding='utf-8')
		self.assertEqual('', IssueScopeContextResolver.resolve({'conversation_id': cid, 'env': {}, 'project_root': root})['turn_key'])
		off = IssueScopeContextResolver.resolve({'consumable': [(bf, b'body\n')], 'env': {}, 'repo_slug': 'acme/uncloned'})
		self.assertTrue(None is off['code_repo'] and None is IssueScopeContextResolver.resolve({'env': {}})['turns_dir'])
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._TMP_ROOT / 'c4'
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(tdir / 'tk-st.json').write_text(json.dumps({'platform': 'codex', 'status': 'open'}), encoding='utf-8')
		TurnTelemetryRepository.sync_active_pointer(root, tdir, 'tk-st', '44444444-4444-4444-8444-444444444444', backend=root / 'plain', turn_id='plain-1')
		self.assertEqual('codex', ActiveTurnPointer.read(tdir, '44444444-4444-4444-8444-444444444444')['platform'])
		repo_root = Path(__file__).resolve().parents[2]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(repo_root, ['scripts/check_pre_invocation.py', 'scripts/Df/Harness/Hook/PreInvocationGate.py', 'scripts/Df/Harness/Gate/ActiveTurnPointer.py']))
	# 2026-12-30
	# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
	# https://github.com/dmitry-ai/harness/issues/1299
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-30
		# "Pre-seed SQLite fixtures and warm hook budget in T81":
		# https://github.com/dmitry-ai/harness/issues/1329
		root, tdir, be, be_leg, pcid, c1, c2 = self._SEEDS['t5']
		self.assertEqual({}, check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': c1, 'cwd': str(root)}, backend_override=be))
		p1 = ActiveTurnPointer.read(tdir, c1)
		self.assertEqual((pcid, 'arch-auditor', 'child'), (p1['parent_cid'], p1['agent'], p1['role']))
		self.assertEqual({}, check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': c2, 'cwd': str(root)}, backend_override=be_leg))
		p2 = ActiveTurnPointer.read(tdir, c2)
		self.assertEqual((pcid, 'child'), (p2['parent_cid'], p2['role']))
		self.assertNotIn('agent', p2)
	# 2026-12-30
	# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
	# https://github.com/dmitry-ai/harness/issues/1299
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-30
		# "Pre-seed SQLite fixtures and warm hook budget in T81":
		# https://github.com/dmitry-ai/harness/issues/1329
		root, tdir, db1, db2 = self._SEEDS['t6']
		self.assertEqual({}, check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': 'ses_Child1', 'cwd': str(root), 'dbPath': str(db1), 'platform': 'opencode'}))
		p1 = ActiveTurnPointer.read(tdir, 'ses_Child1')
		self.assertEqual(('ses_Parent1', 'freestyle-oracle', 'child'), (p1['parent_cid'], p1['agent'], p1['role']))
		self.assertEqual({}, check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': 'ses_Child2', 'cwd': str(root), 'dbPath': str(db2), 'platform': 'opencode'}))
		p2 = ActiveTurnPointer.read(tdir, 'ses_Child2')
		self.assertEqual(('ses_Parent2', 'child'), (p2['parent_cid'], p2['role']))
		self.assertNotIn('agent', p2)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(self._WT, ['scripts/check_pre_invocation.py', 'scripts/pre_invocation_oc_fast.py']))
	# 2027-01-02
	# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
	# https://github.com/dmitry-ai/harness/issues/1708
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._TMP_ROOT / 'c7_v3'
		tdir = root / 'ꘖ/Ⰿ/♕/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
		for prof in ('v3', 'v3_software', 'v3_upwork'):
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text(json.dumps({'fs_version': 3, 'profile': prof, 'version': 1}), encoding='utf-8')
			self.assertEqual(tdir, check_pre_invocation._fast_default_turns_dir(root))
		cid = '77777777-7777-4777-8777-777777777777'
		with patch.dict('os.environ', {'HARNESS_TEST_NO_FSYNC': '1'}):
			check_pre_invocation._fast_write_active_context(tdir, cid, {'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk7'})
		self.assertTrue((root / 'ꘖ/♺/active-turns' / f'{cid}.json').is_file())
		self.assertEqual(b'*\n', (root / 'ꘖ/♺/.gitignore').read_bytes())
		self.assertFalse((tdir / f'{cid}-active-context.json').exists())
		(root / 'ꘖ/Ⰿ/♕/paths.json').write_text(json.dumps({'fs_version': 3, 'paths': {'turns_dir': 'custom'}, 'version': 1}), encoding='utf-8')
		self.assertIsNone(check_pre_invocation._fast_default_turns_dir(root))
	# 2026-12-30
	# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
	# https://github.com/dmitry-ai/harness/issues/1299
	# @used-by :meth:`T81._seed_child_dbs()`
	@staticmethod
	def _seed_ag_db(be: Path, with_agent: bool, rows: list[tuple[str, str, str]]) -> None:
		be.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(be / 'conversation_summaries.db')
		try:
			cols = 'conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT' if with_agent else 'conversation_id TEXT, parent_conversation_id TEXT'
			conn.execute(f'CREATE TABLE conversation_summaries ({cols})')
			for cid, pcid, ag in rows:
				if with_agent:
					conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?)', (cid, pcid, ag))
				else:
					conn.execute('INSERT INTO conversation_summaries VALUES (?, ?)', (cid, pcid))
			conn.commit()
		finally:
			conn.close()
	# 2026-12-30
	# "Pre-seed SQLite fixtures and warm hook budget in T81":
	# https://github.com/dmitry-ai/harness/issues/1329
	# @used-by tests/81–100/81.py
	@classmethod
	def _seed_child_dbs(cls) -> dict[str, tuple]:
		r5, td5, _ = cls._seed_ws('c5')
		be, be_leg = (r5 / 'be', r5 / 'be_leg')
		pcid, c1, c2 = ('11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222', '33333333-3333-4333-8333-333333333333')
		cls._seed_ag_db(be, True, [(c1, pcid.upper(), 'Arch-Auditor')])
		cls._seed_ag_db(be_leg, False, [(c2, pcid, '')])
		r6, td6, _ = cls._seed_ws('c6')
		db1, db2 = (r6 / 'oc1/opencode.db', r6 / 'oc2/opencode.db')
		cls._seed_oc_db(db1, True, [('ses_Child1', 'ses_Parent1', 'Freestyle-Oracle')])
		cls._seed_oc_db(db2, False, [('ses_Child2', 'ses_Parent2', '')])
		return {'t2': cls._seed_ws('c2'), 't3': (cls._seed_ws('c3_a', slug='acme/one'), cls._seed_ws('c3_b', slug='acme/two')), 't5': (r5, td5, be, be_leg, pcid, c1, c2), 't6': (r6, td6, db1, db2)}
	# 2026-12-30
	# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
	# https://github.com/dmitry-ai/harness/issues/1299
	# @used-by :meth:`T81._seed_child_dbs()`
	@staticmethod
	def _seed_oc_db(db_p: Path, with_agent: bool, rows: list[tuple[str, str, str]]) -> None:
		db_p.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_p)
		try:
			cols = 'id TEXT, parent_id TEXT, agent TEXT' if with_agent else 'id TEXT, parent_id TEXT'
			conn.execute(f'CREATE TABLE session_v2 ({cols})')
			conn.execute('CREATE TABLE session_message (session_id TEXT, seq INT, type TEXT)')
			for sid, pid, ag in rows:
				if with_agent:
					conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?)', (sid, pid, ag))
				else:
					conn.execute('INSERT INTO session_v2 VALUES (?, ?)', (sid, pid))
			conn.commit()
		finally:
			conn.close()
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`T81._seed_child_dbs()`
	@classmethod
	def _seed_ws(cls, name: str, slug: str='acme/demo') -> tuple[Path, Path, Path]:
		root = cls._TMP_ROOT / name
		tdir, sc = (root / 'ꘖ/data/turns', root / 'ꘖ/data/scratch')
		tdir.mkdir(parents=True, exist_ok=True)
		sc.mkdir(parents=True, exist_ok=True)
		(root / '.git').mkdir(exist_ok=True)
		(root / '.git/config').write_text(f'[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
		bf = sc / 'body.md'
		bf.write_text('body\n', encoding='utf-8')
		return (root, tdir, bf)
# 2026-12-30
# "Pre-seed SQLite fixtures and warm hook budget in T81": https://github.com/dmitry-ai/harness/issues/1329
T81._SEEDS = T81._seed_child_dbs()
if '__main__' == __name__:
	unittest.main()
