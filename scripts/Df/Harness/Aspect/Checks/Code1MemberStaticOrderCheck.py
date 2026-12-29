# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
# 2026-12-29
# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
# https://github.com/dmitry-ai/harness/issues/1240
class Code1MemberStaticOrderCheck:
	ASPECT_ID = 'code1.member_static_order'
	RULE_REF = 'CODE-1'
	__SUPPORTED_EXTS = frozenset({'.cjs', '.java', '.js', '.jsx', '.mjs', '.php', '.phtml', '.py', '.ts', '.tsx'})
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	# @used-by tests/121–140/130.py::T130::t7
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		raw = ctx.raw_text()
		out: list[Violation] = []
		if self.__is_candidate(ctx, rel, suf, raw):
			from Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer import PolyglotMemberStaticOrderAnalyzer
			tree = ctx.py_ast() if '.py' == suf else None
			js_toks = ctx.js_tokens() if suf in PolyglotMemberStaticOrderAnalyzer.JS_EXTS else None
			cur = PolyglotMemberStaticOrderAnalyzer.analyze_source(rel, raw, ast_tree=tree, js_tokens=js_toks)
			if PolyglotMemberStaticOrderAnalyzer.has_violations(cur):
				base = self.__resolve_baseline(ctx)
				for msg in PolyglotMemberStaticOrderAnalyzer.check_analyzed(rel, cur, baseline_source=base):
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg))
		return tuple(out)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Code1MemberStaticOrderCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext, rel: str, suf: str, raw: str) -> bool:
		ok_path = suf in cls.__SUPPORTED_EXTS and (not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')))
		low = raw.lower() if suf in ('.php', '.phtml') else raw
		has_hint = 'static' in low or ('.py' == suf and 'classmethod' in raw)
		return ok_path and has_hint and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Code1MemberStaticOrderCheck.evaluate()`
	@staticmethod
	def __resolve_baseline(ctx: StageContext) -> str | None:
		base = ctx.baseline_text()
		resolver = ctx.extra.get('git_head_resolver')
		return resolver() if None is base and callable(resolver) else base
