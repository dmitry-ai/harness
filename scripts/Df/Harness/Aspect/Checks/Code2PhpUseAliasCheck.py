# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
import re
class Code2PhpUseAliasCheck:
	ASPECT_ID = 'code2.php_use_alias'
	RULE_REF = 'CODE-2'
	__PHP_UNALIASED_RE = re.compile(r'^\s*use\s+[A-Za-z0-9_\\]*(?:LayoutInterface|StoreInterface|UrlInterface)\s*;', re.M)
	__PHTML_UNALIASED_RE = re.compile(r'^\s*use\s+[A-Za-z0-9_\\]+\s*;', re.M)
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		ext = df_path_suffix(rel)
		r: tuple[Violation, ...] = ()
		if ext in ('.php', '.phtml') and NonPyCodeStyleSpecification.is_supported_rel(rel) and NonPyCodeStyleSpecification.is_magento_context(ctx):
			rx = self.__PHTML_UNALIASED_RE if '.phtml' == ext else self.__PHP_UNALIASED_RE
			if rx.search(ctx.raw_text()):
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'CODE-2 ({rel}): Assign short uppercase alias to imported classes/interfaces (mage2pro/PHP.md#1.6)'),)
		return r