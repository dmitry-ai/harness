# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Git.DiffPlanePuritySpecification import DiffPlanePuritySpecification
from Df.Harness.Issue.AcceptanceGate import AcceptanceGate
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
import tempfile
import unittest
# 2026-12-31
# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
# https://github.com/dmitry-ai/harness/issues/1503
class T214(unittest.TestCase):
	_PY_OLD = "X = '\\u2c0f'\n"
	_PY_NEW = "X = 'Ⰿ'\n"
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertIn('literal_unicode_refactor', DiffExecutability.NON_EXECUTABLE_CATEGORIES)
		self.assertEqual('literal_unicode_refactor', DiffExecutability.classify_text_diff('scripts/Demo.py', self._PY_OLD, self._PY_NEW))
		self.assertTrue(DiffExecutability.is_non_executable_diff('scripts/Demo.py', self._PY_OLD, self._PY_NEW))
		self.assertEqual('executable', DiffExecutability.classify_text_diff('scripts/Demo.py', self._PY_OLD, "X = 'ꘖ'\n"))
		fake_info = {'category_counts': {'literal_unicode_refactor': 3}, 'classification': 'literal_unicode_refactor', 'executable_files': [], 'file_categories': {'scripts/Demo.py': 'literal_unicode_refactor'}, 'is_executable': False, 'non_executable_files': ['scripts/Demo.py']}
		plan = DiffExecutability.resolve_land_test_plan(Path('.'), 'main', run_tests=True, classify_range_fn=lambda *_a, **_kw: fake_info)
		self.assertTrue(plan['should_run_tests'])
		self.assertIsNone(plan['blocked_error'])
		plan_no = DiffExecutability.resolve_land_test_plan(Path('.'), 'main', run_tests=False, no_tests_reason='short', classify_range_fn=lambda *_a, **_kw: fake_info)
		self.assertIsNotNone(plan_no['blocked_error'])
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok_pairs = (
			('scripts/a.py', "A = '\\ua616'\nB = f'\\U0001f56e{1}'\nC = re.compile(r'^\\ua616/data')\n", "A = 'ꘖ'\nB = f'🕮{1}'\nC = re.compile(r'^ꘖ/data')\n"),
			('web/a.js', "const a = '\\u2c0f';\nconst b = `\\u{1f56e}${a}`;\nconst c = /\\u{2c0f}/u;\n", "const a = 'Ⰿ';\nconst b = `🕮${a}`;\nconst c = /Ⰿ/u;\n"),
			('app/A.php', '<?php\nreturn <<<EOT\n\\u{2c0f}\\u{00BF}\nEOT;\n', '<?php\nreturn <<<EOT\nⰏ¿\nEOT;\n'),
			('src/A.java', 'class A { String s = "\\u2c0f"; char c = \'\\u00a3\'; }\n', 'class A { String s = "Ⰿ"; char c = \'£\'; }\n'),
			('src/A.kt', 'val s = "\\u2c0f"\nval r = """\\u227b"""\n', 'val s = "Ⰿ"\nval r = """\\u227b"""\n'),
			('src/a.cpp', 'const char* s = "\\u2c0f\\U0001f56e";\n', 'const char* s = "Ⰿ🕮";\n'),
			('tools/a.ps1', 'Write-Output "`u{2c0f}"\n', 'Write-Output "Ⰿ"\n'),
		)
		for rel, old_s, new_s in ok_pairs:
			self.assertTrue(LiteralUnicodeRefactorSpecification.is_literal_unicode_only(rel, old_s, new_s), rel)
			self.assertFalse(LiteralUnicodeRefactorSpecification.is_literal_unicode_only(rel, new_s, old_s), rel)
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		bad_pairs = (
			('scripts/a.py', self._PY_OLD, self._PY_OLD),
			('scripts/a.py', self._PY_OLD, "# note\n" + self._PY_NEW),
			('scripts/a.py', self._PY_OLD, "X = 'Ⰿ'\nY = 1\n"),
			('scripts/a.py', "A = '\\\\ua616'\n", "A = 'ꘖ'\n"),
			('scripts/a.py', "A = '\\ufeff'\n", "A = '\ufeff'\n"),
			('scripts/a.py', "A = r'\\u2c0f'\n", "A = r'Ⰿ'\n"),
			('web/a.js', "const a = String.raw`\\u2c0f`;\n", "const a = String.raw`Ⰿ`;\n"),
			('web/a.js', "const a = /\\u{2c0f}/;\n", "const a = /Ⰿ/;\n"),
			('app/A.php', "<?php\nreturn '\\u{00BF}';\n", "<?php\nreturn '¿';\n"),
			('README.md', self._PY_OLD, self._PY_NEW),
		)
		for rel, old_s, new_s in bad_pairs:
			self.assertFalse(LiteralUnicodeRefactorSpecification.is_literal_unicode_only(rel, old_s, new_s), rel)
		self.assertTrue(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('scripts/a.py', "A = '\\u2c0f\\ua616'\n", "A = 'Ⰿ\\ua616'\n"))
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		mo_old = 'class G:\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n\tdef i(self):\n\t\treturn 2\n'
		mo_new = 'class G:\n\tdef i(self):\n\t\treturn 2\n\t@staticmethod\n\tdef s():\n\t\treturn 1\n'
		self.assertEqual('member_order_refactor', LiteralUnicodeRefactorSpecification.classify_pure_refactor('scripts/G.py', mo_old, mo_new))
		self.assertEqual('literal_unicode_refactor', LiteralUnicodeRefactorSpecification.classify_pure_refactor('scripts/G.py', self._PY_OLD, self._PY_NEW))
		self.assertIsNone(LiteralUnicodeRefactorSpecification.classify_pure_refactor('scripts/G.py', self._PY_OLD, "X = 'ꘖ'\n"))
		self.assertTrue(LiteralUnicodeRefactorSpecification.is_pure_refactor('scripts/G.py', mo_old, mo_new))
		self.assertTrue(LiteralUnicodeRefactorSpecification.is_pure_refactor('scripts/G.py', self._PY_OLD, self._PY_NEW))
		self.assertFalse(LiteralUnicodeRefactorSpecification.has_pure_refactor_counts({'comment_only': 2}))
		self.assertTrue(LiteralUnicodeRefactorSpecification.has_pure_refactor_counts({'literal_unicode_refactor': 1}))
		self.assertTrue(LiteralUnicodeRefactorSpecification.has_pure_refactor_counts({'member_order_refactor': 1}))
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		trig = TriggerClassifier().classify_code_change('scripts/A.py', self._PY_OLD, self._PY_NEW, changed_prod_files=['scripts/A.py', 'scripts/B.py'])
		self.assertFalse(trig['triggered'])
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			for rel in ('scripts/A.py', 'scripts/B.py', 'tests/1–20/1.py'):
				p = root / rel
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(self._PY_NEW, encoding='utf-8')
			with patch('Df.Harness.Arch.Enforcement._git_head_text', return_value=self._PY_OLD):
				self.assertEqual([], Enforcement().verify_staged(root, ['scripts/A.py', 'scripts/B.py'], use_index=False, strict=True))
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, ['scripts/A.py', 'scripts/B.py'], {'base_texts': {'scripts/A.py': self._PY_OLD, 'scripts/B.py': self._PY_OLD}}))
			blobs = {'HEAD:scripts/A.py': self._PY_OLD, 'HEAD:tests/1–20/1.py': self._PY_OLD}
			with patch('Df.Harness.Git.DiffPlanePuritySpecification.GitBatchBlobReader.read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(root, ['scripts/A.py', 'tests/1–20/1.py'], use_index=False))
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		rf_old = "T = 'x'\nR = re.compile(rf'(?:{T}|[:.\\u2014\\u2013])')\n"
		rf_new = "T = 'x'\nR = re.compile(rf'(?:{T}|[:.—–])')\n"
		self.assertTrue(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('scripts/r.py', rf_old, rf_new))
		add_old = "R = re.compile(r'[\\u0430-' + r'\\u044f]+')\n"
		add_new = "R = re.compile(r'[а-' + r'я]+')\n"
		self.assertTrue(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('scripts/r.py', add_old, add_new))
		mod_old = "R = re.compile(r'(%s|\\u2c0f)' % 'x')\n"
		mod_new = "R = re.compile(r'(%s|Ⰿ)' % 'x')\n"
		self.assertFalse(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('scripts/r.py', mod_old, mod_new))
		self.assertFalse(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('scripts/c.py', "# -*- coding: latin-1 -*-\nX = '\\u00bf'\n", "# -*- coding: latin-1 -*-\nX = '¿'\n"))
		self.assertFalse(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('scripts/c.py', "# -*- coding: ascii -*-\nX = '\\u00bf'\n", "# -*- coding: ascii -*-\nX = '¿'\n"))
		self.assertTrue(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('scripts/c.py', "# -*- coding: utf-8 -*-\nX = '\\u00bf'\n", "# -*- coding: utf-8 -*-\nX = '¿'\n"))
		self.assertFalse(LiteralUnicodeRefactorSpecification.is_literal_unicode_only('web/b.js', "const a = '\\u2c0f';\nconst u = 'unclosed\n", "const a = 'Ⰿ';\nconst u = 'unclosed\n"))
	# 2026-12-31
	# "Exempt literal-Unicode-only commits from shadow-replay in AcceptanceGate":
	# https://github.com/dmitry-ai/harness/issues/1596
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		sha, rel = ('a' * 40, 'scripts/agent_tools/upwork_project.py')
		cp_files = type('CP', (), {'returncode': 0, 'stdout': f'{rel}\n'})()
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			gate = AcceptanceGate(root, 'dmitry-ai/harness', 1596, project_root=root)
			ok_blobs = {f'{sha}^:{rel}': self._PY_OLD, f'{sha}:{rel}': self._PY_NEW}
			bad_blobs = {f'{sha}^:{rel}': self._PY_OLD, f'{sha}:{rel}': "X = 'ꘖ'\n"}
			with patch('Df.Harness.Issue.AcceptanceGate.subprocess.run', return_value=cp_files), patch('Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.read_batch_text', return_value=ok_blobs):
				self.assertIsNone(gate.check_receipt(sha, code_repo=root))
			with patch('Df.Harness.Issue.AcceptanceGate.subprocess.run', return_value=cp_files), patch('Df.Core.Git.GitBatchBlobReader.GitBatchBlobReader.read_batch_text', return_value=bad_blobs):
				err = gate.check_receipt(sha, code_repo=root)
			self.assertTrue(None is not err and 'shadow-replay receipt' in err)
if '__main__' == __name__:
	unittest.main()