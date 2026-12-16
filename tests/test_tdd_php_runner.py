# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import sys
import unittest
_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS_DIR))
from Df.Harness.Gate.FailfastGate import FailfastGate
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
# 2026-12-16 "Support php vendor/bin/phpunit in CommandInspector and FailfastGate": https://github.com/dmitry-ai/harness/issues/755
class TddPhpRunnerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_evaluator_full_green_after_php_vendor_bin_phpunit(self) -> None:
		wt_root = Path(__file__).resolve().parents[1]
		events = [
			EventsExtractor.build_file_write_event(1, wt_root / 'tests/test_tdd_php_runner.py', non_executable=False),
			EventsExtractor.build_command_event(2, 'php vendor/bin/phpunit --stop-on-failure tests/test_tdd_php_runner.py', ['Command exited with code 1.\nFAILURES!'], cwd=wt_root),
			EventsExtractor.build_file_write_event(3, wt_root / 'scripts/Df/Harness/Tdd/CommandInspector.py', non_executable=False),
			EventsExtractor.build_command_event(4, 'php vendor/bin/phpunit --stop-on-failure tests', ['Command exited with code 0.\nOK (1 test, 4 assertions)'], cwd=wt_root),
		]
		res = Evaluator(events).evaluate()
		self.assertTrue(res['verified'], res)
		self.assertEqual(4, next(iter(res['scopes'].values()))['last_full_green_step'])
	# @used-by :mod:`unittest`
	def test_failfast_gate_detects_missing_stop_on_failure_on_php_phpunit(self) -> None:
		miss = FailfastGate.missing_failfast_flag('php vendor/bin/phpunit tests')
		self.assertIsNotNone(miss)
		self.assertEqual('phpunit', miss[0])
		self.assertEqual('--stop-on-failure', miss[1])
		self.assertIsNone(FailfastGate.missing_failfast_flag('php vendor/bin/phpunit --stop-on-failure tests'))
		deny, ov = FailfastGate().evaluate('run_command', {'CommandLine': 'php vendor/bin/phpunit tests', 'WaitMsBeforeAsync': 500})
		self.assertIsNone(deny)
		self.assertIsNotNone(ov)
		self.assertIn('--stop-on-failure', ov['CommandLine'])
		self.assertEqual(10000, ov['WaitMsBeforeAsync'])
	# @used-by :mod:`unittest`
	def test_php_inline_or_non_runner_scripts_stay_unmatched(self) -> None:
		for cmd in ('php -r "vendor/bin/phpunit"', 'php script.php tests'):
			info = CommandInspector(cmd).classify_test_command()
			self.assertFalse(info['is_test_cmd'], msg=cmd)
			self.assertFalse(info['is_full_suite'], msg=cmd)
	# @used-by :mod:`unittest`
	def test_php_wrapper_phpunit_directory_is_full_suite(self) -> None:
		for cmd in (
			'php "C:/repo/vendor/bin/phpunit" --stop-on-failure "C:/repo/app/design/Test"',
			'php -d memory_limit=2G vendor/bin/phpunit --stop-on-failure tests',
		):
			info = CommandInspector(cmd).classify_test_command()
			self.assertTrue(info['is_test_cmd'], msg=cmd)
			self.assertTrue(info['is_full_suite'], msg=cmd)
			self.assertTrue(info['ordinary_full_suite'], msg=cmd)
		for cmd in (
			'php vendor/bin/phpunit --filter Foo tests',
			'php vendor/bin/phpunit tests/Unit/EmailInlineCssTest.php',
		):
			info = CommandInspector(cmd).classify_test_command()
			self.assertTrue(info['is_test_cmd'], msg=cmd)
			self.assertFalse(info['is_full_suite'], msg=cmd)
if '__main__' == __name__:
	unittest.main()
