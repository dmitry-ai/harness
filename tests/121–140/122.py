# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Git.WorktreePathResolver import WorktreePathResolver
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
import json
import tempfile
import unittest
# 2026-12-29
# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
# https://github.com/dmitry-ai/harness/issues/1209
# @used-by :mod:`unittest`
class T122(unittest.TestCase):
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			site, mod = (proj / 'site', proj / 'site/vendor/mage2pro/core')
			for repo in (site, mod):
				repo.mkdir(parents=True, exist_ok=True)
				(repo / 'composer.json').write_text('{}', encoding='utf-8')
			wt_dir, turns = (proj / 'ꘖ/data/worktrees/record-instanceof', proj / 'ꘖ/data/turns')
			self._write_receipts(turns, [{'kind': ExecutionReceiptRepository.WORKTREE_MERGE_KIND, 'main_repo': str(mod), 'ts': '2026-12-29T00:42:22+00:00', 'worktree_path': str(wt_dir)}])
			pp = SimpleNamespace(code_repos=(site, mod), turns_dir=turns)
			with patch('Df.Harness.Git.WorktreePathResolver.project_paths', return_value=pp):
				res = WorktreePathResolver(wt_dir / 'composer.json', lambda r: r.resolve() in (site, mod)).resolve()
			self.assertEqual((mod, 'composer.json'), res)
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			site, mod = (proj / 'site', proj / 'site/vendor/mage2pro/core')
			for repo in (site, mod):
				repo.mkdir(parents=True, exist_ok=True)
				(repo / 'composer.json').write_text('{}', encoding='utf-8')
			(mod / 'only_mod.php').write_text('<?php', encoding='utf-8')
			wt_reused, wt_fb, turns = (proj / 'ꘖ/data/worktrees/shared', proj / 'ꘖ/data/worktrees/no-rcpt', proj / 'ꘖ/data/turns')
			self._write_receipts(turns, [{'kind': 'worktree_cleanup', 'main_repo': str(site), 'ts': '2026-12-28T00:00:00+00:00', 'worktree_path': str(wt_reused)}, {'kind': ExecutionReceiptRepository.WORKTREE_LAND_KIND, 'main_repo': str(mod), 'ts': '2026-12-29T01:00:00+00:00', 'worktree_path': str(wt_reused)}])
			pp = SimpleNamespace(code_repos=(site, mod), turns_dir=turns)
			with patch('Df.Harness.Git.WorktreePathResolver.project_paths', return_value=pp):
				res_reused = WorktreePathResolver(wt_reused / 'composer.json', lambda r: r.resolve() in (site, mod)).resolve()
				res_fb = WorktreePathResolver(wt_fb / 'only_mod.php', lambda r: r.resolve() in (site, mod)).resolve()
			self.assertEqual((mod, 'composer.json'), res_reused)
			self.assertEqual((mod, 'only_mod.php'), res_fb)
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			site, mod = (proj / 'site', proj / 'site/vendor/mage2pro/core')
			for repo in (site, mod):
				repo.mkdir(parents=True, exist_ok=True)
			wt_del, wt_live, turns = (proj / 'ꘖ/data/worktrees/deleted-wt', proj / 'ꘖ/data/worktrees/reused-live', proj / 'ꘖ/data/turns')
			wt_live.mkdir(parents=True, exist_ok=True)
			(wt_live / '.git').write_text('gitdir: fake\n', encoding='utf-8')
			self._write_receipts(turns, [{'kind': ExecutionReceiptRepository.WORKTREE_MERGE_KIND, 'main_repo': str(mod), 'ts': '2026-12-29T00:42:22+00:00', 'worktree_path': str(wt_del)}, {'kind': ExecutionReceiptRepository.WORKTREE_MERGE_KIND, 'main_repo': str(mod), 'ts': '2026-12-29T00:43:00+00:00', 'worktree_path': str(wt_live)}])
			pp = SimpleNamespace(code_repos=(site, mod), turns_dir=turns)
			tracked = lambda r: r.resolve() in (site, mod, wt_live)
			with patch('Df.Harness.Git.WorktreePathResolver.project_paths', return_value=pp):
				for rel in ('.git/HEAD', 'ꘖ/data/x.json', '_/scratch.txt', 'Ⰿ/≺/log.txt'):
					self.assertIsNone(WorktreePathResolver(wt_del / rel, tracked).resolve(), rel)
					self.assertIsNone(WorktreePathResolver(wt_live / rel, tracked).resolve(), rel)
				self.assertIsNone(WorktreePathResolver(wt_live / 'composer.json', lambda r: r.resolve() in (site, mod)).resolve())
	# 2026-12-29
	# "Skip unmerged worktree_cleanup receipts in WorktreePathResolver":
	# https://github.com/dmitry-ai/harness/issues/1213
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			site, mod = (proj / 'site', proj / 'site/vendor/mage2pro/core')
			for repo in (site, mod):
				repo.mkdir(parents=True, exist_ok=True)
			(mod / 'only_mod.php').write_text('<?php', encoding='utf-8')
			wt_ab, wt_mg, wt_rl, turns = (proj / 'ꘖ/data/worktrees/abandoned', proj / 'ꘖ/data/worktrees/merged', proj / 'ꘖ/data/worktrees/relanded', proj / 'ꘖ/data/turns')
			self._write_receipts(turns, [{'kind': 'worktree_cleanup', 'main_repo': str(mod), 'merged': False, 'ok': True, 'ts': '2026-12-29T02:00:00+00:00', 'worktree_path': str(wt_ab)}, {'kind': 'worktree_cleanup', 'main_repo': str(mod), 'merged': True, 'ok': True, 'ts': '2026-12-29T02:01:00+00:00', 'worktree_path': str(wt_mg)}, {'kind': 'worktree_cleanup', 'main_repo': str(mod), 'merged': False, 'ok': True, 'ts': '2026-12-29T02:02:00+00:00', 'worktree_path': str(wt_rl)}, {'kind': ExecutionReceiptRepository.WORKTREE_LAND_KIND, 'main_repo': str(mod), 'ts': '2026-12-29T02:03:00+00:00', 'worktree_path': str(wt_rl)}])
			pp, trk = (SimpleNamespace(code_repos=(site, mod), turns_dir=turns), lambda r: r.resolve() in (site, mod))
			with patch('Df.Harness.Git.WorktreePathResolver.project_paths', return_value=pp):
				self.assertIsNone(WorktreePathResolver(wt_ab / 'only_mod.php', trk).resolve())
				self.assertEqual((mod, 'only_mod.php'), WorktreePathResolver(wt_mg / 'only_mod.php', trk).resolve())
				self.assertEqual((mod, 'only_mod.php'), WorktreePathResolver(wt_rl / 'only_mod.php', trk).resolve())
	# 2026-12-29
	# "Resolve deleted worktree files via ExecutionReceiptRepository before code_repos fallback":
	# https://github.com/dmitry-ai/harness/issues/1209
	# @used-by :meth:`T122.t1()`
	# @used-by :meth:`T122.t2()`
	# @used-by :meth:`T122.t3()`
	# @used-by :meth:`T122.t4()`
	@staticmethod
	def _write_receipts(turns_dir: Path, rows: list[dict]) -> None:
		turns_dir.mkdir(parents=True, exist_ok=True)
		text = '\n'.join((json.dumps(row, ensure_ascii=False) for row in rows)) + '\n'
		(turns_dir / ExecutionReceiptRepository.RECEIPT_FILENAME).write_text(text, encoding='utf-8')
if '__main__' == __name__:
	unittest.main()