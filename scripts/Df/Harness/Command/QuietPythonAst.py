# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import ast
import warnings
# 2027-01-01
# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
# https://github.com/dmitry-ai/harness/issues/1641
class QuietPythonAst:
	# 2027-01-01
	# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
	# https://github.com/dmitry-ai/harness/issues/1641
	# @used-by :func:`Df.Harness.lib.trace_inspection._is_non_inspection_inline()`
	# @used-by :meth:`Df.Harness.Command.NestedShellExtractor.NestedShellExtractor.extract_python_subprocess_cmds()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__ast_write_paths()`
	# @used-by tests/241–260/248.py::T248::t1
	@staticmethod
	def parse(code: str) -> ast.Module | None:
		r: ast.Module | None = None
		with warnings.catch_warnings():
			warnings.simplefilter('ignore', SyntaxWarning)
			try:
				r = ast.parse(code)
			except (SyntaxError, ValueError):
				r = None
		return r