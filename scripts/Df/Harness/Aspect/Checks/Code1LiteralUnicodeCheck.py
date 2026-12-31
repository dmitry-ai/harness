# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotLiteralUnicodeAnalyzer import PolyglotLiteralUnicodeAnalyzer
# 2026-12-31
# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
# https://github.com/dmitry-ai/harness/issues/1499
class Code1LiteralUnicodeCheck:
	ASPECT_ID = 'code1.literal_unicode'
	RULE_REF = 'CODE-1'
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	# @used-by tests/201–220/213.py::T213::t7
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		raw = ctx.raw_text()
		out: tuple[Violation, ...] = ()
		if self.__is_candidate(ctx, rel, suf, raw):
			tree = ctx.py_ast() if '.py' == suf else None
			found = self.__eval_raw(rel, raw, ast_tree=tree)
			if found:
				base = self.__resolve_baseline(ctx)
				out = ViolationRatchet.filter_new(found, self.__eval_raw(rel, base)) if None is not base else found
		return out
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Code1LiteralUnicodeCheck.evaluate()`
	@classmethod
	def __eval_raw(cls, rel: str, raw: str, *, ast_tree=None) -> tuple[Violation, ...]:
		return tuple((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=PolyglotLiteralUnicodeAnalyzer.format_message(rel, f), line=int(f['line']), fingerprint=f"{f['kind']}:{f['escape']}:{f['char']}") for f in PolyglotLiteralUnicodeAnalyzer.analyze_source(rel, raw, ast_tree=ast_tree)))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Code1LiteralUnicodeCheck.evaluate()`
	@staticmethod
	def __is_candidate(ctx: StageContext, rel: str, suf: str, raw: str) -> bool:
		ok_path = suf in PolyglotLiteralUnicodeAnalyzer.ALL_EXTS and (not rel.casefold().startswith(('ꘖ/', 'ꙮ/', '.git/')))
		return ok_path and PolyglotLiteralUnicodeAnalyzer.has_escape_hint(rel, raw) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Code1LiteralUnicodeCheck.evaluate()`
	@staticmethod
	def __resolve_baseline(ctx: StageContext) -> str | None:
		base = ctx.baseline_text()
		resolver = ctx.extra.get('git_head_resolver')
		return resolver() if None is base and callable(resolver) else base
