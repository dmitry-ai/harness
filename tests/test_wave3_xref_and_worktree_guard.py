# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# @used-by :func:`_make_worktree_pair()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=20, creationflags=_NO_WINDOW)
# @used-by :meth:`Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
# @used-by :meth:`Wave3XrefAndWorktreeGuardTests.test_03b_failfast_and_rules_server_gate_worktree_guard()`
def _make_worktree_pair(base: Path) -> tuple[Path, Path]:
	main_repo, wt_repo = (base / 'main', base / 'wt')
	(main_repo / 'tests').mkdir(parents=True)
	(main_repo / 'tests/test_ok.py').write_text('import unittest\nclass T(unittest.TestCase):\n\tdef test_a(self):\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
	_git(main_repo, 'init', '-b', 'main')
	_git(main_repo, 'config', 'user.email', 't@example.com')
	_git(main_repo, 'config', 'user.name', 'Test')
	_git(main_repo, 'add', '.')
	_git(main_repo, 'commit', '--no-verify', '-m', 'init')
	_git(main_repo, 'worktree', 'add', '-b', 'task/w3', str(wt_repo))
	(wt_repo / 'app.py').write_text('X = 1\n', encoding='utf-8')
	_git(wt_repo, 'add', 'app.py')
	_git(wt_repo, 'commit', '--no-verify', '-m', 'add app')
	return (main_repo, wt_repo)
_DATAMODEL_SRC = (
	'from dataclasses import dataclass\n'
	'import dataclasses\n'
	'@dataclass\n'
	'class SimpleDc:\n'
	'\tx: int\n'
	'\tdef __post_init__(self) -> None:\n'
	'\t\tself.x += 1\n'
	'@dataclass(frozen=True, slots=True)\n'
	'class FrozenDc:\n'
	'\ty: int\n'
	'\tdef __post_init__(self) -> None:\n'
	'\t\tassert 0 <= self.y\n'
	'@dataclasses.dataclass\n'
	'class QualDc:\n'
	'\tz: int\n'
	'\tdef __post_init__(self) -> None:\n'
	'\t\tassert 0 <= self.z\n'
	'class BaseHook:\n'
	'\tdef __init_subclass__(cls, **kwargs) -> None:\n'
	'\t\tsuper().__init_subclass__(**kwargs)\n'
	'class ChildHook(BaseHook):\n'
	'\tpass\n'
	'class FieldDesc:\n'
	'\tdef __set_name__(self, owner, name: str) -> None:\n'
	'\t\tself.name = name\n'
	'class AnnDesc:\n'
	'\tdef __set_name__(self, owner, name: str) -> None:\n'
	'\t\tself.name = name\n'
	'class OwnerModel:\n'
	'\tval = FieldDesc()\n'
	'\tval2: AnnDesc = AnnDesc()\n'
	'class Box:\n'
	'\tdef __init__(self) -> None:\n'
	'\t\tself._size = 1\n'
	'\t@property\n'
	'\tdef size(self) -> int:\n'
	'\t\treturn self._size\n'
	'\t@size.setter\n'
	'\tdef size(self, v: int) -> None:\n'
	'\t\tself._size = v\n'
	'\t@size.deleter\n'
	'\tdef size(self) -> None:\n'
	'\t\tself._size = 0\n'
	'def use_box() -> int:\n'
	'\tb = Box()\n'
	'\tb.size = 5\n'
	'\treturn b.size\n'
	'__all__ = ["use_box"]\n'
)
class Wave3XrefAndWorktreeGuardTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_xref_dataclass_post_init_init_subclass_set_name_and_property_accessors(self) -> None:
		from Df.Harness.Xref.Engine import Engine
		from Df.Harness.Xref.Python.Model import Model
		from Df.Harness.Xref.Python.Syncer import Syncer
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pkg = root / 'scripts'
			pkg.mkdir(parents=True)
			(pkg / 'models.py').write_text(_DATAMODEL_SRC, encoding='utf-8')
			idx = Model(root).build_repo_index()
			self.assertIn('dataclasses.dataclass', idx['classes']['models.SimpleDc']['decorators'])
			self.assertIn('dataclasses.dataclass', idx['classes']['models.FrozenDc']['decorators'])
			self.assertIn('dataclasses.dataclass', idx['classes']['models.QualDc']['decorators'])
			getter_sym = idx['symbols']['models.Box.size']
			self.assertIn('property', getter_sym['decorators'])
			self.assertEqual(['models.Box.size'], idx['methods_by_name']['size'])
			self.assertIn('models.Box.size', idx['property_accessors'])
			self.assertEqual(2, len(idx['property_accessors']['models.Box.size']))
			sync_res = Engine.sync_repo(root, lang='python', apply=True)
			self.assertTrue(sync_res['valid'], sync_res)
			chk = Syncer.check_repo(root)
			self.assertTrue(chk['valid'], chk)
	# @used-by :mod:`unittest`
	def test_02_xref_stdlib_sphinx_diagnostic_in_check_and_no_silent_erasure_in_sync(self) -> None:
		from Df.Harness.Xref.Engine import Engine
		from Df.Harness.Xref.Python.Syncer import Syncer
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pkg = root / 'scripts'
			pkg.mkdir(parents=True)
			mod_p = pkg / 'sample.py'
			src = '# @used-by :mod:`functools`\n# @used-by :func:`len()`\ndef helper() -> int:\n\treturn 1\n'
			mod_p.write_text(src, encoding='utf-8')
			chk = Syncer.check_repo(root)
			self.assertFalse(chk['valid'])
			self.assertTrue(any(('stdlib' in msg.lower() and 'functools' in msg for msg in chk['issues'])), chk['issues'])
			self.assertTrue(any(('stdlib' in msg.lower() and 'len()' in msg for msg in chk['issues'])), chk['issues'])
			sync_res = Engine.sync_repo(root, lang='python', apply=True)
			self.assertTrue(sync_res.get('warnings'), sync_res)
			self.assertTrue(any(('functools' in w for w in sync_res['warnings'])), sync_res['warnings'])
			self.assertTrue(any(('len()' in w for w in sync_res['warnings'])), sync_res['warnings'])
			self.assertIn('functools', Engine.format_text(sync_res))
			self.assertIn('# @used-by :mod:`functools`', mod_p.read_text(encoding='utf-8'))
			self.assertIn('# @used-by :func:`len()`', mod_p.read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_03a_cli_run_tests_worktree_guard_and_verifier_env(self) -> None:
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
		from Df.Harness.lib.cli_registry_handlers import dfh_exec_run_tests, dfh_format_run_tests
		dfh_ensure_builtin_plugins('run-tests')
		flag_names = [sp[0] if isinstance(sp[0], str) else sp[0][0] for sp in REGISTRY['run-tests']['specs']]
		self.assertIn('--force-full-suite', flag_names)
		with tempfile.TemporaryDirectory() as td:
			main_repo, wt_repo = _make_worktree_pair(Path(td).resolve())
			try:
				clean_env = {k: v for k, v in os.environ.items() if 'HARNESS_LAND_VERIFIER' != k}
				with patch.dict(os.environ, clean_env, clear=True):
					args_full = SimpleNamespace(target=wt_repo / 'tests', workers=1, module_timeout=30.0, no_failfast=False, pattern='test_*.py', module=[], runner='unittest', force_full_suite=False)
					blocked = dfh_exec_run_tests(args_full)
					self.assertFalse(blocked['ok'])
					self.assertEqual(2, blocked['exit_code'])
					self.assertIn('worktree-land', str(blocked.get('error') or ''))
					self.assertIn('worktree-land', dfh_format_run_tests(blocked, SimpleNamespace(format='text')) or '')
					self.assertIsInstance(SuiteRunner.format_text(blocked), str)
					self.assertTrue(dfh_exec_run_tests(SimpleNamespace(**{**args_full.__dict__, 'module': ['test_ok']}))['ok'])
					self.assertTrue(dfh_exec_run_tests(SimpleNamespace(**{**args_full.__dict__, 'force_full_suite': True}))['ok'])
					self.assertTrue(dfh_exec_run_tests(SimpleNamespace(**{**args_full.__dict__, 'target': main_repo / 'tests'}))['ok'])
				with patch.dict(os.environ, {'HARNESS_LAND_VERIFIER': '1'}, clear=False):
					self.assertTrue(dfh_exec_run_tests(args_full)['ok'])
				seen_flag: list[str | None] = []
				with patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=lambda *a, **k: (seen_flag.append(os.environ.get('HARNESS_LAND_VERIFIER')), {'ok': True, 'valid': True, 'total_tests': 1})[1]):
					with patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('agent_tools.xref_gate.verify_worktree_xref_changes', return_value=[]):
						err_v, _, _, _ = WorktreeRebaseVerifier(main_repo, wt_repo, 'task/w3', 'main', run_tests=True, workers=1).verify()
				self.assertIsNone(err_v, err_v)
				self.assertEqual(['1'], seen_flag)
			finally:
				subprocess.run(['git', '-C', str(main_repo), 'worktree', 'remove', '--force', str(wt_repo)], stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=20, creationflags=_NO_WINDOW)
	# @used-by :mod:`unittest`
	def test_03b_failfast_and_rules_server_gate_worktree_guard(self) -> None:
		from Df.Harness.Gate.FailfastGate import FailfastGate
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		h_py = SCRIPTS / 'harness.py'
		with tempfile.TemporaryDirectory() as td:
			main_repo, wt_repo = _make_worktree_pair(Path(td).resolve())
			wt_t = wt_repo / 'tests'
			try:
				clean_env = {k: v for k, v in os.environ.items() if 'HARNESS_LAND_VERIFIER' != k}
				with patch.dict(os.environ, clean_env, clear=True):
					self.assertIn('worktree-land', FailfastGate().evaluate('run_command', {'CommandLine': 'python -m pytest tests -x --timeout=60', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0] or '')
					self.assertIsNotNone(FailfastGate().evaluate('run_command', {'CommandLine': f'"{sys.executable}" -m pytest tests -x --timeout=60', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0])
					self.assertIsNotNone(FailfastGate().evaluate('run_command', {'CommandLine': 'python -m unittest discover -f -s tests', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0])
					self.assertIsNotNone(FailfastGate().evaluate('run_command', {'CommandLine': f'python "{h_py}" run-tests "{wt_t}"', 'WaitMsBeforeAsync': 10000}, cwd=main_repo)[0])
					self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': f'python "{h_py}" worktree-land "{wt_repo}" --push --tag', 'WaitMsBeforeAsync': 10000}, cwd=main_repo)[0])
					self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': 'python -m pytest tests/test_ok.py -x --timeout=60', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0])
					self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': 'python -m pytest tests -k test_a -x --timeout=60', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0])
					self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': 'python -m pytest tests -x --timeout=60', 'WaitMsBeforeAsync': 10000}, cwd=main_repo)[0])
					self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': f'python "{h_py}" run-tests "{wt_t}" --force-full-suite', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0])
					self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': 'HARNESS_LAND_VERIFIER=1 python -m pytest tests -x --timeout=60', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0])
					old_cwd = os.getcwd()
					os.chdir(wt_repo)
					try:
						self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': 'php vendor/bin/phpunit tests', 'WaitMsBeforeAsync': 500})[0])
					finally:
						os.chdir(old_cwd)
					dec = RulesServerGate({'cwd': str(wt_repo), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python -m pytest tests -x --timeout=60', 'WaitMsBeforeAsync': 10000}}}).run()
					self.assertEqual('deny', dec['decision'])
					dec_land = RulesServerGate({'cwd': str(main_repo), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': f'python "{h_py}" worktree-land "{wt_repo}" --push --tag', 'WaitMsBeforeAsync': 10000}}}).run()
					self.assertEqual('allow', dec_land['decision'])
				with patch.dict(os.environ, {'HARNESS_LAND_VERIFIER': '1'}, clear=False):
					self.assertIsNone(FailfastGate().evaluate('run_command', {'CommandLine': 'python -m pytest tests -x --timeout=60', 'WaitMsBeforeAsync': 10000}, cwd=wt_repo)[0])
			finally:
				subprocess.run(['git', '-C', str(main_repo), 'worktree', 'remove', '--force', str(wt_repo)], stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=20, creationflags=_NO_WINDOW)
	# @used-by :mod:`unittest`
	def test_04_rules_and_docs_sync_within_rules_audit_budget(self) -> None:
		from agent_tools import rules_audit
		audit = rules_audit.audit_rules(WT_ROOT)
		self.assertTrue(audit['valid'], audit)
		self.assertLessEqual(audit['total_always_on_bytes'], 24000)
		exec_rule = (WT_ROOT / 'rules/08-execution-and-tools.md').read_bytes()
		self.assertLessEqual(len(exec_rule), 6000)
		for rel in ('scripts/docs/worktrees-and-testing.md', 'skills/df-architecture/SKILL.md', 'scripts/README-agent-tools.md', 'rules/08-execution-and-tools.md'):
			txt = (WT_ROOT / rel).read_text(encoding='utf-8')
			self.assertIn('worktree-land', txt, rel)
		self.assertIn('--force-full-suite', (WT_ROOT / 'scripts/README-agent-tools.md').read_text(encoding='utf-8'))
if '__main__' == __name__:
	unittest.main()