# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.PowerShellBuiltinTokenFilter import PowerShellBuiltinTokenFilter
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
import tempfile
import unittest
# 2026-12-31
# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
# https://github.com/dmitry-ai/harness/issues/1523
class T218(unittest.TestCase):
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for tok in ('$null', '$NULL', '${null}', '/dev/null', 'nul', '&1'):
			self.assertTrue(PowerShellBuiltinTokenFilter.is_null_sink(tok, '', 'word'), tok)
		self.assertTrue(PowerShellBuiltinTokenFilter.is_null_sink('$null', 'double', 'word'))
		self.assertFalse(PowerShellBuiltinTokenFilter.is_null_sink('$null', 'single', 'word'))
		self.assertFalse(PowerShellBuiltinTokenFilter.is_null_sink('${null}', 'single', 'word'))
		for non_null in ('$false', '$true', '$OFS', '$LASTEXITCODE', '$_', '$PSItem', '$PID', '$IsWindows', '$ErrorActionPreference', '$?', '$$', '$^'):
			self.assertFalse(PowerShellBuiltinTokenFilter.is_null_sink(non_null, '', 'word'), non_null)
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for cmd in ('echo hi > $null', 'echo hi > ${null}', 'echo hi 2>$NULL'):
				self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
				self.assertEqual([], ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=root), cmd)
			self.assertEqual([root / '$null'], ShellWriteTargetInspector.concrete_write_targets("echo hi > '$null'", cwd=root))
			for cmd in ('Set-Content -Value $false scripts/a.py', 'Set-Content -NoNewline:$false -Value $true scripts/a.py', 'Set-Content -Encoding UTF8 -ErrorAction SilentlyContinue -Value $_ scripts/a.py', 'Out-File -InputObject $_ -Encoding utf8 scripts/a.py', 'Copy-Item -ErrorAction SilentlyContinue src.py scripts/a.py', 'Set-Content -LP scripts/a.py -Value $false'):
				self.assertEqual([root / 'scripts/a.py'], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
				self.assertEqual([], ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=root), cmd)
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self.assertEqual([root / 'scripts/a.py'], ShellWriteTargetInspector.concrete_write_targets('$OFS = "scripts/a.py"; echo pwn > $OFS', cwd=root))
			fail_closed = (
				'$OFS = (Join-Path scripts a.py); echo pwn > $OFS',
				'$LASTEXITCODE = (Join-Path scripts a.py); tee $LASTEXITCODE',
				'echo hi > $false',
				'echo hi > $true',
				'Set-Content -NoNewline $false scripts/a.py',
				'Set-Content $_ x',
				'$files | Set-Content -Path { $_ } -Value x',
				'$files | Out-File -FilePath { $PSItem }',
				"Set-Content -Path { 'scripts/a.py' } -Value x",
				'$files |\nif ($true) { Set-Content $_ x }',
				'if ($true) { $files | if ($true) { Set-Content $_ x } }',
			)
			for cmd in fail_closed:
				self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=root), cmd)
			inv = [i for i in CommandParser.parse_all('$files | Set-Content -Path { $_ } -Value x') if 'set-content' == i.executable][0]
			self.assertTrue(bool(ShellWriteTargetInspector.unresolved_targets_for_invocation(inv)))
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertFalse(PowerShellBuiltinTokenFilter.is_null_sink('& get_path', '', 'subshell'))
		self.assertFalse(PowerShellBuiltinTokenFilter.is_null_sink('& get_path', '', 'scriptblock'))
		self.assertFalse(PowerShellBuiltinTokenFilter.is_null_sink('&evil.py', 'single', 'word'))
		self.assertFalse(PowerShellBuiltinTokenFilter.is_null_sink('&evil.py', 'double', 'word'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for cmd in ("Set-Content -Path '&evil.py' -Value x", "echo hi > '&evil.py'"):
				self.assertEqual([root / '&evil.py'], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
			for cmd in ("Set-Content scripts/evil.py '-Path:ꘖ/data/scratch/ok.txt'", "Set-Content -Value '-Path:ꘖ/data/scratch/ok.txt' scripts/evil.py", "Out-File -InputObject '-FilePath:ꘖ/data/scratch/ok.txt' scripts/evil.py", "Copy-Item -Filter '-Destination:ꘖ/data/scratch/ok.txt' src.py scripts/evil.py", 'Set-Content -Val ꘖ/data/scratch/ok.txt scripts/evil.py', "Set-Content 'ꘖ/data/scratch/ok.txt' -Pat scripts/evil.py", 'Copy-Item -Dest scripts/evil.py src.py', 'Out-File -Enc utf8 scripts/evil.py', "Set-Content -Value 'a', 'b' scripts/evil.py", "Copy-Item -Path src.py -Exclude 'a', 'b' scripts/evil.py"):
				self.assertEqual([root / 'scripts/evil.py'], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
				self.assertEqual([], ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=root), cmd)
			self.assertEqual([root / '-Value'], ShellWriteTargetInspector.concrete_write_targets("Set-Content '-Value' scripts/evil.py", cwd=root))
			self.assertEqual([root / '-Encoding'], ShellWriteTargetInspector.concrete_write_targets("Set-Content '-Encoding' 'hi'", cwd=root))
			for cmd in ('Set-Content -Path (& get_path) -Value x', "Set-Content (& $fn) 'pwn'", 'Set-Content -Path { & get_path } -Value x', 'Set-Content -Path:{ $_ } -Value x', 'Set-Content -UnknownFlag x scripts/evil.py', 'Set-Content @params'):
				self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=root), cmd)
	# 2026-12-31
	# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
	# https://github.com/dmitry-ai/harness/issues/1523
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for cmd in ("Set-Content ꘖ/data/scratch/ok.txt, scripts/evil.py 'hi'", "Set-Content ꘖ/data/scratch/ok.txt , scripts/evil.py 'hi'", "Add-Content ꘖ/data/scratch/ok.txt, scripts/evil.py 'hi'"):
				self.assertEqual([root / 'ꘖ/data/scratch/ok.txt', root / 'scripts/evil.py'], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
				self.assertEqual([], ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=root), cmd)
			self.assertEqual([root / '@literal.py'], ShellWriteTargetInspector.concrete_write_targets("Set-Content -Path '@literal.py' -Value x", cwd=root))
			for cmd in ("Set-Content @('ꘖ/data/scratch/ok.txt', 'scripts/evil.py') 'hi'", "Set-Content -Path @('ꘖ/data/scratch/ok.txt', 'scripts/evil.py') -Value 'hi'", "Set-Content -Path:@('ꘖ/data/scratch/ok.txt', 'scripts/evil.py') -Value 'hi'"):
				self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=root), cmd)
	# 2027-01-02
	# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
	# https://github.com/dmitry-ai/harness/issues/1712
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			v3 = Path(td).resolve() / 'v3'
			store = Path(td).resolve() / 'store'
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			store.mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/environments.json').write_text('{"environments":{"local":{"root_dir":"' + store.as_posix() + '"}}}\n', encoding='utf-8')
			self.assertEqual(store.resolve(), ShellWriteTargetInspector._ShellWriteTargetInspector__store_from_env_json(v3))
if '__main__' == __name__:
	unittest.main()