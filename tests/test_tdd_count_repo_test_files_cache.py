# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Memoize CodeClassifier test count and scan test directories first": https://github.com/dmitry-ai/harness/issues/852
from __future__ import annotations
from pathlib import Path
from unittest import mock
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class TddCountRepoTestFilesCacheTests(unittest.TestCase):
	# @used-by :meth:`TddCountRepoTestFilesCacheTests.test_01_count_repo_test_files_scans_test_dirs_before_scripts()`
	# @used-by :meth:`TddCountRepoTestFilesCacheTests.test_02_scoped_scope_cache_memoizes_count_repo_test_files_and_resets_on_exit()`
	# @used-by :meth:`TddCountRepoTestFilesCacheTests.test_03_evaluator_evaluate_activates_scoped_scope_cache_across_test_commands()`
	@staticmethod
	def _build_repo(base: Path) -> Path:
		repo = (base / 'demo_repo').resolve()
		scripts_dir = repo / 'scripts' / 'pkg'
		tests_dir = repo / 'tests'
		scripts_dir.mkdir(parents=True)
		tests_dir.mkdir(parents=True)
		for idx in range(20):
			(scripts_dir / f'mod_{idx:02d}.py').write_text(f'VALUE = {idx}\n', encoding='utf-8')
		(tests_dir / 'test_one.py').write_text('def test_one():\n\tassert True\n', encoding='utf-8')
		(tests_dir / 'test_two.py').write_text('def test_two():\n\tassert True\n', encoding='utf-8')
		return repo
	# @used-by :mod:`unittest`
	def test_01_count_repo_test_files_scans_test_dirs_before_scripts(self) -> None:
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		with tempfile.TemporaryDirectory() as td:
			repo = self._build_repo(Path(td))
			scripts_dir = (repo / 'scripts').resolve()
			visited: list[Path] = []
			orig_walk = os.walk
			# @used-by :meth:`TddCountRepoTestFilesCacheTests.test_01_count_repo_test_files_scans_test_dirs_before_scripts()`
			def _spy_walk(top, *args, **kwargs):
				for dirpath, dirnames, filenames in orig_walk(top, *args, **kwargs):
					cur = Path(dirpath).resolve()
					if repo == cur:
						dirnames.sort()
					visited.append(cur)
					yield (dirpath, dirnames, filenames)
			with mock.patch('Df.Harness.Tdd.CodeClassifier.os.walk', side_effect=_spy_walk):
				got = CodeClassifier.count_repo_test_files(repo)
			self.assertEqual(2, got)
			self.assertNotIn(scripts_dir, visited)
	# @used-by :mod:`unittest`
	def test_02_scoped_scope_cache_memoizes_count_repo_test_files_and_resets_on_exit(self) -> None:
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		with tempfile.TemporaryDirectory() as td:
			repo = self._build_repo(Path(td))
			orig_walk = os.walk
			with mock.patch('Df.Harness.Tdd.CodeClassifier.os.walk', wraps=orig_walk) as m_walk:
				with CodeClassifier.scoped_scope_cache():
					counts = [CodeClassifier.count_repo_test_files(repo) for _ in range(5)]
				self.assertEqual([2, 2, 2, 2, 2], counts)
				self.assertEqual(1, m_walk.call_count)
				after_exit = CodeClassifier.count_repo_test_files(repo)
				self.assertEqual(2, after_exit)
				self.assertEqual(2, m_walk.call_count)
	# @used-by :mod:`unittest`
	def test_03_evaluator_evaluate_activates_scoped_scope_cache_across_test_commands(self) -> None:
		from Df.Harness.Tdd.Evaluator import Evaluator
		with tempfile.TemporaryDirectory() as td:
			repo = self._build_repo(Path(td))
			test_file = repo / 'tests' / 'test_one.py'
			t_info = {'has_ordinary_test': True, 'has_worktree_land': False, 'is_full_suite': False, 'is_test_cmd': True, 'ordinary_full_suite': False, 'rigged_failure': False, 'target_paths': [str(test_file)], 'worktree_land_only': False}
			events = [{'classification': 'test', 'kind': 'file_write', 'non_executable': False, 'path': str(test_file), 'scope': str(repo), 'step': 1, 'sub_step': 0}]
			for step in range(2, 6):
				events.append({'cmd': f'pytest -x {test_file.as_posix()}', 'cwd': str(repo), 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False, 'is_pass': True}, 'step': step, 'sub_step': 0, 'test_info': dict(t_info)})
			orig_walk = os.walk
			with mock.patch('Df.Harness.Tdd.CodeClassifier.os.walk', wraps=orig_walk) as m_walk:
				res = Evaluator(events, require_final_full_green=False, project_root=repo).evaluate()
			self.assertTrue(res['verified'], res)
			self.assertEqual(1, m_walk.call_count)
	# @used-by :mod:`unittest`
	def test_04_hot_hook_transitive_budgets_remain_clean(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = ['scripts/Df/Harness/Tdd/CodeClassifier.py', 'scripts/Df/Harness/Tdd/Evaluator.py']
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
if '__main__' == __name__:
	unittest.main()