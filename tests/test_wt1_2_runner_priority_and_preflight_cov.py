# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Lower xdist worker priority and pre-flight Xref diff coverage":
# https://github.com/dmitry-ai/harness/issues/802
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
for _p in (WT_ROOT / 'scripts', WT_ROOT / 'tests'):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
# @used-by :func:`_seed_multi_test_repo()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_03_worktree_rebase_verifier_preflight_fails_fast_on_uncovered_diff_without_full_suite()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_04_worktree_rebase_verifier_runs_full_suite_without_diff_coverage_overlay_after_preflight_passes()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_05_preflight_uses_parallel_runner_semaphore_and_unittest_fallback()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_06_transitive_two_hop_xref_and_non_xref_repo_fallback()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_08_multi_seed_self_mod_decorated_local_and_symbol_precise_prod_edges()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_03_worktree_rebase_verifier_preflight_fails_fast_on_uncovered_diff_without_full_suite()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_04_worktree_rebase_verifier_runs_full_suite_without_diff_coverage_overlay_after_preflight_passes()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_05_preflight_uses_parallel_runner_semaphore_and_unittest_fallback()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_06_transitive_two_hop_xref_and_non_xref_repo_fallback()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_07_mod_role_external_runner_tags_and_preflight_fanout_cap()`
# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_08_multi_seed_self_mod_decorated_local_and_symbol_precise_prod_edges()`
def _seed_multi_test_repo(base: Path) -> Path:
	from git_fixture_cache import clone_template_git_repo
	repo = clone_template_git_repo(base / 'repo')
	(repo / 'src').mkdir(parents=True)
	(repo / 'tests').mkdir(parents=True)
	(repo / 'src/engine.py').write_text('# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :meth:`test_unrelated_caller.U.test_base()`\ndef base_fn() -> int:\n\treturn 1\n', encoding='utf-8')
	(repo / 'tests/test_unrelated_caller.py').write_text('# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom pathlib import Path\nimport sys, unittest\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))\nimport engine\nclass U(unittest.TestCase):\n\t# @used-by :mod:`unittest`\n\tdef test_base(self) -> None:\n\t\tself.assertEqual(1, engine.base_fn())\n', encoding='utf-8')
	for i in range(6):
		(repo / f'tests/test_other_{i}.py').write_text(f'import unittest\nclass O{i}(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertEqual({i}, {i})\n', encoding='utf-8')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	_git(repo, 'checkout', '-b', 'task/preflight')
	return repo
class RunnerPriorityAndPreflightCovTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_process_tree_worker_popen_kwargs_sets_below_normal_priority_on_windows_and_nice_on_posix(self) -> None:
		from Df.Harness.TestRunner import ProcessTree as pt_mod
		from Df.Harness.TestRunner.ProcessTree import ProcessTree
		with patch.object(pt_mod, 'df_is_windows', return_value=True):
			win_kw = ProcessTree.worker_popen_kwargs()
		self.assertEqual(ProcessTree.NO_WINDOW | 0x00004000, win_kw.get('creationflags'))
		self.assertNotIn('start_new_session', win_kw)
		with patch.object(pt_mod, 'df_is_windows', return_value=False):
			posix_kw = ProcessTree.worker_popen_kwargs()
		self.assertTrue(posix_kw.get('start_new_session'))
		self.assertTrue(callable(posix_kw.get('preexec_fn')))
		nice_calls: list[int] = []
		with patch.object(pt_mod.os, 'nice', side_effect=lambda inc: nice_calls.append(inc), create=True):
			posix_kw['preexec_fn']()
		self.assertEqual([10], nice_calls)
	# @used-by :mod:`unittest`
	def test_02_pytest_worksteal_runner_spawns_with_low_priority_worker_kwargs(self) -> None:
		from Df.Harness.TestRunner import PytestWorkstealRunner as pwr_mod
		from Df.Harness.TestRunner.ProcessTree import ProcessTree
		from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
		seen_kwargs: list[dict] = []
		real_popen = subprocess.Popen
		# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_02_pytest_worksteal_runner_spawns_with_low_priority_worker_kwargs()`
		def _spy_popen(*args, **kwargs):
			seen_kwargs.append(dict(kwargs))
			return real_popen(*args, **kwargs)
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / 'tests'
			tdir.mkdir()
			mod = tdir / 'test_fast.py'
			mod.write_text('import unittest\nclass F(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			with patch.object(pwr_mod.subprocess, 'Popen', side_effect=_spy_popen):
				res = PytestWorkstealRunner(tdir, [mod], workers=1, failfast=True).run()
		self.assertTrue(res['ok'], res)
		self.assertEqual(1, len(seen_kwargs))
		expected = ProcessTree.worker_popen_kwargs()
		for k, v in expected.items():
			self.assertEqual(v, seen_kwargs[0].get(k))
	# @used-by :mod:`unittest`
	def test_03_worktree_rebase_verifier_preflight_fails_fast_on_uncovered_diff_without_full_suite(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_multi_test_repo(Path(td).resolve())
			(repo / 'src/engine.py').write_text('# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :meth:`test_unrelated_caller.U.test_base()`\ndef base_fn() -> int:\n\treturn 1\n# @used-by unused\ndef uncovered_added() -> int:\n\treturn 42\n', encoding='utf-8')
			_git(repo, 'add', 'src/engine.py')
			_git(repo, 'commit', '--no-verify', '-m', 'uncovered')
			with patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=AssertionError('Full suite must not run when pre-flight diff coverage fails')), patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
				err, runs, _res, _plan = WorktreeRebaseVerifier(repo, repo, 'task/preflight', 'main', run_tests=True, workers=2).verify()
		self.assertIsNotNone(err)
		self.assertEqual('diff_coverage', err['stage'])
		self.assertIn('uncovered_added', err['error'])
		self.assertLessEqual(runs, 1)
	# @used-by :mod:`unittest`
	def test_04_worktree_rebase_verifier_runs_full_suite_without_diff_coverage_overlay_after_preflight_passes(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
		self.assertIn('_target_names', DiffCoverageHook.SITE_HOOK_CODE)
		self.assertTrue(DiffCoverageHook.should_run_preflight(1, 7))
		self.assertFalse(DiffCoverageHook.should_run_preflight(7, 7))
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_multi_test_repo(Path(td).resolve())
			(repo / 'src/engine.py').write_text('# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :meth:`test_unrelated_caller.U.test_base()`\ndef base_fn() -> int:\n\treturn helper_added()\n# @used-by :func:`base_fn()`\ndef helper_added() -> int:\n\treturn 1\n', encoding='utf-8')
			_git(repo, 'add', 'src/engine.py')
			_git(repo, 'commit', '--no-verify', '-m', 'covered via xref')
			seen_env_extra: list = []
			from agent_tools import parallel_runner as pr_mod
			real_run = pr_mod.run_parallel_tests
			# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_04_worktree_rebase_verifier_runs_full_suite_without_diff_coverage_overlay_after_preflight_passes()`
			def _spy_parallel(*args, **kwargs):
				seen_env_extra.append(kwargs.get('env_extra'))
				return real_run(*args, **kwargs)
			with patch.object(pr_mod, 'run_parallel_tests', side_effect=_spy_parallel), patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
				err, runs, _res, _plan = WorktreeRebaseVerifier(repo, repo, 'task/preflight', 'main', run_tests=True, workers=2).verify()
		self.assertIsNone(err, err)
		self.assertEqual(2, runs)
		self.assertEqual([None], seen_env_extra)
	# @used-by :mod:`unittest`
	def test_05_preflight_uses_parallel_runner_semaphore_and_unittest_fallback(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
		from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
		slot_calls: list[int] = []
		real_budget = WorkerSemaphore.slot_budget
		# @used-by :meth:`RunnerPriorityAndPreflightCovTests.test_05_preflight_uses_parallel_runner_semaphore_and_unittest_fallback()`
		def _spy_budget(requested: int, *args, **kwargs):
			slot_calls.append(requested)
			return real_budget(requested, *args, **kwargs)
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_multi_test_repo(Path(td).resolve())
			(repo / 'src/engine.py').write_text('# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :meth:`test_unrelated_caller.U.test_base()`\ndef base_fn() -> int:\n\treturn helper_fb()\n# @used-by :func:`base_fn()`\ndef helper_fb() -> int:\n\treturn 1\n', encoding='utf-8')
			_git(repo, 'add', 'src/engine.py')
			_git(repo, 'commit', '--no-verify', '-m', 'fallback')
			with patch.object(WorkerSemaphore, 'slot_budget', side_effect=_spy_budget), patch.object(PytestWorkstealRunner, 'xdist_available', return_value=False), patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
				err, runs, _res, _plan = WorktreeRebaseVerifier(repo, repo, 'task/preflight', 'main', run_tests=True, workers=2).verify()
		self.assertIsNone(err, err)
		self.assertEqual(2, runs)
		self.assertGreaterEqual(len(slot_calls), 2)
	# @used-by :mod:`unittest`
	def test_06_transitive_two_hop_xref_and_non_xref_repo_fallback(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_multi_test_repo(Path(td).resolve())
			(repo / 'src/leaf.py').write_text('# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :func:`engine.base_fn()`\ndef leaf_val() -> int:\n\treturn 1\n', encoding='utf-8')
			(repo / 'src/engine.py').write_text('# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom leaf import leaf_val\n# @used-by :meth:`test_unrelated_caller.U.test_base()`\ndef base_fn() -> int:\n\treturn leaf_val()\n', encoding='utf-8')
			_git(repo, 'add', '.')
			_git(repo, 'commit', '--no-verify', '-m', 'two hop')
			with patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
				err, runs, _res, _plan = WorktreeRebaseVerifier(repo, repo, 'task/preflight', 'main', run_tests=True, workers=2).verify()
			self.assertIsNone(err, err)
			self.assertEqual(2, runs)
		with tempfile.TemporaryDirectory() as td2:
			repo2 = _seed_multi_test_repo(Path(td2).resolve())
			(repo2 / 'src/plain_ext.py').write_text('def ext_val() -> int:\n\treturn 1\n', encoding='utf-8')
			(repo2 / 'src/engine.py').write_text('from plain_ext import ext_val\ndef base_fn() -> int:\n\treturn ext_val()\n', encoding='utf-8')
			_git(repo2, 'add', '.')
			_git(repo2, 'commit', '--no-verify', '-m', 'non xref')
			with patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
				err2, runs2, _res2, _plan2 = WorktreeRebaseVerifier(repo2, repo2, 'task/preflight', 'main', run_tests=True, workers=2).verify()
			self.assertIsNone(err2, err2)
			self.assertEqual(1, runs2)
	# @used-by :mod:`unittest`
	def test_07_mod_role_external_runner_tags_and_preflight_fanout_cap(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
		self.assertFalse(DiffCoverageHook.should_run_preflight(428, 429))
		self.assertFalse(DiffCoverageHook.should_run_preflight(33, 429))
		self.assertTrue(DiffCoverageHook.should_run_preflight(32, 429))
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_multi_test_repo(Path(td).resolve())
			(repo / 'scripts').mkdir(parents=True)
			(repo / 'scripts/harness.py').write_text('def main() -> None:\n\tpass\n', encoding='utf-8')
			(repo / 'scripts/cli_helper.py').write_text('# @used-by :mod:`harness`\ndef cli_fn() -> int:\n\treturn 1\n', encoding='utf-8')
			(repo / 'scripts/ext_entry.py').write_text('# @used-by python\ndef ext_fn() -> int:\n\treturn 2\n', encoding='utf-8')
			verifier = WorktreeRebaseVerifier(repo, repo, 'task/preflight', 'main', run_tests=True, workers=1)
			hits_mod, closed_mod = verifier._WorktreeRebaseVerifier__walk_xref_callers(repo / 'tests', {'scripts/cli_helper.py': [{'name': 'cli_fn', 'start_line': 2}]}, max_tests=4)
			self.assertFalse(closed_mod)
			self.assertEqual([], hits_mod)
			hits_ext, closed_ext = verifier._WorktreeRebaseVerifier__walk_xref_callers(repo / 'tests', {'scripts/ext_entry.py': [{'name': 'ext_fn', 'start_line': 2}]}, max_tests=4)
			self.assertFalse(closed_ext)
			self.assertEqual([], hits_ext)
		wt_verifier = WorktreeRebaseVerifier(WT_ROOT, WT_ROOT, 'main', 'main', run_tests=True, workers=1)
		uncov_ln = WorktreeRebaseVerifier._WorktreeRebaseVerifier__uncovered_summary.__code__.co_firstlineno
		wt_hits, wt_closed = wt_verifier._WorktreeRebaseVerifier__walk_xref_callers(WT_ROOT / 'tests', {'scripts/Df/Harness/Git/WorktreeRebaseVerifier.py': [{'name': 'WorktreeRebaseVerifier.__uncovered_summary', 'start_line': uncov_ln}]}, max_tests=32)
		self.assertGreater(len(wt_hits), 0)
		self.assertLessEqual(len(wt_hits), 32)
		self.assertTrue(wt_closed)
	# @used-by :mod:`unittest`
	def test_08_multi_seed_self_mod_decorated_local_and_symbol_precise_prod_edges(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_multi_test_repo(Path(td).resolve())
			(repo / 'scripts').mkdir(parents=True)
			verifier = WorktreeRebaseVerifier(repo, repo, 'task/preflight', 'main', run_tests=True, workers=1)
			(repo / 'scripts/multi.py').write_text('# @used-by :meth:`test_unrelated_caller.U.test_base()`\ndef fn1() -> int:\n\treturn 1\ndef fn2() -> int:\n\treturn 2\n', encoding='utf-8')
			hits_m, closed_m = verifier._WorktreeRebaseVerifier__walk_xref_callers(repo / 'tests', {'scripts/multi.py': [{'name': 'fn1', 'start_line': 2}, {'name': 'fn2', 'start_line': 4}]}, max_tests=4)
			self.assertFalse(closed_m)
			self.assertEqual(['test_unrelated_caller.py'], [h.name for h in hits_m])
			(repo / 'scripts/self_mod.py').write_text('# @used-by :mod:`self_mod`\ndef init_tbl() -> int:\n\treturn 1\n', encoding='utf-8')
			hits_s, closed_s = verifier._WorktreeRebaseVerifier__walk_xref_callers(repo / 'tests', {'scripts/self_mod.py': [{'name': 'init_tbl', 'start_line': 2}]}, max_tests=4)
			self.assertFalse(closed_s)
			self.assertEqual([], hits_s)
			(repo / 'scripts/Deco.py').write_text('class Deco:\n\t# @used-by :meth:`test_unrelated_caller.U.test_base()`\n\t@classmethod\n\tdef entry(cls) -> int:\n\t\treturn cls.__leaf()\n\t# @used-by :meth:`Deco.entry()`\n\t@staticmethod\n\tdef __leaf() -> int:\n\t\treturn 1\n', encoding='utf-8')
			hits_d, closed_d = verifier._WorktreeRebaseVerifier__walk_xref_callers(repo / 'tests', {'scripts/Deco.py': [{'name': 'Deco.__leaf', 'start_line': 8}]}, max_tests=4)
			self.assertTrue(closed_d)
			self.assertEqual(['test_unrelated_caller.py'], [h.name for h in hits_d])
			(repo / 'scripts/Cross.py').write_text('class Cross:\n\t# @used-by :meth:`test_unrelated_caller.U.test_base()`\n\t@staticmethod\n\tdef wanted() -> int:\n\t\treturn 1\n\t# @used-by :meth:`test_pad_0.T0.test_0()`\n\t@staticmethod\n\tdef unrelated() -> int:\n\t\treturn 2\n', encoding='utf-8')
			(repo / 'scripts/LeafCross.py').write_text('# @used-by :meth:`Cross.wanted()`\ndef leaf_cross() -> int:\n\treturn 1\n', encoding='utf-8')
			hits_c, closed_c = verifier._WorktreeRebaseVerifier__walk_xref_callers(repo / 'tests', {'scripts/LeafCross.py': [{'name': 'leaf_cross', 'start_line': 2}]}, max_tests=4)
			self.assertTrue(closed_c)
			self.assertEqual(['test_unrelated_caller.py'], [h.name for h in hits_c])
			(repo / 'src/dead_only.py').write_text('# @used-by unused\ndef dead_fn() -> int:\n\treturn 7\n', encoding='utf-8')
			_git(repo, 'add', 'src/dead_only.py')
			_git(repo, 'commit', '--no-verify', '-m', 'unused fn')
			with patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
				err_u, runs_u, _res_u, _plan_u = WorktreeRebaseVerifier(repo, repo, 'task/preflight', 'main', run_tests=True, workers=1).verify()
			self.assertIsNotNone(err_u)
			self.assertEqual('diff_coverage', err_u['stage'])
			self.assertEqual(0, runs_u)
			self.assertIn('dead_fn', err_u['error'])
if '__main__' == __name__:
	unittest.main()
