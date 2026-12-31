# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Gate.LiteralUnicodeFixer import LiteralUnicodeFixer
from Df.Harness.lib import cli_registry_defs
import tempfile
import unittest
# 2026-12-31
# "Add unicode-literal-fix CLI via LiteralUnicodeFixer": https://github.com/dmitry-ai/harness/issues/1506
class T215(unittest.TestCase):
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		cli_registry_defs.dfh_ensure_builtin_plugins(target_cmd='unicode-literal-fix')
		self.assertIn('unicode-literal-fix', cli_registry_defs.REGISTRY)
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		cases = (
			('a.py', "X = '\\u2c0f'\r\n", "X = 'Ⰿ'\r\n"),
			('a.js', "const x = '\\u{1f56e}';\r\n", "const x = '🕮';\r\n"),
			('a.php', '<?php\nreturn "\\u{00BF}";\n', '<?php\nreturn "¿";\n'),
			('a.java', 'class A { String s = "\\u2c0f"; }\n', 'class A { String s = "Ⰿ"; }\n'),
			('a.kt', 'val s = "\\u2c0f"\n', 'val s = "Ⰿ"\n'),
			('a.cpp', 'const char* s = "\\u2c0f";\n', 'const char* s = "Ⰿ";\n'),
			('a.ps1', 'Write-Output "`u{2c0f}"\r\n', 'Write-Output "Ⰿ"\r\n'),
		)
		for rel, old_s, exp_s in cases:
			got, changed, reason = LiteralUnicodeFixer.fix_source(rel, old_s)
			self.assertEqual((exp_s, True, None), (got, changed, reason), rel)
			self.assertEqual((exp_s, False, None), LiteralUnicodeFixer.fix_source(rel, exp_s), rel)
		lat = "# -*- coding: latin-1 -*-\nX = '\\u00bf'\n"
		self.assertEqual((lat, False, 'verification_failed'), LiteralUnicodeFixer.fix_source('a.py', lat))
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			py_f, js_f = (root / 'demo/a.py', root / 'web/a.js')
			py_f.parent.mkdir()
			js_f.parent.mkdir()
			py_f.write_bytes(b"X = '\\u2c0f'\r\n")
			js_f.write_bytes(b"const x = '\\u{1f56e}';\r\n")
			chk = LiteralUnicodeFixer.exec_cli(SimpleNamespace(target=root, apply=False, check=True, ext=[]))
			self.assertFalse(chk['valid'])
			self.assertEqual(2, chk['violation_file_count'])
			app = LiteralUnicodeFixer.exec_cli(SimpleNamespace(target=root, apply=True, check=False, ext=['.py']))
			self.assertTrue(app['valid'])
			self.assertEqual(['demo/a.py'], app['fixed_files'])
			self.assertEqual("X = 'Ⰿ'\r\n".encode('utf-8'), py_f.read_bytes())
			self.assertTrue(LiteralUnicodeFixer.audit_repo(root, exts=['.py'])['valid'])
			self.assertFalse(LiteralUnicodeFixer.audit_repo(root)['valid'])
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'bin').mkdir()
			(root / 'bin/magento').write_bytes(b'#!/usr/bin/env php\n')
			up = root / 'vendor/magento/framework/A.php'
			up.parent.mkdir(parents=True)
			up.write_bytes(b'<?php\nreturn "\\u{00BF}";\n')
			own = root / 'vendor/mage2pro/core/a.js'
			own.parent.mkdir(parents=True)
			own.write_bytes(b"const s = '\\u00a3';\n")
			calls: list[tuple[Path, bytes]] = []
			with patch('Df.Harness.Gate.LiteralUnicodeFixer.dfh_replace_bytes', side_effect=lambda p, b: calls.append((p, b))):
				res = LiteralUnicodeFixer.apply_repo(root)
			self.assertTrue(res['valid'])
			self.assertEqual([(own, "const s = '£';\n".encode('utf-8'))], calls)
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'legacy.py').write_bytes(b"X = '\\u2c0f'\xff\n")
			(root / 'latin.py').write_bytes(b"# -*- coding: latin-1 -*-\nX = '\\u00bf'\n")
			calls: list[tuple[Path, bytes]] = []
			with patch('Df.Harness.Gate.LiteralUnicodeFixer.dfh_replace_bytes', side_effect=lambda p, b: calls.append((p, b))):
				res = LiteralUnicodeFixer.apply_repo(root)
			self.assertFalse(res['valid'])
			self.assertEqual(0, res['fixed_count'])
			self.assertEqual([], calls)
			self.assertEqual([{'file': 'latin.py', 'reason': 'verification_failed'}], res['skipped_files'])
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			real = root / 'real.py'
			real.write_bytes(b"X = '\\u2c0f'\n")
			link = root / 'link.py'
			calls: list[tuple[Path, bytes]] = []
			orig_resolve = Path.resolve
			fake_resolve = lambda p, strict=False: real if 'link.py' == p.name else orig_resolve(p, strict=strict)
			with patch.object(Path, 'resolve', fake_resolve), patch.object(Path, 'is_symlink', lambda p: 'link.py' == p.name), patch('Df.Harness.Gate.LiteralUnicodeFixer.dfh_replace_bytes', side_effect=lambda p, b: calls.append((p, b))):
				res = LiteralUnicodeFixer.exec_cli(SimpleNamespace(target=link, apply=True, check=False, ext=[]))
			self.assertTrue(res['valid'])
			self.assertEqual(0, res['scanned_files'])
			self.assertEqual([], calls)
if '__main__' == __name__:
	unittest.main()