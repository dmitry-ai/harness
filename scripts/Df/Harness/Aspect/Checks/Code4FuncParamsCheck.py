# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
class Code4FuncParamsCheck:
	ASPECT_ID = 'code4.func_params'
	RULE_REF = 'CODE-4'
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	# @used-by tests/121–140/126.py::T126::t2
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		out: list[Violation] = []
		if suf in NonPyCodeStyleSpecification.PARAM_CHECK_EXTS and NonPyCodeStyleSpecification.is_supported_rel(rel) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx)):
			from Df.Harness.Gate.PolyglotFuncParamsAnalyzer import PolyglotFuncParamsAnalyzer
			js_toks = ctx.js_tokens() if suf in PolyglotFuncParamsAnalyzer.JS_EXTS else None
			cur = PolyglotFuncParamsAnalyzer.analyze_source(rel, ctx.raw_text(), js_tokens=js_toks)
			if PolyglotFuncParamsAnalyzer.has_over_limit(cur):
				base = ctx.baseline_text()
				resolver = ctx.extra.get('git_head_resolver')
				if None is base and callable(resolver):
					base = resolver()
				for msg in PolyglotFuncParamsAnalyzer.check_analyzed(rel, cur, baseline_source=base):
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg))
		return tuple(out)