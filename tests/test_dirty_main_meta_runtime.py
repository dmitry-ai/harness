# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS_DIR))
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
# @used-by :meth:`DirtyMainMetaRuntimeTests.test_non_overlapping_v2_meta_runtime_paths_do_not_block_while_overlapping_paths_do()`
# @used-by :meth:`DirtyMainMetaRuntimeTests.test_untracked_meta_subdir_overlap_and_rename_source_block()`
def _git(repo: Path, *args: str) -> None:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stderr or proc.stdout}')
class DirtyMainMetaRuntimeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_non_overlapping_v2_meta_runtime_paths_do_not_block_while_overlapping_paths_do(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			repo = base / 'proj'
			repo.mkdir(parents=True)
			_git(repo, 'init', '-b', 'main')
			_git(repo, 'config', 'user.email', 'test@example.com')
			_git(repo, 'config', 'user.name', 'Test User')
			(repo / '.agents/rules').mkdir(parents=True)
			(repo / '.agents/rules/90-project.md').write_text('base\n', encoding='utf-8')
			(repo / '\ua616/data/turns').mkdir(parents=True)
			(repo / '\ua616/data/turns/t1.json').write_text('{}\n', encoding='utf-8')
			(repo / '\ua66e/\u227b').mkdir(parents=True)
			(repo / '\ua66e/\u227b/1.md').write_text('entry\n', encoding='utf-8')
			(repo / '\U0001f56e').mkdir(parents=True)
			(repo / '\U0001f56e/Project.md').write_text('doc\n', encoding='utf-8')
			_git(repo, 'add', '-A')
			_git(repo, 'commit', '-m', 'init')
			wt = base / 'wt-rule'
			_git(repo, 'worktree', 'add', '-b', 'task/rule', str(wt), 'main')
			(wt / '.agents/rules/90-project.md').write_text('base\nupdated\n', encoding='utf-8')
			_git(wt, 'add', '.agents/rules/90-project.md')
			_git(wt, 'commit', '-m', 'update rule')
			(repo / '\ua616/data/turns/t1.json').write_text('{"open": true}\n', encoding='utf-8')
			(repo / '\ua616/KB/Evidence').mkdir(parents=True)
			(repo / '\ua616/KB/Evidence/e1.json').write_text('{}\n', encoding='utf-8')
			(repo / '\ua66e/\u227b/1.md').write_text('entry2\n', encoding='utf-8')
			(repo / '\U0001f56e/Project.md').write_text('doc2\n', encoding='utf-8')
			self.assertEqual([], DirtyMainChecker(repo, 'task/rule').find_blocking())
			(repo / '.agents/rules/90-project.md').write_text('conflict\n', encoding='utf-8')
			self.assertEqual(['.agents/rules/90-project.md'], DirtyMainChecker(repo, 'task/rule').find_blocking())
			_git(repo, 'worktree', 'remove', '--force', str(wt))
	# @used-by :mod:`unittest`
	def test_untracked_meta_subdir_overlap_and_rename_source_block(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			repo = base / 'proj'
			repo.mkdir(parents=True)
			_git(repo, 'init', '-b', 'main')
			_git(repo, 'config', 'user.email', 'test@example.com')
			_git(repo, 'config', 'user.name', 'Test User')
			(repo / '\ua616/KB').mkdir(parents=True)
			(repo / '\ua616/KB/old.md').write_text('old\n', encoding='utf-8')
			_git(repo, 'add', '-A')
			_git(repo, 'commit', '-m', 'init')
			wt = base / 'wt-overlap'
			_git(repo, 'worktree', 'add', '-b', 'task/overlap', str(wt), 'main')
			(wt / '\ua616/KB/Evidence/sub').mkdir(parents=True)
			(wt / '\ua616/KB/Evidence/sub/e1.json').write_text('branch\n', encoding='utf-8')
			(wt / '\ua616/KB/old.md').write_text('branch-edit\n', encoding='utf-8')
			_git(wt, 'add', '-A')
			_git(wt, 'commit', '-m', 'touch meta files')
			(repo / '\ua616/KB/Evidence/sub').mkdir(parents=True)
			(repo / '\ua616/KB/Evidence/sub/e1.json').write_text('main-untracked\n', encoding='utf-8')
			_git(repo, 'mv', '\ua616/KB/old.md', '\ua616/KB/new.md')
			blocking = DirtyMainChecker(repo, 'task/overlap').find_blocking()
			self.assertEqual(['\ua616/KB/Evidence/sub/e1.json', '\ua616/KB/old.md'], sorted(blocking))
			_git(repo, 'worktree', 'remove', '--force', str(wt))
if '__main__' == __name__:
	unittest.main()
