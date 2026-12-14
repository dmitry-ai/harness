# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Add BrowserShortcutAudit Specification to CdpBypassGate to block unsafe Windows shortcut mutations": https://github.com/dmitry-ai/harness/issues/737
from __future__ import annotations
from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
from Df.Harness.Git.BrowserShortcutAudit import BrowserShortcutAudit
from Df.Harness.Git.ShellInspector import ShellInspector
class BrowserShortcutAuditTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_blocks_load_extension_and_disable_switch_in_shortcut_save(self) -> None:
		cmd = '\n'.join([
			'$sh = New-Object -ComObject WScript.Shell',
			'$sc = $sh.CreateShortcut("C:\\Users\\dfedi\\OneDrive\\Desktop\\4.lnk")',
			'$sc.Arguments = "--disable-features=DisableLoadExtensionCommandLineSwitch --load-extension=C:\\ext"',
			'$sc.Save()',
		])
		hits = BrowserShortcutAudit(cmd).detect()
		self.assertTrue(hits)
		self.assertTrue(any(('--load-extension' in h for h in hits)))
		err = CdpBypassGate().check('run_command', {'CommandLine': cmd})
		self.assertIsNotNone(err)
		self.assertIn('MAX_PATH', err)
	# @used-by :mod:`unittest`
	def test_02_blocks_user_agent_flag_and_max_path_target_overflow(self) -> None:
		ua_cmd = '$sc = $sh.CreateShortcut("C:\\Desktop\\0.lnk"); $sc.Arguments = "--user-agent=Chrome/159"; $sc.Save()'
		self.assertTrue(BrowserShortcutAudit(ua_cmd).detect())
		long_args = '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled --profile-directory="Profile 5" ' + ('--flag=' + 'a' * 120)
		overflow_cmd = f'$sc = $sh.CreateShortcut("C:\\Desktop\\4.lnk"); $sc.Arguments = \'{long_args}\'; $sc.Save()'
		hits = BrowserShortcutAudit(overflow_cmd).detect()
		self.assertTrue(hits)
		self.assertTrue(any(('259' in h for h in hits)))
		self.assertIsNotNone(CdpBypassGate().check('run_command', {'CommandLine': overflow_cmd}))
	# @used-by :mod:`unittest`
	def test_03_allows_readonly_shortcut_inspection_and_short_clean_repair(self) -> None:
		read_cmd = '$sh = New-Object -ComObject WScript.Shell; $sc = $sh.CreateShortcut("C:\\Desktop\\4.lnk"); Write-Output $sc.Arguments'
		self.assertEqual([], BrowserShortcutAudit(read_cmd).detect())
		self.assertIsNone(CdpBypassGate().check('run_command', {'CommandLine': read_cmd}))
		clean_args = '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled --profile-directory="Profile 5" --remote-debugging-port=9222 --user-data-dir="C:\\ChromeU"'
		repair_cmd = f'$sh = New-Object -ComObject WScript.Shell\n$sc = $sh.CreateShortcut("C:\\Desktop\\4.lnk")\n$sc.Arguments = \'{clean_args}\'\n$sc.Save()'
		self.assertEqual([], BrowserShortcutAudit(repair_cmd).detect())
		self.assertEqual([], ShellInspector().prohibited_shortcut_mutation_commands(repair_cmd))
		self.assertIsNone(CdpBypassGate().check('run_command', {'CommandLine': repair_cmd}))
	# @used-by :mod:`unittest`
	def test_04_handles_explicit_target_path_and_non_shortcut_commands(self) -> None:
		short_app = '$sc = $sh.CreateShortcut("C:\\Desktop\\app.lnk"); $sc.TargetPath = "C:\\app\\tool.exe"; $sc.Arguments = "--ok"; $sc.Save()'
		self.assertEqual([], BrowserShortcutAudit(short_app).detect())
		long_app = '$sc = $sh.CreateShortcut("C:\\Desktop\\app.lnk"); $sc.TargetPath = "C:\\app\\tool.exe"; $sc.Arguments = "' + ('x' * 250) + '"; $sc.Save()'
		self.assertTrue(BrowserShortcutAudit(long_app).detect())
		self.assertEqual([], BrowserShortcutAudit('git --no-optional-locks status -s').detect())
	# @used-by :mod:`unittest`
	def test_05_catches_multi_assignment_append_setarguments_and_exempts_sanctioned_runner(self) -> None:
		batch = '$s1 = $sh.CreateShortcut("a.lnk"); $s1.Arguments = "--ok"; $s1.Save(); $s2 = $sh.CreateShortcut("b.lnk"); $s2.Arguments = "--user-data-dir=C:\\U ' + ('a' * 195) + '"; $s2.Save()'
		self.assertTrue(BrowserShortcutAudit(batch).detect())
		append_cmd = '$sc = $sh.CreateShortcut("a.lnk"); $sc.Arguments = "--remote-debugging-port=9222 "; $sc.Arguments += "' + ('b' * 180) + '"; $sc.Save()'
		self.assertTrue(BrowserShortcutAudit(append_cmd).detect())
		com_cmd = '$lnk.SetArguments("--user-data-dir=C:\\U ' + ('c' * 195) + '")'
		self.assertTrue(BrowserShortcutAudit(com_cmd).detect())
		sanctioned = 'python "C:/work/research/provision/code/AI/harness/scripts/harness.py" answer-check C:/proj --reason "CreateShortcut .lnk .Save() --load-extension"'
		self.assertEqual([], BrowserShortcutAudit(sanctioned).detect())
	# @used-by :mod:`unittest`
	def test_06_blocks_chained_sanctioned_runner_bypass_and_counts_powershell_backslashes(self) -> None:
		chained = 'python harness.py git-read status; $sc = $sh.CreateShortcut("C:\\Desktop\\4.lnk"); $sc.Arguments = "--load-extension=C:\\ext"; $sc.Save()'
		self.assertTrue(BrowserShortcutAudit(chained).detect())
		bs_cmd = '$sc = $sh.CreateShortcut("C:\\Desktop\\4.lnk"); $sc.TargetPath = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"; $sc.Arguments = "--user-data-dir=C:\\a\\b\\c\\d\\e\\f ' + ('x' * 175) + '"; $sc.Save()'
		hits = BrowserShortcutAudit(bs_cmd).detect()
		self.assertTrue(hits)
		self.assertTrue(any(('259' in h for h in hits)))
if '__main__' == __name__:
	unittest.main()