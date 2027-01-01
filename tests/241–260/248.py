# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.NestedShellExtractor import NestedShellExtractor
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
from Df.Harness.lib.trace_inspection import dfh_classify_shell_tracking
import ast
import unittest
import warnings
# 2027-01-01
# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
# https://github.com/dmitry-ai/harness/issues/1641
# @used-by pytest
class T248(unittest.TestCase):
	# 2027-01-01
	# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
	# https://github.com/dmitry-ai/harness/issues/1641
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		from Df.Harness.Command.QuietPythonAst import QuietPythonAst
		with warnings.catch_warnings(record=True) as caught:
			warnings.simplefilter('always')
			mod = QuietPythonAst.parse("x = '\\d\\w'")
			bad = QuietPythonAst.parse('def (')
			nul = QuietPythonAst.parse('x = "\x00"')
		self.assertIsInstance(mod, ast.Module)
		self.assertIsNone(bad)
		self.assertIsNone(nul)
		self.assertEqual([], [w for w in caught if issubclass(w.category, SyntaxWarning)])
	# 2027-01-01
	# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
	# https://github.com/dmitry-ai/harness/issues/1641
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		cmd_wr = "@'\nopen('C:/tmp/out.txt', 'w').write('\\d')\n'@ | python -"
		cmd_in = "@'\nre.search('\\d+', '123')\n'@ | python -"
		with warnings.catch_warnings(record=True) as caught:
			warnings.simplefilter('always')
			writes = ShellWriteTargetInspector.concrete_write_targets(cmd_wr, cwd=Path('C:/tmp'))
			cmds = NestedShellExtractor.extract_python_subprocess_cmds("subprocess.run('echo \\d')")
			_, _, _, _, has_insp = dfh_classify_shell_tracking(cmd_in, False)
		self.assertEqual([Path('C:/tmp/out.txt').resolve()], writes)
		self.assertEqual(['echo \\d'], cmds)
		self.assertTrue(has_insp)
		self.assertEqual([], [w for w in caught if issubclass(w.category, SyntaxWarning)])