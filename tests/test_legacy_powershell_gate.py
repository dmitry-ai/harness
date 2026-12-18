# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity":
# https://github.com/dmitry-ai/harness/issues/778
from __future__ import annotations
from pathlib import Path
import sys
import unittest
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / 'scripts') not in sys.path:
	sys.path.insert(0, str(REPO_ROOT / 'scripts'))
from agent_tools.gates import legacy_powershell
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.LegacyPowerShellGate import LegacyPowerShellGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesAuditor import RulesAuditor
class LegacyPowerShellGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_denies_explicit_and_standard_wrapped_legacy_powershell(self) -> None:
		gate = LegacyPowerShellGate()
		for blocked in (
			'powershell -NoProfile -Command "1+1"',
			'powershell.exe -File script.ps1',
			'powershell_ise',
			'powershell_ise.exe',
			r'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -c 1',
			'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -c 1',
			'& powershell.exe -c 1',
			'cmd /c powershell.exe',
			'cmd.exe /d /c "powershell.exe -NoProfile"',
			'cmd /k powershell -c 1',
			'cmd /r powershell.exe',
			'cmd /c "echo ok & powershell.exe"',
			'cmd /c "echo ok && powershell.exe"',
			'cmd /c "echo ok | powershell.exe"',
			'cmd /c "call powershell.exe"',
			'cmd /c "start /b /wait powershell.exe"',
			'cmd /c start "" powershell.exe',
			'cmd /c start "Title" powershell.exe',
			r'cmd /d /c "C:\Program Files\PowerShell\7\pwsh.exe" -NoProfile -c powershell.exe',
			'cmd /c start /b pwsh -c powershell.exe',
			r'start "" "C:\Program Files\PowerShell\7\pwsh.exe" -NoProfile -c powershell.exe',
			r'cmd /c start "" "C:\Program Files\PowerShell\7\pwsh.exe" -NoProfile -c powershell.exe',
			r'cmd /c start /b "" "C:\Program Files\PowerShell\7\pwsh.exe" -NoProfile -c powershell.exe',
			r'cmd /c start /b "Title" "C:\Program Files\PowerShell\7\pwsh.exe" -c powershell.exe',
			r'start "" "C:\Program Files\Git\bin\bash.exe" -c powershell.exe',
			r'cmd /c start "" "C:\Program Files\Git\bin\bash.exe" -c powershell.exe',
			"cmd /c 'powershell.exe'",
			r"cmd /c 'C:\Program Files\PowerShell\7\pwsh.exe' -c powershell.exe",
			'cmd /c pwsh -c \'Write-Output "a"; powershell.exe\'',
			'cmd /c bash -c \'echo "hi" && powershell.exe\'',
			'cmd /c bash -c \'echo "hi" || powershell.exe\'',
			'cmd /c bash -c \'echo "hi" | powershell.exe\'',
			'cmd /c pwsh -NoProfile -c \'Write-Output "hi" && powershell.exe\'',
			'cmd /c pwsh -NoProfile -c \'Write-Output "hi" | Out-Null; powershell.exe\'',
			'cmd /c pwsh -NoProfile -c \'Write-Output "hi"; & powershell.exe\'',
			'cmd /c start "" "C:\\Program Files\\PowerShell\\7\\pwsh.exe" -c \'Write-Output "hi" && powershell.exe\'',
			'cmd /c pwsh -c \'Write-Output "it\'\'s" && powershell.exe\'',
			'cmd /c bash -c "echo \\"hi\\" && powershell.exe"',
			'cmd /c "echo \'hi & powershell.exe & echo ok\'"',
			'C:powershell.exe',
			'C:pwsh.exe -c powershell.exe',
			'cmd /c C:cmd.exe /c powershell.exe',
			'pwsh -NoProfile -Command "powershell.exe"',
			'pwsh -c powershell',
			'pwsh -c:powershell.exe',
			'pwsh -CommandWithArgs powershell.exe',
			'pwsh -cwa powershell.exe',
			'pwsh -NoProfile -Command { powershell.exe }',
			r'pwsh -WorkingDirectory C:\ -c powershell.exe',
			'bash -c "powershell.exe"',
			"bash -lc 'powershell -c 1'",
			'bash -ec powershell.exe',
			'bash --rcfile /dev/null -c powershell.exe',
			'sh -c powershell',
			'zsh -c powershell.exe',
			'Start-Process powershell.exe',
			'Start-Process -NoNewWindow -FilePath powershell.exe',
			'Start-Process -Path powershell.exe',
			'Start-Process -PSPath powershell.exe',
			'Start-Process -FilePath:powershell.exe',
			'Start-Process -NoNewWindow -Wait -FilePath powershell.exe',
			'Start-Process -ArgumentList "-NoProfile" -FilePath powershell.exe',
			'Start-Process -WorkingDirectory C:\\ powershell.exe',
			'saps powershell.exe',
			'start powershell.exe',
			'start /b powershell.exe',
			'start "" powershell.exe',
			'& { powershell.exe }',
			'& { { echo ok }; & { powershell.exe } }',
			'. { powershell.exe }',
			'Invoke-Command -ScriptBlock { powershell.exe }',
			'icm { powershell.exe }',
		):
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': blocked}), f'Missed: {blocked}')
	# @used-by :mod:`unittest`
	def test_02_allows_pwsh_bash_and_non_executable_mentions(self) -> None:
		gate = LegacyPowerShellGate()
		for benign in (
			'pwsh -NoProfile -Command "Write-Output ok"',
			r'"C:\Program Files\PowerShell\7\pwsh.exe" -NoProfile -c "1+1"',
			r'"C:\tools\cygwin\bin\bash.exe" -lc "echo ok"',
			'echo powershell.exe',
			r'echo "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"',
			'git grep powershell',
			r'git --no-optional-locks grep WindowsPowerShell\v1.0',
			'C:/tools/git/cmd/git.exe status',
			r'cmd /c echo powershell.exe',
			r'cmd /c "echo ok; powershell.exe"',
			r'cmd /c "git grep WindowsPowerShell\v1.0"',
			r'cmd /c "C:\tools\git\cmd\git.exe grep WindowsPowerShell\v1.0"',
			r'cmd /c "dir Windows\System32\WindowsPowerShell\v1.0\powershell.exe"',
			r'cmd /c "if exist C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe echo yes"',
			'cmd /c start "my powershell.exe" notepad.exe',
			'cmd /c start "" notepad.exe',
			'Start-Process notepad.exe -ArgumentList powershell.exe',
			'Start-Process -FilePath notepad.exe -ArgumentList powershell.exe',
			'Start-Process -Wait notepad.exe',
			'pwsh -NoProfile -c "Write-Output powershell.exe"',
			'pwsh -File script.ps1 powershell.exe',
			"bash -c 'echo powershell.exe'",
			'bash -lc "true" powershell.exe',
			'{ echo powershell.exe }',
			'& { { powershell.exe } }',
			'pwsh -c { { powershell.exe } }',
			'cmd /c bash -c \'echo "ok; powershell.exe"\'',
			'cmd /c pwsh -c \'Write-Output "ok; powershell.exe"\'',
			'cmd /c echo \'ok "a" & powershell.exe & echo ok\'',
			'cmd /c echo \'"a" & powershell.exe & echo ok\'',
			'cmd /c bash -c "echo \\"ok; powershell.exe\\""',
		):
			self.assertIsNone(gate.check('run_command', {'CommandLine': benign}), f'False positive: {benign}')
		self.assertIsNone(gate.check('read_file', {'Path': r'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'}))
		self.assertIsNone(gate.check('run_command', {}))
	# @used-by :mod:`unittest`
	def test_03_registered_in_pre_tool_registry_and_shim_callable(self) -> None:
		entries = dict(PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertIn('legacy_powershell', entries)
		self.assertEqual(frozenset({'run_command'}), entries['legacy_powershell'])
		self.assertIn('legacy_powershell', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertEqual(LegacyPowerShellGate.NAME, legacy_powershell.NAME)
		self.assertEqual(LegacyPowerShellGate.PRIORITY, legacy_powershell.PRIORITY)
		self.assertIsNotNone(legacy_powershell.check('run_command', {'CommandLine': 'powershell.exe -c 1'}))
		self.assertIsNone(legacy_powershell.check('run_command', {'CommandLine': 'pwsh.exe -c 1'}))
	# @used-by :mod:`unittest`
	def test_04_rules_audit_rejects_unsafe_release_and_legacy_powershell_templates(self) -> None:
		unsafe_md = 'Run `gh release create 1.0.0 --title "" --notes ""` or `powershell.exe -NoProfile -c 1`.\n'
		hits = RulesAuditChecker.find_unsafe_templates(unsafe_md)
		self.assertEqual(2, len(hits))
		safe_md = 'Never run `powershell.exe -NoProfile` or `WindowsPowerShell` directly.\n'
		self.assertEqual([], RulesAuditChecker.find_unsafe_templates(safe_md))
		self.assertIsNotNone(RulesAuditor.check_shared_rule_edit('write_file', {'Path': str(REPO_ROOT / 'rules/sample.md'), 'Content': unsafe_md}))
		self.assertIsNone(RulesAuditor.check_shared_rule_edit('write_file', {'Path': str(REPO_ROOT / 'rules/sample.md'), 'Content': safe_md}))
	# @used-by :mod:`unittest`
	def test_05_no_hardcoded_legacy_powershell_paths_in_governed_dirs(self) -> None:
		for rel in ('rules', 'platforms', 'references'):
			for md in (REPO_ROOT / rel).rglob('*.md'):
				hits = RulesAuditChecker.find_unsafe_templates(md.read_text(encoding='utf-8'))
				self.assertEqual([], hits, f'{md}: {hits}')
	# @used-by :mod:`unittest`
	def test_06_depth_bound_terminates_without_recursion_error(self) -> None:
		gate = LegacyPowerShellGate()
		deep = ' '.join(['cmd /c'] * 12) + ' echo ok'
		self.assertIsNone(gate.check('run_command', {'CommandLine': deep}))
	# @used-by :mod:`unittest`
	def test_07_cmd_and_start_preserve_resolved_tokens_and_quoting(self) -> None:
		gate = LegacyPowerShellGate()
		for blocked in (
			r'$x = "powershell.exe"; cmd /c pwsh -c "Write-Output \"hi\"; $x"',
			'$x = \'echo "hi" && powershell.exe\'; cmd /c bash -c "$x"',
			r'$x = "powershell.exe"; start "" pwsh -c "$x"',
			'start \'\' pwsh -WorkingDirectory \'C:\\my dir\\\' -c powershell.exe',
			r'cmd /c pwsh -WorkingDirectory "C:\\" -c powershell.exe',
			r'cmd /c pwsh -WorkingDirectory "C:\Program Files\\" -c powershell.exe',
			'cmd /c pwsh -WorkingDirectory \'C:\\my dir\\\' -c powershell.exe',
			r'cmd /c bash --rcfile "foo\\" -c powershell.exe',
			'cmd /c pwsh -WorkingDirectory \'a b`\' -c powershell.exe',
			r'cmd /c pwsh -WorkingDirectory "a``" -c powershell.exe',
			r'cmd /c "start \"\" \"C:\Program Files\PowerShell\7\pwsh.exe\" -c powershell.exe"',
			'cmd /c @ powershell.exe',
			'cmd /c @pwsh -c powershell.exe',
			'cmd /c call "C:\\Program Files\\PowerShell\\7\\pwsh.exe" -c \'Write-Output "hi" && powershell.exe\'',
			'cmd /c start \'\' powershell.exe',
			'cmd /c start \'powershell.exe\' -c 1',
			'cmd /c start /b \'powershell.exe\' -NoProfile',
			'cmd /c start \'/b\' powershell.exe',
			'cmd /c start \'C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\' -c 1',
			'cmd /c start \'pwsh\' -c powershell.exe',
			'cmd /c start \'bash\' -c powershell.exe',
			'cmd /c call start \'powershell.exe\' -c 1',
			'start /b \'powershell.exe\' -c 1',
			'cmd /c @"powershell.exe" -c 1',
			'cmd /c @"pwsh.exe" -c powershell.exe',
			'cmd /c \'@powershell.exe\' -c 1',
			'cmd /c \'@\' powershell.exe',
			'cmd /c \'call\' powershell.exe',
			'cmd /c "call" powershell.exe',
			'cmd /c "@powershell.exe" -c 1',
			'cmd /c "@pwsh.exe" -c powershell.exe',
			'cmd /c "@start" /b powershell.exe',
			'cmd /c "@call" powershell.exe',
			'cmd /c "@" powershell.exe',
			'cmd /c "" powershell.exe',
			'cmd /c \'\' powershell.exe',
			r'cmd /c start "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -c 1',
			r'cmd /c start /b "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -c 1',
			'cmd /c start "powershell.exe" -c 1',
			'cmd /c start /b "powershell.exe" -NoProfile',
			'cmd /c start "pwsh" -c powershell.exe',
			'cmd /c start "bash" -c powershell.exe',
			'cmd /c call start "powershell.exe" -c 1',
			r'cmd /c start "/d" C:\ powershell.exe',
			'cmd /c start "/d" powershell.exe',
			'cmd /c start "/b" "/wait" powershell.exe',
			'cmd /c start "" "" powershell.exe',
			'cmd /c start \'\' \'\' powershell.exe',
			'$t = "My Title"; cmd /c start $t powershell.exe',
			'$t = " "; cmd /c start $t powershell.exe',
		):
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': blocked}), f'Missed: {blocked}')
		for benign in (
			r'cmd /c pwsh -c:"Write-Output \"ok; powershell.exe\""',
			'cmd /c pwsh -c:\'Write-Output "ok; powershell.exe"\'',
			r'cmd /c pwsh -c {Write-Output "ok; powershell.exe"}',
			'cmd /c pwsh -c { { powershell.exe } }',
			'cmd /c start "" ""',
			'cmd /c start \'my powershell.exe\' notepad.exe',
			'cmd /c "@ " powershell.exe',
			'cmd /c start "pwsh" notepad.exe',
			'cmd /c @"call" powershell.exe',
			'cmd /c @',
			'cmd /c',
		):
			self.assertIsNone(gate.check('run_command', {'CommandLine': benign}), f'False positive: {benign}')
if '__main__' == __name__:
	unittest.main()
