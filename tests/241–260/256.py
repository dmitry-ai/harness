# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
import tempfile
import unittest
# 2027-01-02
# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1669
class T256(unittest.TestCase):
	# 2027-01-02
	# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1669
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			wt = v3 / 'ꘖ/♺/worktrees/task-1'
			wt.mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			self.assertEqual(v3, RepoOwnerResolver.resolve_repo_owner(wt))
			self.assertEqual(v3 / 'ꘖ/Ⰿ/♕/arch-reviews', RepoOwnerResolver.arch_dir(v3))
			idx = v3 / 'ꘖ/Ⰿ/♕/arch-reviews/index.json'
			self.assertIn(idx, RepoOwnerResolver.index_paths_for_root(v3))
			self.assertEqual(v3, RepoOwnerResolver.root_from_index_path(idx))
			leg = Path(tmp).resolve() / 'leg'
			(leg / 'ꘖ/data').mkdir(parents=True)
			self.assertEqual(leg / 'ꘖ/data/arch-reviews', RepoOwnerResolver.arch_dir(leg))
			self.assertEqual(leg, RepoOwnerResolver.root_from_index_path(leg / 'ꘖ/data/arch-reviews/index.json'))