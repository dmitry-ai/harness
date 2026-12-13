# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Discover direct child Git repositories under V2 code deliverables roots in RepoLocator": https://github.com/dmitry-ai/harness/issues/714
from __future__ import annotations
from pathlib import Path
from typing import override
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
from agent_tools.issues.repo_locator import clear_repo_locator_cache, find_local_code_repo
class RepoLocatorV2ChildrenTests(unittest.TestCase):
	# @used-by :meth:`RepoLocatorV2ChildrenTests.test_discovers_named_child_repo_under_v2_code_deliverables_root()`
	@staticmethod
	def __git(cwd: Path, *args: str) -> None:
		subprocess.run(['git', *args], cwd=cwd, check=True, stdin=subprocess.DEVNULL, timeout=15)
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		clear_repo_locator_cache()
	# @used-by :meth:`unittest.TestCase.tearDown()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.tearDown()`
	@override
	def tearDown(self) -> None:
		clear_repo_locator_cache()
	# @used-by :mod:`unittest`
	def test_discovers_named_child_repo_under_v2_code_deliverables_root(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td) / 'ws'
			code_root = ws / '\u2c0f/\u227b/\u2655/\u26ef'
			child_repo = code_root / '\U0001d40f'
			(code_root / 'plain_dir').mkdir(parents=True)
			(code_root / '\ua616').mkdir(parents=True)
			child_repo.mkdir(parents=True)
			self.__git(child_repo, 'init', '-q')
			self.__git(child_repo, 'config', 'user.email', 'test@example.com')
			self.__git(child_repo, 'config', 'user.name', 'Test')
			self.__git(child_repo, 'remote', 'add', 'origin', 'https://github.com/example-org/nested-plugin.git')
			src = child_repo / '\u26ef/src/Demo.java'
			src.parent.mkdir(parents=True)
			src.write_text('class Demo {}\n', encoding='utf-8')
			self.__git(child_repo, 'add', '.')
			self.__git(child_repo, 'commit', '-q', '-m', 'init')
			self.__git(child_repo, 'tag', '2026-12-14')
			found = find_local_code_repo('example-org/nested-plugin', project_root=ws)
			self.assertEqual(child_repo.resolve(), found)
			blob = RepoLinkResolver(ws).resolve_blob('https://github.com/example-org/nested-plugin/blob/2026-12-14/\u26ef/src/Demo.java')
			self.assertIsNotNone(blob)
			self.assertEqual('example-org/nested-plugin@2026-12-14:\u26ef/src/Demo.java', blob[0])
			self.assertIn('class Demo {}', blob[1])
if '__main__' == __name__:
	unittest.main()
