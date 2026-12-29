# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RepoTouchLedger import RepoTouchLedger
from Df.Harness.Gate.WorktreeIsolationGate import WorktreeIsolationGate
from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.lib import hook_budget_ops, path_resolve
from agent_tools import runtime_snapshot, worktree_flow
import json
import tempfile
import unittest
# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
class T53(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_EMPTY_REG = SimpleNamespace(expand=lambda _v: '')
	_WARM = (RepoOwnerResolver.resolve_repo_owner(_WT, allow_registry_scan=False), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), path_resolve.dfh_load_registry(), runtime_snapshot.is_harness_code_repo, worktree_flow.is_linked_worktree, tuple((__import__(m, fromlist=['*']) for m in ('Df.Harness.Config.AtomicWriter', 'Df.Harness.Gate.HookWorkspaceLocator', 'Df.Harness.Issue.TurnScopeResolver', 'Df.Harness.lib.storage'))))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws, ext = (base / 'harness', base / 'server')
			tdir = ws / '\ua616/data/turns'
			(ext / '.git').mkdir(parents=True)
			(ext / 'vhost.conf').write_text('DocumentRoot /\n', encoding='utf-8')
			for idx in range(1, 4):
				self._write_turn(tdir, f't{idx}', {'conversation_id': f'c{idx}', 'project_root': str(ws)})
			self._write_turn(tdir, 't4', {'conversation_id': 'c4'})
			with patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				self.assertIsNone(WorktreeIsolationGate().check('edit_file', {'Path': str(ext / 'vhost.conf')}, {'cwd': str(ws)}))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws, ext = (base / 'harness', base / 'app-repo')
			tdir = ws / '\ua616/data/turns'
			(ext / '.git').mkdir(parents=True)
			(ext / 'app.py').write_text('x = 1\n', encoding='utf-8')
			self._write_turn(tdir, 't1', {'conversation_id': 'c1', 'project_root': str(ws)})
			self._write_turn(tdir, 't2', {'conversation_id': 'c2', 'project_root': str(ws)})
			for cid, tk in (('c1', 't1'), ('c2', 't2')):
				with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value={'session_id': cid, 'turn_key': tk, 'turns_dir': tdir}):
					RepoTouchLedger.record_allowed_write('edit_file', {'Path': str(ext / 'app.py')}, {'conversationId': cid, 'cwd': str(ws)}, {'decision': 'allow'})
			with patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				err = WorktreeIsolationGate().check('edit_file', {'Path': str(ext / 'app.py')}, {'cwd': str(ws)})
			self.assertIsNotNone(err)
			self.assertIn('2 concurrent open turns', str(err))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			srv, tdir = self._seed_server(Path(td).resolve())
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value={'session_id': 'c1', 'turn_key': 't1', 'turns_dir': tdir}):
				RepoTouchLedger.record_allowed_write('edit_file', {'Path': str(srv / 'apache/conf/sites/other.conf')}, {'sessionId': 'c1', 'cwd': str(srv)}, {'decision': 'allow'})
			gate = WorktreeIsolationGate()
			with patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=self._EMPTY_REG), patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				self.assertIsNone(gate.check('edit_file', {'Path': str(srv / 'apache/conf/sites/12190-m-latest.conf')}, {'cwd': str(srv)}))
				self.assertIsNone(gate.check('edit_file', {'Path': str(srv / 'nginx/conf/sites/2190-m-latest.conf')}, {'cwd': str(srv)}))
				self.assertIsNotNone(gate.check('edit_file', {'Path': str(srv / 'apache/conf/sites/other.conf')}, {'cwd': str(srv)}))
				self.assertIsNotNone(gate.check('edit_file', {'Path': str(srv / 'cfg/httpd.conf')}, {'cwd': str(srv)}))
				self.assertIsNone(gate.check('edit_file', {'Path': str(srv / 'apache/conf/sites/other.conf')}, {'cwd': str(srv), 'sessionId': 'c1'}))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			porc = b' M apache/conf/sites/12247-other.conf\x00?? scratch/untracked.txt\x00'
			diff_disjoint = SimpleNamespace(returncode=0, stdout=b'apache/conf/sites/12190-m-latest.conf\x00')
			diff_overlap = SimpleNamespace(returncode=0, stdout=b'apache/conf/sites/12247-other.conf\x00')
			with patch.object(RepoGate, 'git', return_value=porc), patch.object(RepoGate, 'run_read', return_value=diff_disjoint):
				self.assertEqual([], DirtyMainChecker(repo, 'task/w1').find_blocking())
			with patch.object(RepoGate, 'git', return_value=porc), patch.object(RepoGate, 'run_read', return_value=diff_overlap):
				self.assertEqual(['apache/conf/sites/12247-other.conf'], DirtyMainChecker(repo, 'task/w1').find_blocking())
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			gdir = repo / '.git'
			gdir.mkdir()
			diff_other = SimpleNamespace(returncode=0, stdout=b'other.py\x00')
			with patch.object(RepoGate, 'git', return_value=b'UU conflict.conf\x00 M clean_other.conf\x00'), patch.object(RepoGate, 'run_read', return_value=diff_other):
				self.assertEqual(['conflict.conf'], DirtyMainChecker(repo, 'task/w1').find_blocking())
			for marker in ('MERGE_HEAD', 'REBASE_HEAD'):
				mp = gdir / marker
				mp.write_text('abc\n', encoding='utf-8')
				with patch.object(RepoGate, 'git', return_value=b''), patch.object(RepoGate, 'run_read', return_value=diff_other):
					hit = DirtyMainChecker(repo, 'task/w1').find_blocking()
				mp.unlink()
				self.assertTrue(any((marker in x for x in hit)), marker)
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			srv, tdir = (base / 'custom-srv', base / 'custom-srv/\ua616/data/turns')
			(srv / '.git').mkdir(parents=True)
			site_f = srv / 'custom-sites/12190.conf'
			site_f.parent.mkdir(parents=True)
			site_f.write_text('Listen 12190\n', encoding='utf-8')
			self._write_turn(tdir, 't1', {'conversation_id': 'c1', 'project_root': str(srv)})
			self._write_turn(tdir, 't2', {'conversation_id': 'c2', 'project_root': str(srv)})
			fake_reg = SimpleNamespace(expand=lambda v: str(srv / 'custom-sites') if '${APACHE_SITES_DIR}' == v else '')
			with patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=fake_reg), patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				self.assertIsNone(WorktreeIsolationGate().check('edit_file', {'Path': str(site_f)}, {'cwd': str(srv), 'conversationId': 'c2'}))
			with patch.object(PreToolRegistry, 'discover', return_value=[]), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value={'session_id': 'c2', 'turn_key': 't2', 'turns_dir': tdir}):
				PreToolRegistry().run('edit_file', {'Path': str(site_f)}, {'conversationId': 'c2', 'cwd': str(srv)}, record_stall=False)
			self.assertIn('custom-sites/12190.conf', RepoTouchLedger.read_turn_repos(tdir, 't2').get(srv.as_posix().casefold(), ()))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			real_gdir = repo / 'actual-git'
			real_gdir.mkdir()
			(repo / '.git').write_text(f'gitdir: {real_gdir.as_posix()}\n', encoding='utf-8')
			porc = b' M a.conf\x00 M b.conf\x00'
			seen_cmds: list[list[str]] = []
			with patch.object(RepoGate, 'git', return_value=porc), patch.object(RepoGate, 'run_read', side_effect=lambda cmd, **k: (seen_cmds.append(list(cmd)) or SimpleNamespace(returncode=0, stdout=b'c.conf\x00'))):
				self.assertEqual([], DirtyMainChecker(repo, 'task/w1').find_blocking())
			self.assertIn('--no-renames', seen_cmds[0])
			with patch.object(RepoGate, 'git', return_value=porc), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=128, stdout=b'')):
				self.assertEqual(['a.conf', 'b.conf'], DirtyMainChecker(repo, 'task/w1').find_blocking())
			with patch.object(RepoGate, 'git', return_value=porc):
				self.assertEqual(['a.conf', 'b.conf'], DirtyMainChecker(repo, ()).find_blocking())
			(real_gdir / 'MERGE_HEAD').write_text('abc\n', encoding='utf-8')
			with patch.object(RepoGate, 'git', return_value=b''):
				self.assertEqual(['.git/MERGE_HEAD'], DirtyMainChecker(repo, 'task/w1').find_blocking())
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws, (srv, _) = (base / 'harness', self._seed_server(base))
			tdir = ws / '\ua616/data/turns'
			f_a, f_b, f_meta = (srv / 'apache/conf/sites/other.conf', srv / 'apache/conf/sites/12190-m-latest.conf', srv / '\ua616/note.txt')
			f_meta.write_text('x\n', encoding='utf-8')
			self._write_turn(tdir, 't1a', {'conversation_id': 'C1', 'project_root': str(ws)})
			self._write_turn(tdir, 't1b', {'conversation_id': 'c1', 'project_root': str(ws)})
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value={'session_id': 'c1', 'turn_key': 't1a', 'turns_dir': tdir}):
				RepoTouchLedger.record_allowed_write('edit_file', {'Path': str(f_a)}, {'conversation_id': 'c1', 'cwd': str(ws)}, {'decision': 'allow'})
				RepoTouchLedger.record_allowed_write('edit_file', {'Path': str(f_meta)}, {'conversation_id': 'c1', 'cwd': str(ws)}, {'decision': 'allow'})
			self.assertEqual(('apache/conf/sites/other.conf',), RepoTouchLedger.read_turn_repos(tdir, 't1a').get(srv.as_posix().casefold()))
			gate = WorktreeIsolationGate()
			with patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=self._EMPTY_REG), patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				self.assertIsNotNone(gate.check('edit_file', {'Path': str(f_a)}, {'conversationId': 'c2', 'cwd': str(ws)}))
				self.assertIsNone(gate.check('edit_file', {'Path': str(f_b)}, {'conversationId': 'c2', 'cwd': str(ws)}))
				self.assertIsNone(gate.check('edit_file', {'Path': str(f_a)}, {'conversationId': 'c1', 'cwd': str(ws)}))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			srv, tdir = (base / 'global-srv', base / 'global-srv/\ua616/data/turns')
			(srv / '.git').mkdir(parents=True)
			site = srv / 'apache/conf/sites/12190.conf'
			site.parent.mkdir(parents=True)
			site.write_text('Listen 12190\n', encoding='utf-8')
			self._write_turn(tdir, 't1', {'conversation_id': 'p1', 'project_root': str(srv)})
			self._write_turn(tdir, 't2', {'conversation_id': 'p2', 'project_root': str(srv)})
			reg = SimpleNamespace(expand=lambda v: str(srv) if '${SERVER_ROOT}' == v else '')
			with patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=reg), patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				self.assertIsNone(WorktreeIsolationGate().check('edit_file', {'Path': str(site)}, {'conversationId': 'p2', 'cwd': str(srv)}))
			bind = {'session_id': 'p1', 'turn_key': 't1', 'turns_dir': tdir}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=[None, bind]), patch.object(HookWorkspaceLocator, 'resolve_payload_workspace', return_value=('child-1', srv, None, (srv, tdir))), patch.object(HookWorkspaceLocator, 'active_backend', return_value=None), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value='p1'):
				RepoTouchLedger.record_allowed_write('edit_file', {'Path': str(site)}, {'conversationId': 'child-1', 'cwd': str(srv)}, {'decision': 'allow'})
			self.assertIn('apache/conf/sites/12190.conf', RepoTouchLedger.read_turn_repos(tdir, 't1').get(srv.as_posix().casefold(), ()))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`T53.t3()`
	# @used-by :meth:`T53.t9()`
	@classmethod
	def _seed_server(cls, base: Path) -> tuple[Path, Path]:
		srv, tdir = (base / 'srv', base / 'srv/\ua616/data/turns')
		(srv / '.git').mkdir(parents=True)
		(srv / '\ua616').mkdir(parents=True)
		(srv / '\ua616/paths.json').write_text(json.dumps({'profile': 'server', 'version': 1}), encoding='utf-8')
		cls._write_turn(tdir, 't1', {'conversation_id': 'c1', 'project_root': str(srv)})
		cls._write_turn(tdir, 't2', {'conversation_id': 'c2', 'project_root': str(srv)})
		for rel in ('apache/conf/sites/12190-m-latest.conf', 'apache/conf/sites/other.conf', 'nginx/conf/sites/2190-m-latest.conf', 'cfg/httpd.conf'):
			p = srv / rel
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_text('# conf\n', encoding='utf-8')
		return (srv, tdir)
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`T53._seed_server()`
	# @used-by :meth:`T53.t1()`
	# @used-by :meth:`T53.t10()`
	# @used-by :meth:`T53.t2()`
	# @used-by :meth:`T53.t7()`
	# @used-by :meth:`T53.t9()`
	@staticmethod
	def _write_turn(tdir: Path, name: str, payload: dict) -> None:
		tdir.mkdir(parents=True, exist_ok=True)
		now = (datetime.now(timezone.utc) - timedelta(seconds=30)).isoformat()
		doc = {'key': name, 'status': 'open', 'updated_at': now, **payload}
		(tdir / f'{name}.json').write_text(json.dumps(doc), encoding='utf-8')