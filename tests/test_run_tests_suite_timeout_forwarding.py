# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Forward --suite-timeout through run-tests CLI and SuiteRunner": https://github.com/dmitry-ai/harness/issues/907
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import argparse
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.__dict__['path']:
	sys.__dict__['path'].insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class RunTestsSuiteTimeoutForwardingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_run_tests_cli_and_suite_runner_forward_suite_timeout(self) -> None:
		from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
		from agent_tools.suite_runner import run_test_suite
		parser = argparse.ArgumentParser()
		sub = parser.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='run-tests'))
		parsed_def = parser.parse_args(['run-tests', '--module', 'test_a'])
		self.assertIsNone(parsed_def.suite_timeout)
		parsed_opt = parser.parse_args(['run-tests', '--module', 'test_a', '--suite-timeout', '2400'])
		self.assertEqual(2400.0, parsed_opt.suite_timeout)
		seen_cli: list[dict] = []
		with patch('agent_tools.suite_runner.run_test_suite', side_effect=lambda *a, **kw: (seen_cli.append(dict(kw)) or {'exit_code': 0, 'ok': True})):
			cli_registry_handlers.dfh_exec_run_tests(parsed_def)
			cli_registry_handlers.dfh_exec_run_tests(parsed_opt)
		self.assertIsNone(seen_cli[0]['suite_timeout'])
		self.assertEqual(2400.0, seen_cli[1]['suite_timeout'])
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			tdir.mkdir()
			(tdir / 'test_a.py').write_text('import unittest\nclass A(unittest.TestCase):\n\tdef test_1(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			seen_suite: list[float | None] = []
			# @used-by :meth:`RunTestsSuiteTimeoutForwardingTests.test_01_run_tests_cli_and_suite_runner_forward_suite_timeout()`
			def _fake_run_for_suite(*_a, **kw) -> dict:
				seen_suite.append(kw.get('suite_timeout'))
				return {'cancelled_modules': 0, 'elapsed': 0.05, 'exit_code': 0, 'failed_modules': 0, 'failfast': True, 'module_durations': {'test_a': 0.05}, 'module_timeout': 300.0, 'ok': True, 'passed_modules': 1, 'results': [], 'runner': 'pytest', 'scheduled_order': ['test_a.py'], 'skipped_tests': 0, 'tests_dir': str(tdir), 'timed_out_modules': 0, 'total_modules': 1, 'total_tests': 1, 'workers': 1}
			with patch('Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.resolve_runner_mode', return_value='pytest'), patch.object(PytestWorkstealRunner, 'run_for_suite', side_effect=_fake_run_for_suite), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record'):
				res_direct = SuiteRunner(tdir, workers=1, modules=['test_a'], suite_timeout=1950.0).run()
				res_facade = run_test_suite(tdir, workers=1, modules=['test_a'], suite_timeout=2100.0)
			self.assertTrue(res_direct['ok'])
			self.assertTrue(res_facade['ok'])
			self.assertEqual([1950.0, 2100.0], seen_suite)
if '__main__' == __name__:
	unittest.main()
