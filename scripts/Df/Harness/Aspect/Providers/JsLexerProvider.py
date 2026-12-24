# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
from __future__ import annotations
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
class JsLexerProvider:
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.js_tokens()`
	@staticmethod
	def tokenize(source: str) -> tuple[tuple[str, str, int], ...]:
		return tuple(JsLexer(source or '').tokenize())