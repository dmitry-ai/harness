# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import sys
import unittest
from pathlib import Path
_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS_DIR))
from Df.Harness.Tdd.CommandInspector import CommandInspector
# 2026-12-13 "Recognize PowerShell build.ps1 test runs in CommandInspector": https://github.com/dmitry-ai/harness/issues/711
class TddBuildPs1RunnerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_build_ps1_with_colon_skip_tests_variants_is_not_classified_as_test(self) -> None:
		for flag in ('-SkipTests:$true', '-SkipTests:true', '-SkipTests:1'):
			cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\repo\\build.ps1" {flag}'
			info = CommandInspector(cmd).classify_test_command()
			self.assertFalse(info['is_test_cmd'], msg=flag)
			self.assertFalse(info['is_full_suite'], msg=flag)
		enabled = CommandInspector('pwsh -NoProfile "C:\\repo\\worktrees\\t1\\build.ps1" -SkipTests:$false').classify_test_command()
		self.assertTrue(enabled['is_test_cmd'])
		self.assertTrue(enabled['is_full_suite'])
	# @used-by :mod:`unittest`
	def test_build_ps1_with_skip_tests_is_not_classified_as_test(self) -> None:
		cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\repo\\build.ps1" -SkipTests'
		info = CommandInspector(cmd).classify_test_command()
		self.assertFalse(info['is_test_cmd'])
		self.assertFalse(info['is_full_suite'])
	# @used-by :mod:`unittest`
	def test_build_ps1_without_skip_tests_is_full_suite(self) -> None:
		cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\repo\\worktrees\\t1\\build.ps1" -VerifyOnly'
		info = CommandInspector(cmd).classify_test_command()
		self.assertTrue(info['is_test_cmd'])
		self.assertTrue(info['is_full_suite'])
		self.assertTrue(info['ordinary_full_suite'])
		self.assertIn('C:\\repo\\worktrees\\t1\\build.ps1', info['target_paths'])
	# @used-by :mod:`unittest`
	def test_non_executing_powershell_commands_mentioning_build_ps1_are_rejected(self) -> None:
		for cmd in (
			'powershell -NoProfile -Command Get-Content C:\\repo\\build.ps1',
			'powershell -NoProfile -c Test-Path .\\build.ps1',
			'powershell -NoProfile -File other.ps1 C:\\repo\\build.ps1',
		):
			info = CommandInspector(cmd).classify_test_command()
			self.assertFalse(info['is_test_cmd'], msg=cmd)
			self.assertFalse(info['is_full_suite'], msg=cmd)
if '__main__' == __name__:
	unittest.main()
