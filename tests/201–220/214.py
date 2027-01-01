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
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		old_p, new_p = (self._php("if ($v !== '') { echo 1; }\n"), self._php("# 2027-01-01 https://github.com/mage2pro/core/issues/528\nif ('' !== $v) { echo 1; }\n"))
		self.assertIn('yoda_literal_refactor', DiffExecutability.NON_EXECUTABLE_CATEGORIES)
		self.assertIn('yoda_literal_refactor', LiteralUnicodeRefactorSpecification.PURE_REFACTOR_CATEGORIES)
		self.assertEqual('yoda_literal_refactor', DiffExecutability.classify_text_diff('Sentry/Client.php', old_p, new_p))
		self.assertTrue(DiffExecutability.is_non_executable_diff('Sentry/Client.php', old_p, new_p))
		self.assertTrue(LiteralUnicodeRefactorSpecification.is_pure_refactor('Sentry/Client.php', old_p, new_p))
		self.assertTrue(LiteralUnicodeRefactorSpecification.has_pure_refactor_counts({'yoda_literal_refactor': 1}))
		fake_info = {'category_counts': {'yoda_literal_refactor': 1}, 'classification': 'yoda_literal_refactor', 'executable_files': [], 'file_categories': {'Sentry/Client.php': 'yoda_literal_refactor'}, 'is_executable': False, 'non_executable_files': ['Sentry/Client.php']}
		plan = DiffExecutability.resolve_land_test_plan(Path('.'), 'main', run_tests=True, classify_range_fn=lambda *_a, **_kw: fake_info)
		self.assertTrue(plan['should_run_tests'] and None is plan['blocked_error'])
		self.assertFalse(TriggerClassifier().classify_code_change('Sentry/Client.php', old_p, new_p, changed_prod_files=['Sentry/Client.php', 'Sentry/Other.php'])['triggered'])
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		from Df.Harness.Tdd.YodaLiteralRefactorSpecification import YodaLiteralRefactorSpecification as Y
		ok = (
			('a.php', self._php("$u = $this->_u;\nif ($u === null && $c->len() > 0) { $a = foo() === null; }\n"), self._php("$u = $this->_u; /** @var array|null $u */\nif (null === $u && 0 < $c->len()) { $a = null === foo(); }\n")),
			('a.js', "if (e.key === 'Enter' && n >= 0) { run(); }\n", "if ('Enter' === e.key && 0 <= n) { run(); }\n"),
			('a.py', "def f(x, n):\n\treturn x is None or n != -1 or n >= 0\n", "def f(x, n):\n\treturn None is x or -1 != n or 0 <= n\n"),
		)
		for rel, old_s, new_s in ok:
			self.assertTrue(Y.is_yoda_literal_only(rel, old_s, new_s), rel)
			self.assertFalse(Y.is_yoda_literal_only(rel, new_s, old_s), rel)
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Tdd.YodaLiteralRefactorSpecification import YodaLiteralRefactorSpecification as Y
		bad = (
			('a.php', self._php('$a = foo() === null;\n'), self._php('null === $a = foo();\n')),
			('a.php', self._php("$x = $a ?? $b === '';\n"), self._php("$x = '' === $a ?? $b;\n")),
			('a.php', self._php('$x = $a && $b === 1;\n'), self._php('$x = 1 === $a && $b;\n')),
			('a.php', self._php('if ($a + $b === 1) {}\n'), self._php('if (1 === $a + $b) {}\n')),
			('a.php', self._php('if ($n > 0) {}\n'), self._php('if (0 > $n) {}\n')),
			('a.php', self._php('if ($s === "hi $x") {}\n'), self._php('if ("hi $x" === $s) {}\n')),
			('a.php', self._php('if ($a === $b) {}\n'), self._php('if ($b === $a) {}\n')),
			('a.php', self._php("if ($v !== '') { echo 1; }\n"), self._php("if ('' !== $v) { echo 2; }\n")),
			('a.py', 'def f(x):\n\treturn x == 1\n', 'def f(x):\n\treturn 1 != x\n'),
		)
		for rel, old_s, new_s in bad:
			self.assertFalse(Y.is_yoda_literal_only(rel, old_s, new_s), rel)
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		from Df.Harness.Tdd.YodaLiteralRefactorSpecification import YodaLiteralRefactorSpecification as Y
		bad = (
			('a.js', 'const x = a +\n  b === 1;\n', 'const x = a +\n  1 === b;\n'),
			('a.js', 'const x = -\n  b < 2;\n', 'const x = -\n  2 > b;\n'),
			('a.js', 'const x = typeof\n  b === "string";\n', 'const x = typeof\n  "string" === b;\n'),
			('a.js', 'const x = a ===\n  b === true;\n', 'const x = a ===\n  true === b;\n'),
			('a.js', 'const y = k === 0;\nconst x = a === 1\n  + b;\n', 'const y = 0 === k;\nconst x = 1 === a\n  + b;\n'),
			('a.js', 'if (foo() === NULL) {}\n', 'if (NULL === foo()) {}\n'),
			('a.js', 'if (foo() === True) {}\n', 'if (True === foo()) {}\n'),
			('A.java', 'class A { boolean f() { return foo() == NULL; } }\n', 'class A { boolean f() { return NULL == foo(); } }\n'),
			('A.java', 'class A { boolean f() { return foo() == undefined; } }\n', 'class A { boolean f() { return undefined == foo(); } }\n'),
			('a.php', self._php('if (foo() === undefined) {}\n'), self._php('if (undefined === foo()) {}\n')),
			('a.php', self._php('if ($a . $b === "xy") {}\n'), self._php('if ("xy" === $a . $b) {}\n')),
		)
		for rel, old_s, new_s in bad:
			self.assertFalse(Y.is_yoda_literal_only(rel, old_s, new_s), rel)
		self.assertTrue(Y.is_yoda_literal_only('a.js', 'const x = a === 1\nconst y = 2\n', 'const x = 1 === a\nconst y = 2\n'))
		self.assertTrue(Y.is_yoda_literal_only('a.php', self._php('if ($x === NULL) {}\n'), self._php('if (NULL === $x) {}\n')))
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`T214.t10()`
	# @used-by :meth:`T214.t11()`
	# @used-by :meth:`T214.t8()`
	# @used-by :meth:`T214.t9()`
	@staticmethod
	def _php(body: str) -> str:
		return '<' + '?php\n' + body
if '__main__' == __name__:
	unittest.main()