# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
from __future__ import annotations
# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
class Code1MagentoEofNewlineCheck:
	ASPECT_ID = 'code1.magento_eof_newline'
	RULE_REF = 'CODE-1'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		r: tuple[Violation, ...] = ()
		# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
		if df_path_suffix(rel) in NonPyCodeStyleSpecification.MAGENTO_EOF_EXTS and NonPyCodeStyleSpecification.is_supported_rel(rel) and NonPyCodeStyleSpecification.is_magento_context(ctx):
			if ctx.raw_text().endswith(('\n', '\r')):
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'CODE-1 ({rel}): Remove trailing newline/blank line at EOF (mage2pro/General.md#1.2)'),)
		return r