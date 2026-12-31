# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2026-12-31
# "Persist worktree replay projections atomically with preimage rollback":
# https://github.com/dmitry-ai/harness/issues/1459
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Config.SharedNativeWorktreeSyncer import SharedNativeWorktreeSyncer
from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Xref.Engine import Engine
from Df.Harness.lib.native_links import RETIRED_GENERATED_ROLE_FILES
import atexit
import shutil
import tempfile
import unittest
# 2026-12-30
# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
# https://github.com/dmitry-ai/harness/issues/1393
class T180(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t180_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		wt = T180._seed_harness_wt(self._TMP / 't1')
		plain = self._TMP / 't1_plain'
		plain.mkdir(parents=True, exist_ok=True)
		(wt / 'agents/af-worker.md').write_text('<!-- https://github.com/dmitry-ai/harness/issues/217 -->\n', encoding='utf-8')
		fake_out = {wt / 'platforms/codex/AGENTS.md': '# synced\n', wt / 'agents/upwork-aa.md': '# aa\n'}
		with patch('Df.Harness.Config.SharedNativeWorktreeSyncer.dfh_shared_native_outputs', return_value=fake_out):
			self.assertTrue(SharedNativeWorktreeSyncer.is_harness_code_repo(wt) and (not SharedNativeWorktreeSyncer.is_harness_code_repo(plain)))
			self.assertTrue(SharedNativeWorktreeSyncer.is_managed_projection_rel('platforms/codex/AGENTS.md', wt))
			self.assertTrue(SharedNativeWorktreeSyncer.is_managed_projection_rel(RETIRED_GENERATED_ROLE_FILES[0], wt))
			self.assertFalse(SharedNativeWorktreeSyncer.is_managed_projection_rel('agents/worker.md', wt))
			self.assertTrue(SharedNativeWorktreeSyncer.affects_shared_projections(('rules/00-scope.md',)) and (not SharedNativeWorktreeSyncer.affects_shared_projections(('scripts/foo.py',))))
			chk0 = SharedNativeWorktreeSyncer.check(wt)
			res = SharedNativeWorktreeSyncer.sync(wt)
			chk1 = SharedNativeWorktreeSyncer.check(wt)
		self.assertTrue((not chk0['valid']) and 'platforms/codex/AGENTS.md' in chk0['drifted'] and 'agents/af-worker.md' in chk0['retired'])
		self.assertTrue(res['changed'] and chk1['valid'] and (not (wt / 'agents/af-worker.md').exists()) and '# synced\n' == (wt / 'platforms/codex/AGENTS.md').read_text(encoding='utf-8'))
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		wt = T180._seed_harness_wt(self._TMP / 't2')
		calls: list[tuple[str, ...]] = []
		fake_out = {wt / 'platforms/codex/AGENTS.md': '# fresh\n'}
		git_ok = lambda _r, *a: (calls.append(a) or SimpleNamespace(returncode=0, stderr='', stdout=''))
		# @used-by :meth:`T180.t2()`
		def _rev_diff(_self, *a):
			return b'M platforms/codex/AGENTS.md\n' if 'status' == a[0] else (b'2' * 40 if 'HEAD' == a[1] else b'1' * 40)
		with patch('Df.Harness.Config.SharedNativeWorktreeSyncer.dfh_shared_native_outputs', return_value=fake_out), patch.object(RepoGate, 'git', _rev_diff):
			err_ok = SharedNativeWorktreeSyncer.sync_and_amend(wt, 'main', git_exec_fn=git_ok)
			err_clean = SharedNativeWorktreeSyncer.sync_and_amend(wt, 'main', git_exec_fn=git_ok)
		self.assertTrue(None is err_ok and None is err_clean and ('commit', '--amend', '--no-edit', '--no-verify') in calls)
		(wt / 'platforms/codex/AGENTS.md').write_text('# stale\n', encoding='utf-8')
		with patch('Df.Harness.Config.SharedNativeWorktreeSyncer.dfh_shared_native_outputs', return_value=fake_out), patch.object(RepoGate, 'git', lambda _s, *a: b'M x\n' if 'status' == a[0] else b'1' * 40):
			err_same = SharedNativeWorktreeSyncer.sync_and_amend(wt, 'main', git_exec_fn=git_ok)
		self.assertTrue(None is not err_same and 'Refusing to amend' in err_same)
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		wt = T180._seed_harness_wt(self._TMP / 't3')
		stg, synced = (self._TMP / 't3_stg', [])
		eng = BatchReplayEngine(wt, git_exec_fn=lambda _r, *a: SimpleNamespace(returncode=0, stderr='', stdout=''))
		diff_raw = b'M\x00rules/00-scope.md\x00M\x00platforms/codex/AGENTS.md\x00'
		bmap = {'m:rules/00-scope.md': 'a\n', 'br:rules/00-scope.md': 'b\n', 'm:platforms/codex/AGENTS.md': 'x\n', 'br:platforms/codex/AGENTS.md': 'y\n'}
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=diff_raw)), patch.object(GitBatchBlobReader, 'read_batch_text', return_value=bmap), patch.object(SharedNativeWorktreeSyncer, 'is_managed_projection_rel', side_effect=lambda rel, *_a, **_k: 'platforms/codex/AGENTS.md' == rel):
			sem, skip = eng.classify_files('m', 'br')
		self.assertEqual(({'rules/00-scope.md'}, {'platforms/codex/AGENTS.md'}), (sem, skip))
		# @used-by :meth:`T180.t3()`
		def _git(_s, *a):
			return b'https://github.com/dmitry-ai/harness/issues/1\n' if 'show' == a[0] else (b'rules/00-scope.md\n' if 'diff' == a[0] and '--cached' in a else b'')
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=diff_raw)), patch.object(RepoGate, 'git', _git), patch.object(Engine, 'sync_repo'), patch.object(SharedNativeWorktreeSyncer, 'sync_if_relevant', side_effect=lambda p, b, **_k: (synced.append((p, b)) or None)):
			err, counts = eng.replay_worktrees(stg, [{'branch': 'task/b1', 'commits': ['c1'], 'xref_only': {'platforms/codex/AGENTS.md'}}], 'main')
		self.assertTrue(None is err and [1] == counts and [(stg, 'main')] == synced)
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		wt = T180._seed_harness_wt(self._TMP / 't4')
		seen: list[tuple[Path, str]] = []
		git_ok = lambda _r, *a: SimpleNamespace(returncode=0, stderr='', stdout='')
		ver = WorktreeRebaseVerifier(wt, wt, 'task/x', 'main', run_tests=False, workers=1, git_exec_fn=git_ok)
		with patch.object(WorktreeDiffBaseSpecification, 'resolve', return_value='main'), patch.object(SharedNativeWorktreeSyncer, 'sync_if_relevant', side_effect=lambda p, b, **_k: (seen.append((p, b)) or 'projection sync boom')):
			err, runs, _, _ = ver.verify()
		self.assertTrue(None is not err and 'shared_native_sync' == err['stage'] and 0 == runs and [(wt, 'main')] == seen)
	# 2026-12-31
	# "Persist worktree replay projections atomically with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1459
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		wt = T180._seed_harness_wt(self._TMP / 't5')
		old_ag, ret_f = (wt / 'agents/existing.md', wt / 'agents/af-worker.md')
		old_ag.write_bytes(b'# old\n')
		ret_f.write_bytes(b'# retired\n')
		fake_out = {old_ag: '# new\n', wt / 'nested/new/a.md': '# created\n', wt / 'nested/new/upwork-aa.md': '# boom\n'}
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T180.t5()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			p = Path(path)
			seen.append(p)
			if 'upwork-aa.md' == p.name:
				raise OSError('disk full')
			orig_init(inst, path, data, mode=mode)
		with patch('Df.Harness.Config.SharedNativeWorktreeSyncer.dfh_shared_native_outputs', return_value=fake_out), patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy):
			with self.assertRaises(OSError):
				SharedNativeWorktreeSyncer.sync(wt)
		self.assertTrue(old_ag in seen and b'# old\n' == old_ag.read_bytes() and b'# retired\n' == ret_f.read_bytes() and (not (wt / 'nested').exists()))
	# 2026-12-31
	# "Persist worktree replay projections atomically with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1459
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		wt = T180._seed_harness_wt(self._TMP / 't6')
		old_ag = wt / 'platforms/codex/AGENTS.md'
		r1, r2 = (wt / RETIRED_GENERATED_ROLE_FILES[0], wt / RETIRED_GENERATED_ROLE_FILES[1])
		old_ag.write_bytes(b'# v1\n')
		for fp, data in ((r1, b'ret1'), (r2, b'ret2')):
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_bytes(data)
		orig_unlink = Path.unlink
		# @used-by :meth:`T180.t6()`
		def _boom_unlink(self_p: Path, missing_ok: bool=False) -> None:
			if self_p == r2:
				raise OSError('unlink boom')
			orig_unlink(self_p, missing_ok=missing_ok)
		with patch('Df.Harness.Config.SharedNativeWorktreeSyncer.dfh_shared_native_outputs', return_value={old_ag: '# v2\n'}), patch.object(Path, 'unlink', autospec=True, side_effect=_boom_unlink):
			with self.assertRaises(OSError):
				SharedNativeWorktreeSyncer.sync(wt)
		self.assertEqual((b'# v1\n', b'ret1', b'ret2'), (old_ag.read_bytes(), r1.read_bytes(), r2.read_bytes()))
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`T180.t1()`
	# @used-by :meth:`T180.t2()`
	# @used-by :meth:`T180.t3()`
	# @used-by :meth:`T180.t4()`
	# @used-by :meth:`T180.t5()`
	# @used-by :meth:`T180.t6()`
	@staticmethod
	def _seed_harness_wt(base: Path) -> Path:
		for d in ('agents', 'platforms/codex', 'rules', 'scripts'):
			(base / d).mkdir(parents=True, exist_ok=True)
		(base / 'runtime.json').write_text('{"version": 2}\n', encoding='utf-8')
		(base / 'paths.json').write_text('{"version": 1}\n', encoding='utf-8')
		(base / 'scripts/harness.py').write_text('# stub\n', encoding='utf-8')
		(base / 'agents/worker.md').write_text('# worker\n', encoding='utf-8')
		return base
if '__main__' == __name__:
	unittest.main()