# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Isolate live shell probe working directory from workspace root":
# https://github.com/dmitry-ai/harness/issues/782
from __future__ import annotations
from pathlib import Path
import sys
import unittest
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / 'scripts') not in sys.path:
	sys.path.insert(0, str(REPO_ROOT / 'scripts'))
from agent_tools.gates import subprocess_hygiene
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.SubprocessHygienePreToolGate import SubprocessHygienePreToolGate
class SubprocessHygieneRunCommandNulTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_denies_reserved_device_name_redirects_on_run_command(self) -> None:
		gate = SubprocessHygienePreToolGate()
		for blocked in (
			'echo a >nul',
			'echo a 2>nul',
			'echo a >> nul',
			'echo a 1>NUL',
			'echo a > ./nul',
			'echo a > nul.txt',
			'echo a > "nul -c echo"',
			'echo a > con',
			'echo a > prn',
			'echo a > aux',
			'echo a > com1',
			'echo a > lpt9',
			'bash -c "echo a >nul"',
			"C:/tools/cygwin/bin/bash.exe -lc 'ls 2>NUL'",
			'pwsh -NoProfile -c "echo a >nul"',
			'cmd /c "echo a 2>nul"',
		):
			err = gate.check('run_command', {'CommandLine': blocked}, {})
			self.assertIsNotNone(err, f'Expected deny for: {blocked}')
			self.assertIn('SUBPROCESS-HYGIENE', str(err))
	# @used-by :mod:`unittest`
	def test_02_allows_safe_null_sinks_and_non_redirect_mentions(self) -> None:
		gate = SubprocessHygienePreToolGate()
		for allowed in (
			'bash -c "echo a >/dev/null 2>&1"',
			'pwsh -NoProfile -c "echo a > $null"',
			'pwsh -NoProfile -c "echo a | Out-Null"',
			'echo "nul"',
			'python -c "print(\'nul\')"',
			'git --no-optional-locks status 2>&1',
			'echo ok > output.txt',
			'echo ok > nullable.txt',
		):
			err = gate.check('run_command', {'CommandLine': allowed}, {})
			self.assertIsNone(err, f'Unexpected deny for {allowed}: {err}')
	# @used-by :mod:`unittest`
	def test_03_registry_wiring_and_non_waivable_policy(self) -> None:
		expected_tools = frozenset({'write_file', 'edit_file', 'run_command'})
		self.assertEqual(expected_tools, SubprocessHygienePreToolGate.TOOLS)
		self.assertEqual(expected_tools, subprocess_hygiene.TOOLS)
		self.assertEqual(expected_tools, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['subprocess_hygiene'])
		self.assertIn('subprocess_hygiene', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		names = [g['name'] for g in PreToolRegistry.discover(tool_name='run_command')]
		self.assertIn('SUBPROCESS-HYGIENE-GATE', names)
		res = PreToolRegistry().run('run_command', {'CommandLine': 'echo a >nul'}, {}, record_stall=False)
		self.assertEqual('deny', res['decision'])
		self.assertIn('SUBPROCESS-HYGIENE-GATE', res['reason'])
	# @used-by :mod:`unittest`
	def test_04_arch_protocol_enforces_scratch_temporary_directory(self) -> None:
		text = (REPO_ROOT / 'agents/arch-protocol.md').read_text(encoding='utf-8')
		self.assertIn('TemporaryDirectory', text)
		self.assertIn('\ua616/data/scratch', text)
	# @used-by :mod:`unittest`
	def test_05_r1_audit_vectors_fd_dups_quoted_pwsh_and_python_subprocess(self) -> None:
		gate = SubprocessHygienePreToolGate()
		for blocked in (
			'>nul',
			'FOO=1 >nul',
			'echo a &>nul',
			'echo a &>>nul',
			'echo a >|nul',
			'echo a 2>|nul',
			'echo a 1>|nul',
			'echo a >&nul',
			'echo a > C:nul',
			'echo a > nul:stream',
			'(echo a >nul)',
			'echo $(echo a >nul)',
			'& { echo a >nul }',
			'bash -c ">nul"',
			'pwsh -NoProfile -c echo ">nul"',
			'pwsh -NoProfile -c Write-Output "echo a >nul"',
			'$s = ">nul"; pwsh -NoProfile -c echo $s',
			'$r = ">nul"; cmd /c echo a $r',
			'python -c "import subprocess; subprocess.run([\'C:/tools/cygwin/bin/bash.exe\', \'-c\', \'echo a >nul\'])"',
			'python -c "import subprocess; subprocess.run([\'C:/tools/cygwin/bin/bash.exe\'], input=\'echo a >nul\', text=True)"',
			'python -c "import subprocess; subprocess.run([\'pwsh\', \'-Command\', \'-\'], input=b\'echo a >nul\')"',
			'python -c "import os; os.system(\'echo a 2>nul\')"',
		):
			err = gate.check('run_command', {'CommandLine': blocked}, {})
			self.assertIsNotNone(err, f'Expected deny for: {blocked}')
		for allowed in (
			'pwsh -NoProfile -c \'Write-Output "echo a >nul"\'',
			'pwsh -NoProfile -File script.ps1',
			'echo 2>&1 nul',
			'grep 2>&1 aux.py',
			'echo 1>&2 con',
			'echo a >&2',
			'echo a >&-',
		):
			err = gate.check('run_command', {'CommandLine': allowed}, {})
			self.assertIsNone(err, f'Unexpected deny for {allowed}: {err}')
		from Df.Harness.Gate.LegacyPowerShellGate import LegacyPowerShellGate
		for legacy_blocked in (
			'pwsh -NoProfile -c "Write-Output hi;" powershell.exe',
			'$x = "powershell.exe"; pwsh -NoProfile -c $x -NoProfile',
		):
			self.assertIsNotNone(LegacyPowerShellGate().check('run_command', {'CommandLine': legacy_blocked}, {}), legacy_blocked)
	# @used-by :mod:`unittest`
	def test_06_lazy_ast_import_preserves_cold_start_budget_on_python_inline_code(self) -> None:
		import subprocess
		scripts_dir = str(REPO_ROOT / 'scripts')
		code = (
			'import sys\n'
			f'sys.path.insert(0, {scripts_dir!r})\n'
			'from Df.Harness.Gate.SubprocessHygienePreToolGate import SubprocessHygienePreToolGate\n'
			'err = SubprocessHygienePreToolGate().check("run_command", {"CommandLine": "python -c \\"print(4879*3589)\\""}, {})\n'
			'assert err is None, err\n'
			'assert "ast" not in sys.modules, "ast must stay lazy on plain python -c"\n'
		)
		proc = subprocess.run([sys.executable, '-c', code], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr)
if '__main__' == __name__:
	unittest.main()