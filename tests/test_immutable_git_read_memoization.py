# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.__dict__['path']:
	sys.__dict__['path'].insert(0, str(SCRIPTS))
_URL_RE = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+')
# @used-by :func:`_init_repo()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_01_df_git_read_text_memoizes_commit_reads_and_invalidates_on_head_advance()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_02_mutable_index_working_tree_branch_and_override_reads_never_cache()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_04_shallow_boundary_digest_and_verified_ancestor_negative_caching()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_05_custom_log_format_and_tree_header_isolation()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_01_df_git_read_text_memoizes_commit_reads_and_invalidates_on_head_advance()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_02_mutable_index_working_tree_branch_and_override_reads_never_cache()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_03_read_cache_shares_immutable_head_log_across_instances_and_keeps_dirty_extrinsic()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_04_shallow_boundary_digest_and_verified_ancestor_negative_caching()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_05_custom_log_format_and_tree_header_isolation()`
def _init_repo(base: Path) -> tuple[Path, str]:
	repo = base / 'repo'
	repo.mkdir(parents=True, exist_ok=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 't@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	(repo / 'app.py').write_text('VAL = 1\n', encoding='utf-8')
	_git(repo, 'add', 'app.py')
	_git(repo, 'commit', '--no-verify', '-m', 'https://github.com/acme/demo/issues/1')
	return (repo, _git(repo, 'rev-parse', 'HEAD'))
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_01_df_git_read_text_memoizes_commit_reads_and_invalidates_on_head_advance()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_02_mutable_index_working_tree_branch_and_override_reads_never_cache()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_03_read_cache_shares_immutable_head_log_across_instances_and_keeps_dirty_extrinsic()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_04_shallow_boundary_digest_and_verified_ancestor_negative_caching()`
# @used-by :meth:`ImmutableGitReadMemoizationTests.test_05_custom_log_format_and_tree_header_isolation()`
def _popen_git_spy(log_out: list[tuple[str, ...]]):
	real_popen = subprocess.Popen
	# @used-by :func:`_popen_git_spy()`
	def _wrapped(cmd, *args, **kwargs):
		if isinstance(cmd, (list, tuple)) and cmd and 'git' == Path(str(cmd[0])).stem.lower():
			log_out.append(tuple((str(x) for x in cmd)))
		return real_popen(cmd, *args, **kwargs)
	return _wrapped
# @used-by :mod:`unittest`
class ImmutableGitReadMemoizationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_df_git_read_text_memoizes_commit_reads_and_invalidates_on_head_advance(self) -> None:
		from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
		from Df.Core.lib.git import df_git_read_text
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, c1 = _init_repo(base)
			clone_repo = base / 'clone_repo'
			shutil.copytree(repo, clone_repo)
			ImmutableGitReadCache.clear()
			spawns: list[tuple[str, ...]] = []
			with patch.object(subprocess, 'Popen', side_effect=_popen_git_spy(spawns)):
				for target in (repo, repo, clone_repo):
					self.assertEqual('VAL = 1\n', df_git_read_text(target, 'show', 'HEAD:app.py'))
				self.assertEqual(1, len(spawns))
				for target in (repo, repo, clone_repo):
					out = df_git_read_text(target, 'log', '-n', '1', '--format=%H%x00%B', '--', ':(literal)app.py')
					self.assertIn(c1, out or '')
				self.assertEqual(2, len(spawns))
				for target in (repo, repo, clone_repo):
					self.assertIsNone(df_git_read_text(target, 'show', f'{c1}^:app.py'))
				self.assertEqual(3, len(spawns))
			(repo / 'app.py').write_text('VAL = 2\n', encoding='utf-8')
			_git(repo, 'add', 'app.py')
			_git(repo, 'commit', '--no-verify', '-m', 'https://github.com/acme/demo/issues/2')
			self.assertEqual('VAL = 2\n', df_git_read_text(repo, 'show', 'HEAD:app.py'))
			self.assertEqual('VAL = 1\n', df_git_read_text(repo, 'show', f'{c1}:app.py'))
	# @used-by :mod:`unittest`
	def test_02_mutable_index_working_tree_branch_and_override_reads_never_cache(self) -> None:
		from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
		from Df.Core.lib.git import df_git_read_text
		with tempfile.TemporaryDirectory() as td:
			repo, _ = _init_repo(Path(td).resolve())
			ImmutableGitReadCache.clear()
			self.assertEqual('VAL = 1\n', df_git_read_text(repo, 'show', ':app.py'))
			(repo / 'app.py').write_text('VAL = 99\n', encoding='utf-8')
			_git(repo, 'add', 'app.py')
			self.assertEqual('VAL = 99\n', df_git_read_text(repo, 'show', ':app.py'))
			self.assertEqual('VAL = 1\n', df_git_read_text(repo, 'show', 'HEAD:app.py'))
			spawns: list[tuple[str, ...]] = []
			with patch.object(subprocess, 'Popen', side_effect=_popen_git_spy(spawns)):
				df_git_read_text(repo, 'status', '--porcelain')
				df_git_read_text(repo, 'status', '--porcelain')
				df_git_read_text(repo, 'show', 'main:app.py')
				df_git_read_text(repo, 'show', 'main:app.py')
				df_git_read_text(repo, 'log', '-n', '1', '--format=%H%d')
				df_git_read_text(repo, 'log', '-n', '1', '--format=%H%d')
			self.assertEqual(6, len(spawns))
			grafts = repo / '.git/info/grafts'
			grafts.parent.mkdir(parents=True, exist_ok=True)
			grafts.write_text('', encoding='utf-8')
			g_spawns: list[tuple[str, ...]] = []
			with patch.object(subprocess, 'Popen', side_effect=_popen_git_spy(g_spawns)):
				df_git_read_text(repo, 'show', 'HEAD:app.py')
				df_git_read_text(repo, 'show', 'HEAD:app.py')
			self.assertEqual(2, len(g_spawns))
	# @used-by :mod:`unittest`
	def test_03_read_cache_shares_immutable_head_log_across_instances_and_keeps_dirty_extrinsic(self) -> None:
		from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
		from Df.Harness.Issue.ReadCache import ReadCache
		with tempfile.TemporaryDirectory() as td:
			repo, c1 = _init_repo(Path(td).resolve())
			ImmutableGitReadCache.clear()
			spawns: list[tuple[str, ...]] = []
			u1 = 'https://github.com/acme/demo/issues/1'
			with patch.object(subprocess, 'Popen', side_effect=_popen_git_spy(spawns)):
				rc1, rc2, rc3 = (ReadCache(), ReadCache(), ReadCache())
				self.assertEqual(c1, rc1.find_commit_for_issue(repo, u1, _URL_RE.findall))
				self.assertEqual([u1], rc2.latest_commit_urls_for_files(repo, ['app.py'], lambda txt: [m.lower() for m in _URL_RE.findall(txt)]))
				self.assertEqual(c1, rc3.find_commit_for_issue(repo, u1, _URL_RE.findall))
				log_spawns = [cmd for cmd in spawns if 'log' in cmd]
				self.assertEqual(1, len(log_spawns), spawns)
				self.assertEqual([], rc1.dirty_paths(repo))
				(repo / 'app.py').write_text('VAL = 7\n', encoding='utf-8')
				self.assertEqual(['app.py'], rc2.dirty_paths(repo))
	# @used-by :mod:`unittest`
	def test_04_shallow_boundary_digest_and_verified_ancestor_negative_caching(self) -> None:
		from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
		from Df.Core.lib.git import df_git_read_text
		from Df.Harness.Issue.ReadCache import ReadCache
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, c1 = _init_repo(base)
			fake_sha = 'deadbeef' * 5
			(repo / 'app.py').write_text('VAL = 2\n', encoding='utf-8')
			_git(repo, 'add', 'app.py')
			_git(repo, 'commit', '--no-verify', '-m', f'https://github.com/acme/demo/issues/2 reverts {fake_sha}')
			c2 = _git(repo, 'rev-parse', 'HEAD')
			sh1, sh2 = (base / 'sh1', base / 'sh2')
			shutil.copytree(repo, sh1)
			shutil.copytree(repo, sh2)
			(sh1 / '.git/shallow').write_text(f'{c2}\n', encoding='utf-8')
			(sh2 / '.git/shallow').write_text(f'{c1}\n', encoding='utf-8')
			ImmutableGitReadCache.clear()
			self.assertIsNone(df_git_read_text(sh1, 'show', 'HEAD^:app.py'))
			self.assertEqual('VAL = 1\n', df_git_read_text(sh2, 'show', 'HEAD^:app.py'))
			rc = ReadCache()
			self.assertEqual(c2, rc.find_commit_for_issue(repo, 'https://github.com/acme/demo/issues/2', _URL_RE.findall))
			self.assertIn(c1, ImmutableGitReadCache._KNOWN_ANCESTORS.get((c2, ''), set()))
			self.assertNotIn(fake_sha, ImmutableGitReadCache._KNOWN_ANCESTORS.get((c2, ''), set()))
			spawns: list[tuple[str, ...]] = []
			with patch.object(subprocess, 'Popen', side_effect=_popen_git_spy(spawns)):
				self.assertIsNone(df_git_read_text(repo, 'show', f'{fake_sha}:app.py'))
				self.assertIsNone(df_git_read_text(repo, 'show', f'{fake_sha}:app.py'))
			self.assertEqual(2, len(spawns))
	# @used-by :mod:`unittest`
	def test_05_custom_log_format_and_tree_header_isolation(self) -> None:
		from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
		from Df.Core.lib.git import df_git_read_text
		with tempfile.TemporaryDirectory() as td:
			repo, _ = _init_repo(Path(td).resolve())
			(repo / 'sub').mkdir()
			(repo / 'sub/mod.py').write_text('X = 1\n', encoding='utf-8')
			_git(repo, 'add', 'sub/mod.py')
			_git(repo, 'commit', '--no-verify', '-m', 'https://github.com/acme/demo/issues/3')
			c2 = _git(repo, 'rev-parse', 'HEAD')
			ImmutableGitReadCache.clear()
			spawns: list[tuple[str, ...]] = []
			with patch.object(subprocess, 'Popen', side_effect=_popen_git_spy(spawns)):
				for cmd in (('log', '-n', '1'), ('log', '-n', '1', '--format=oneline'), ('log', '-n', '1', '--format=%(describe:tags)')):
					df_git_read_text(repo, *cmd)
					df_git_read_text(repo, *cmd)
			self.assertEqual(6, len(spawns))
			out_oid = df_git_read_text(repo, 'show', f'{c2}:sub') or ''
			out_head = df_git_read_text(repo, 'show', 'HEAD:sub') or ''
			self.assertTrue(out_oid.startswith(f'tree {c2}:sub\n'), out_oid)
			self.assertTrue(out_head.startswith('tree HEAD:sub\n'), out_head)
if '__main__' == __name__:
	unittest.main()