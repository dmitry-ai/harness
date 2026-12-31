# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
# 2026-12-31
# "Persist worktree replay projections atomically with preimage rollback":
# https://github.com/dmitry-ai/harness/issues/1459
from Df.Harness.Config.AtomicWriter import AtomicWriter
from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.TestModuleRelocator import TestModuleRelocator
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Xref.Engine import Engine
import atexit
import importlib.util
import shutil
import tempfile
import unittest
# 2026-12-30
# "Implement atomic TestModuleRelocator replay across worktree landings":
# https://github.com/dmitry-ai/harness/issues/1394
class T181(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t181_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._TMP / 't1'
		old_rel = 'tests/161–180/180.py'
		(root / old_rel).parent.mkdir(parents=True, exist_ok=True)
		(root / old_rel).write_text('class T180:\n\tpass\n', encoding='utf-8')
		self.assertTrue(TestModuleRelocator.is_relocatable_test_rel(old_rel))
		self.assertFalse(TestModuleRelocator.is_relocatable_test_rel('scripts/a.py'))
		src = '\n'.join(('# @used-by :meth:`T180.t1()`', 'class T180:', '\tv = 42', '\tdef t1(self):', "\t\treturn (super(T180, self).__thisclass__.__name__, T180.v, 'tests/161–180/180.py', 'T180::t1')")) + '\n'
		res_set: set[int] = set()
		new_rel, new_src = TestModuleRelocator.relocate_in_tree(root, old_rel, src, reserved=res_set)
		self.assertEqual(('tests/181–200/181.py', {181}), (new_rel, res_set))
		mod = self._load_mod(root / new_rel, 't181_case1')
		self.assertEqual(('T181', 42, 'tests/181–200/181.py', 'T181::t1'), mod.T181().t1())
		self.assertIn(':meth:`T181.t1()`', new_src)
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		old_rel, new_rel = ('tests/161–180/180.py', 'tests/181–200/181.py')
		rmap = {old_rel: new_rel}
		c2_src = "class T180:\n\tdef t2(self):\n\t\treturn (T180.__name__, 'T180::t2')\n"
		mapped_rel, mapped_src = TestModuleRelocator.remap_path_and_content(old_rel, c2_src, rmap)
		self.assertEqual(new_rel, mapped_rel)
		self.assertTrue('class T181:' in mapped_src and 'T181.__name__' in mapped_src and 'T181::t2' in mapped_src)
		self.assertEqual(('scripts/x.py', 'x = 1\n'), TestModuleRelocator.remap_path_and_content('scripts/x.py', 'x = 1\n', rmap))
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._TMP / 't3'
		for rel in ('runtime.json', 'paths.json', 'scripts/harness.py'):
			(root / rel).parent.mkdir(parents=True, exist_ok=True)
			(root / rel).write_text('{}\n', encoding='utf-8')
		(root / 'rules').mkdir(exist_ok=True)
		add_out = 'deadbeef\n100644 ' + 'a' * 40 + ' 2\ttests/161–180/180.py\n100644 ' + 'b' * 40 + ' 3\ttests/161–180/180.py\n\nCONFLICT (add/add): Merge conflict in tests/161–180/180.py\n'
		proj_out = 'deadbeef\nCONFLICT (content): Merge conflict in platforms/codex/AGENTS.md\n'
		mix_out = f'{add_out}CONFLICT (content): Merge conflict in scripts/prod.py\n'
		xref_out = 'deadbeef\nCONFLICT (content): Merge conflict in scripts/x.py\n'
		mk = lambda out: (lambda _r, *a: SimpleNamespace(returncode=1 if 'merge-tree' == a[0] else 0, stderr='', stdout=out if 'merge-tree' == a[0] else ('mb1\n' if 'merge-base' == a[0] else '')))
		self.assertTrue(WorktreeDiffBaseSpecification(root, 'main', git_exec_fn=mk(add_out)).probe_merge_tree('task/a')[0])
		self.assertTrue(WorktreeDiffBaseSpecification(root, 'main', git_exec_fn=mk(proj_out)).probe_merge_tree('task/a')[0])
		with patch.object(BatchReplayEngine, 'is_xref_comment_only', return_value=True):
			self.assertTrue(WorktreeDiffBaseSpecification(root, 'main', git_exec_fn=mk(xref_out)).probe_merge_tree('task/a')[0])
		with patch.object(BatchReplayEngine, 'is_xref_comment_only', return_value=False):
			self.assertFalse(WorktreeDiffBaseSpecification(root, 'main', git_exec_fn=mk(mix_out)).probe_merge_tree('task/a')[0])
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._TMP / 't4'
		stg = root / 'stg'
		old_rel = 'tests/161–180/180.py'
		(stg / old_rel).parent.mkdir(parents=True, exist_ok=True)
		(stg / old_rel).write_text('class T180:\n\tpass\n', encoding='utf-8')
		calls: list[tuple[str, ...]] = []
		eng = BatchReplayEngine(root, git_exec_fn=lambda _r, *a: (calls.append(a) or SimpleNamespace(returncode=1 if 'cherry-pick' == a[0] else 0, stderr='conflict' if 'cherry-pick' == a[0] else '', stdout='')))
		raw_cls = b'A\x00tests/161\xe2\x80\x93180/180.py\x00M\x00tests/1\xe2\x80\x9320/16.py\x00'
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=raw_cls)), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}):
			sem, xref = eng.classify_files('mb', 'br')
		self.assertEqual(({'tests/1–20/16.py'}, set()), (sem, xref))
		blobs = {f'c1:{old_rel}': 'class T180:\n\tdef t1(self):\n\t\treturn 1\n', f'c2:{old_rel}': 'class T180:\n\tdef t1(self):\n\t\treturn 2\n'}
		d_seq = [SimpleNamespace(returncode=0, stdout=b'A\x00tests/161\xe2\x80\x93180/180.py\x00'), SimpleNamespace(returncode=0, stdout=b'M\x00tests/161\xe2\x80\x93180/180.py\x00')]
		g_fn = lambda _s, *a: b'https://github.com/o/r/issues/1\n' if 'show' == a[0] else (f'{old_rel}\n'.encode('utf-8') if 'diff' == a[0] and '--diff-filter=U' in a else (b'tests/181\xe2\x80\x93200/181.py\n' if 'diff' == a[0] and '--cached' in a else b''))
		item = {'branch': 'task/b1', 'commits': ['c1', 'c2'], 'xref_only': set()}
		with patch.object(RepoGate, 'run_read', side_effect=d_seq), patch.object(RepoGate, 'git', g_fn), patch.object(GitBatchBlobReader, 'read_batch_text', side_effect=lambda _r, sp: {k: blobs.get(k) for k in sp}), patch.object(Engine, 'sync_repo'):
			err, counts = eng.replay_worktrees(stg, [item], 'main')
		self.assertEqual((None, [2], {old_rel: 'tests/181–200/181.py'}), (err, counts, item.get('relocated_tests')))
		self.assertEqual(2, self._load_mod(stg / 'tests/181–200/181.py', 't181_case4').T181().t1())
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = self._TMP / 't5'
		root.mkdir(parents=True, exist_ok=True)
		calls: list[tuple[str, ...]] = []
		# @used-by :meth:`T181.t5()`
		def _git(_r, *a):
			calls.append(a)
			rc = 1 if ('rebase' == a[0] and '--abort' not in a) else 0
			out = 'orig123\n' if 'rev-parse' == a[0] else ('mb1\n' if 'merge-base' == a[0] else ('c1\n' if 'rev-list' == a[0] else ''))
			return SimpleNamespace(returncode=rc, stderr='conflict' if 1 == rc else '', stdout=out)
		with patch.object(BatchReplayEngine, 'classify_files', return_value=({'a.py'}, set())), patch.object(BatchReplayEngine, 'replay_worktrees', side_effect=RuntimeError('boom')):
			with self.assertRaises(RuntimeError):
				BatchReplayEngine(root, git_exec_fn=_git).replay_single_worktree_atomic(root, 'task/x', 'main')
		self.assertTrue(('reset', '--hard', 'orig123') in calls and ('clean', '-fd') in calls)
		calls.clear()
		plan = {'blocked_error': None, 'diff_info': {'executable_files': [], 'is_executable': False}, 'should_run_post_health': False, 'should_run_tests': False}
		with patch.object(BatchReplayEngine, 'replay_single_worktree_atomic', return_value=None) as m_fb, patch('agent_tools.python_integrity.verify_worktree_python_changes', return_value=[]), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]), patch.object(RepoGate, 'is_issue_tracked', return_value=False), patch('agent_tools.tdd.diff_executability.resolve_land_test_plan', return_value=plan), patch.object(DiffCohesionSpecification, 'check_worktree', return_value=None):
			err, _, _, _ = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=False, workers=1, no_tests_reason='r', git_exec_fn=_git).verify()
		self.assertTrue(None is err and 1 == m_fb.call_count and ('rebase', '--abort') in calls)
	# 2026-12-31
	# "Persist worktree replay projections atomically with preimage rollback":
	# https://github.com/dmitry-ai/harness/issues/1459
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._TMP / 't6'
		stg, old_rel = (root / 'stg', 'tests/161–180/180.py')
		(stg / old_rel).parent.mkdir(parents=True, exist_ok=True)
		(stg / old_rel).write_text('class T180:\n\tpass\n', encoding='utf-8')
		seen, orig_init = ([], AtomicWriter.__init__)
		# @used-by :meth:`T181.t6()`
		def _spy(inst: AtomicWriter, path: str | Path, data: bytes, *, mode: str='replace') -> None:
			seen.append((Path(path), data))
			orig_init(inst, path, data, mode=mode)
		eng = BatchReplayEngine(root, git_exec_fn=lambda _r, *a: SimpleNamespace(returncode=1 if 'cherry-pick' == a[0] else 0, stderr='conflict' if 'cherry-pick' == a[0] else '', stdout=''))
		blobs = {f'c1:{old_rel}': 'class T180:\r\n\tdef t1(self):\r\n\t\treturn 1\r\n', f'c2:{old_rel}': 'class T180:\r\n\tdef t1(self):\r\n\t\treturn 2\r\n'}
		d_seq = [SimpleNamespace(returncode=0, stdout=b'A\x00tests/161\xe2\x80\x93180/180.py\x00'), SimpleNamespace(returncode=0, stdout=b'M\x00tests/161\xe2\x80\x93180/180.py\x00')]
		g_fn = lambda _s, *a: b'https://github.com/o/r/issues/1\n' if 'show' == a[0] else (f'{old_rel}\n'.encode('utf-8') if 'diff' == a[0] and '--diff-filter=U' in a else (b'tests/181\xe2\x80\x93200/181.py\n' if 'diff' == a[0] and '--cached' in a else b''))
		with patch.object(AtomicWriter, '__init__', autospec=True, side_effect=_spy), patch.object(RepoGate, 'run_read', side_effect=d_seq), patch.object(RepoGate, 'git', g_fn), patch.object(GitBatchBlobReader, 'read_batch_text', side_effect=lambda _r, sp: {k: blobs.get(k) for k in sp}), patch.object(Engine, 'sync_repo'):
			err, counts = eng.replay_worktrees(stg, [{'branch': 'task/b1', 'commits': ['c1', 'c2'], 'xref_only': set()}], 'main')
		self.assertTrue(None is err and [2] == counts and 2 == len(seen) and all((b'\r' not in raw and p == stg / 'tests/181–200/181.py' for p, raw in seen)))
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`T181.t1()`
	# @used-by :meth:`T181.t4()`
	@staticmethod
	def _load_mod(path: Path, name: str):
		spec = importlib.util.spec_from_file_location(name, path)
		assert None is not spec and None is not spec.loader
		mod = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(mod)
		return mod
