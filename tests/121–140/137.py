# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Project.Rename.RenameLineage import RenameLineage
import unittest
# 2026-12-29
# "Allow Harness protocol doc reads in RenameLineage.find_sibling_project_path":
# https://github.com/dmitry-ai/harness/issues/1252
class T137(unittest.TestCase):
	# 2026-12-29
	# "Allow Harness protocol doc reads in RenameLineage.find_sibling_project_path":
	# https://github.com/dmitry-ai/harness/issues/1252
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		h_root = Path(__file__).resolve().parents[2]
		work_root = h_root
		while work_root.parent != work_root and 'work' != work_root.name.casefold():
			work_root = work_root.parent
		proj = work_root / 'm'
		for rel in ('agents/arch-protocol.md', 'references/architecture/patterns-catalog.json', 'rules/12-architecture.md', 'skills/df-architecture/SKILL.md'):
			self.assertIsNone(RenameLineage.find_sibling_project_path(str(h_root / rel), proj, work_root), rel)
		for bad in (h_root / 'scripts/harness.py', work_root / 'other-project/readme.md', h_root.parent / 'ꘖ/data/turns/x.json'):
			self.assertEqual(bad.resolve(), RenameLineage.find_sibling_project_path(str(bad), proj, work_root))