# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import ast
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
class PythonAstProvider:
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.py_ast()`
	@staticmethod
	def parse(source: str) -> ast.Module | None:
		try:
			r: ast.Module | None = ast.parse(source or '')
		except (SyntaxError, ValueError):
			r = None
		return r