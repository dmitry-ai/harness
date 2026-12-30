# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
from Df.Harness.Gate.CanonicalTermCasingSpecification import CanonicalTermCasingSpecification
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
# 2026-12-30
# "Enforce canonical technical term casing across all languages":
# https://github.com/dmitry-ai/harness/issues/1345
class Code1CanonicalTermCasingCheck:
	ASPECT_ID = 'code1.canonical_term_casing'
	RULE_REF = 'CODE-1'
	__SUPPORTED_EXTS = frozenset({'.py'}) | NonPyCodeStyleSpecification.EXTS
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	# @used-by tests/161–180/174.py::T174::t3
	# @used-by tests/161–180/174.py::T174::t5
	# @used-by tests/161–180/174.py::T174::t6
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		raw = ctx.raw_text()
		out: tuple[Violation, ...] = ()
		if self.__is_candidate(ctx, rel, suf, raw):
			found = self.__eval_raw(rel, raw)
			if found:
				base = self.__resolve_baseline(ctx)
				out = ViolationRatchet.filter_new(found, self.__eval_raw(rel, base)) if None is not base else found
		return out
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`Code1CanonicalTermCasingCheck.evaluate()`
	@classmethod
	def __eval_raw(cls, rel: str, raw: str) -> tuple[Violation, ...]:
		return tuple((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=CanonicalTermCasingSpecification.format_message(rel, found, canonical), fingerprint=fp) for fp, found, canonical in CanonicalTermCasingSpecification.findings(rel, raw)))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`Code1CanonicalTermCasingCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext, rel: str, suf: str, raw: str) -> bool:
		ok_path = suf in cls.__SUPPORTED_EXTS and (not rel.casefold().startswith(('ꘖ/', 'ꙮ/', '.git/')))
		has_suspect = ok_path and (CanonicalTermCasingSpecification.has_suspect_token(rel) or CanonicalTermCasingSpecification.has_suspect_token(raw))
		return has_suspect and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`Code1CanonicalTermCasingCheck.evaluate()`
	@staticmethod
	def __resolve_baseline(ctx: StageContext) -> str | None:
		base = ctx.baseline_text()
		resolver = ctx.extra.get('git_head_resolver')
		return resolver() if None is base and callable(resolver) else base