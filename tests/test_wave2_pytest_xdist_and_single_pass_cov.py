# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enable pytest-xdist worksteal runner by default with single-pass diff coverage":
# https://github.com/dmitry-ai/harness/issues/795
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`Wave2PytestXdistAndSinglePassCovTests.test_03_worktree_rebase_verifier_single_pass_diff_coverage_and_timings()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
# @used-by :mod:`unittest`
class Wave2PytestXdistAndSinglePassCovTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_resolve_runner_mode_auto_defaults_to_pytest_and_preserves_unittest(self) -> None:
		from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
		with patch.object(PytestWorkstealRunner, 'xdist_available', return_value=True):
			self.assertEqual('pytest', PytestWorkstealRunner.resolve_runner_mode('auto'))
			self.assertEqual('pytest', PytestWorkstealRunner.resolve_runner_mode('pytest'))
			self.assertEqual('unittest', PytestWorkstealRunner.resolve_runner_mode('unittest'))
		with patch.object(PytestWorkstealRunner, 'xdist_available', return_value=False):
			self.assertEqual('unittest', PytestWorkstealRunner.resolve_runner_mode('auto'))
	# @used-by :mod:`unittest`
	def test_02_pytest_runner_parses_durations_failed_module_and_persists_timings_file(self) -> None:
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			tdir.mkdir(parents=True)
			(tdir / 'test_alpha.py').write_text('import unittest\nclass A(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
			(tdir / 'test_beta.py').write_text('import unittest\nclass B(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertEqual(2, 2)\n', encoding='utf-8')
			t_par = root / 'par-timings.json'
			res = ParallelRunner(tdir, workers=2, runner='pytest', timings_file=t_par, emit_receipt=False).run()
			self.assertTrue(res['ok'], res)
			self.assertTrue(t_par.is_file(), res)
			saved = json.loads(t_par.read_text(encoding='utf-8'))
			self.assertIn('test_alpha', saved)
			self.assertIn('test_beta', saved)
			self.assertTrue(res['slowest_modules'], res)
			t_suite = root / 'suite-timings.json'
			sres = SuiteRunner(tdir, workers=2, runner='pytest', timings_file=t_suite).run()
			self.assertTrue(sres['ok'], sres)
			self.assertTrue(t_suite.is_file(), sres)
			(tdir / 'test_beta.py').write_text('import unittest\nclass B(unittest.TestCase):\n\tdef test_bad(self) -> None:\n\t\tself.assertEqual(1, 2)\n', encoding='utf-8')
			bad = ParallelRunner(tdir, workers=2, runner='pytest', emit_receipt=False).run()
			self.assertFalse(bad['ok'])
			self.assertEqual('test_beta', bad['failed_module'])
			self.assertIn('AssertionError', bad['failure_output'])
			(tdir / 'test_beta.py').write_text('import unittest\nclass B(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertEqual(2, 2)\n', encoding='utf-8')
			u_par = ParallelRunner(tdir, workers=2, runner='unittest', emit_receipt=False).run()
			self.assertTrue(u_par['ok'], u_par)
			self.assertIn('test_alpha', u_par.get('module_durations') or {})
			u_suite = SuiteRunner(tdir, workers=2, runner='unittest').run()
			self.assertTrue(u_suite['ok'], u_suite)
			self.assertIn('test_alpha', u_suite.get('module_durations') or {})
	# @used-by :mod:`unittest`
	def test_03_worktree_rebase_verifier_single_pass_diff_coverage_and_timings(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.Tdd.DiffCoverage import DiffCoverage
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = base / 'repo'
			(repo / 'src').mkdir(parents=True)
			(repo / 'tests').mkdir(parents=True)
			_git(repo, 'init', '-b', 'main')
			_git(repo, 'config', 'user.email', 'test@example.com')
			_git(repo, 'config', 'user.name', 'Test')
			(repo / 'src/calc.py').write_text('# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef base_fn() -> int:\n\treturn 1\n', encoding='utf-8')
			(repo / 'tests/test_calc.py').write_text('# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom pathlib import Path\nimport sys, unittest\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))\nimport calc\nclass C(unittest.TestCase):\n\t# @used-by :mod:`unittest`\n\tdef test_base(self) -> None:\n\t\tself.assertEqual(1, calc.base_fn())\n', encoding='utf-8')
			_git(repo, 'add', '.')
			_git(repo, 'commit', '--no-verify', '-m', 'init')
			_git(repo, 'checkout', '-b', 'task/single-pass')
			(repo / 'src/calc.py').write_text('# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :meth:`test_calc.C.test_add()`\ndef add_one(v: int) -> int:\n\treturn v + 1\n# @used-by :meth:`test_calc.C.test_base()`\ndef base_fn() -> int:\n\treturn 1\n', encoding='utf-8')
			(repo / 'tests/test_calc.py').write_text('# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom pathlib import Path\nimport sys, unittest\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))\nimport calc\nclass C(unittest.TestCase):\n\t# @used-by :mod:`unittest`\n\tdef test_add(self) -> None:\n\t\tself.assertEqual(2, calc.add_one(1))\n\t# @used-by :mod:`unittest`\n\tdef test_base(self) -> None:\n\t\tself.assertEqual(1, calc.base_fn())\n', encoding='utf-8')
			_git(repo, 'add', '.')
			_git(repo, 'commit', '--no-verify', '-m', 'add_one')
			with patch.object(DiffCoverage, 'run_trace', side_effect=AssertionError('single-pass verifier must not invoke second pytest run')):
				with patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}):
					with patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
						err, runs, _res, _plan = WorktreeRebaseVerifier(repo, repo, 'task/single-pass', 'main', run_tests=True, workers=1).verify()
			self.assertIsNone(err, err)
			self.assertEqual(1, runs)
			(repo / 'src/calc.py').write_text('# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :meth:`test_calc.C.test_add()`\ndef add_one(v: int) -> int:\n\treturn v + 1\n# @used-by :meth:`test_calc.C.test_base()`\ndef base_fn() -> int:\n\treturn 1\n# @used-by unused\ndef uncovered_fn() -> int:\n\treturn 9\n', encoding='utf-8')
			_git(repo, 'add', 'src/calc.py')
			_git(repo, 'commit', '--no-verify', '-m', 'uncovered')
			with patch.object(DiffCoverage, 'run_trace', side_effect=AssertionError('single-pass verifier must not invoke second pytest run')):
				with patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}):
					with patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
						err2, runs2, _res2, _plan2 = WorktreeRebaseVerifier(repo, repo, 'task/single-pass', 'main', run_tests=True, workers=1).verify()
			self.assertIsNotNone(err2)
			self.assertEqual('diff_coverage', err2['stage'])
			self.assertEqual(1, runs2)
	# @used-by :mod:`unittest`
	def test_04_process_tree_posix_recursive_child_pids_and_error_guards(self) -> None:
		from types import SimpleNamespace
		from Df.Harness.TestRunner import ProcessTree as pt_mod
		from Df.Harness.TestRunner.ProcessTree import ProcessTree
		killed: list[int] = []
		tree_map = {'100': '200\n201\n', '200': '300\n', '201': '', '300': ''}
		proc = SimpleNamespace(pid=100, poll=lambda: None)
		with patch.object(pt_mod, 'df_is_windows', return_value=False), patch.object(pt_mod.subprocess, 'run', side_effect=lambda cmd, **_kw: SimpleNamespace(returncode=0, stdout=tree_map.get(cmd[-1], ''))), patch.object(pt_mod.os, 'kill', side_effect=lambda p, _s: killed.append(p)), patch.object(pt_mod.signal, 'SIGKILL', 9, create=True):
			ProcessTree(proc).kill_children()
		self.assertEqual([201, 300, 200], killed)
		with patch.object(pt_mod, 'df_is_windows', return_value=False), patch.object(pt_mod.subprocess, 'run', side_effect=FileNotFoundError('pgrep')):
			ProcessTree(proc).kill_children()
	# 2026-12-20 "Avoid Windows WinError 206 command-line overflow in PytestWorkstealRunner": https://github.com/dmitry-ai/harness/issues/797
	# @used-by :mod:`unittest`
	def test_05_pytest_cmd_avoids_windows_cmdline_overflow_with_directory_and_relative_targets(self) -> None:
		from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			tdir.mkdir()
			mods: list[Path] = []
			for i in range(450):
				p = tdir / f"test_mod_{i:03d}_{'x' * 40}.py"
				p.write_text('import unittest\n', encoding='utf-8')
				mods.append(p)
			cmd_full = PytestWorkstealRunner._PytestWorkstealRunner__build_pytest_cmd(mods, workers=4, failfast=True, tests_dir=tdir, run_cwd=root)
			self.assertLess(len(' '.join(cmd_full)), 2000)
			self.assertIn('tests', cmd_full)
			cmd_sub = PytestWorkstealRunner._PytestWorkstealRunner__build_pytest_cmd(mods[:2], workers=2, failfast=True, tests_dir=tdir, run_cwd=root)
			self.assertTrue(all((arg.startswith('tests/') for arg in cmd_sub[-2:])))
			fake_out = '=== FAILURES ===\nAssertionError: boom_marker\n' + ('x' * 5000) + '\nworker gw2 crashed\n=== slowest durations ===\n' + ('0.01s call tests/test_x.py::T::test_a\n' * 300) + '=== short test summary info ===\nFAILED tests/test_x.py::T::test_a\n'
			clipped = PytestWorkstealRunner._PytestWorkstealRunner__extract_failure_output(fake_out)
			self.assertIn('AssertionError: boom_marker', clipped)
			self.assertIn('FAILED tests/test_x.py::T::test_a', clipped)
			self.assertLessEqual(len(clipped), 4000)
if '__main__' == __name__:
	unittest.main()
