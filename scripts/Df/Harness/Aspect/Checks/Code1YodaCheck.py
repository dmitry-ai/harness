# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
# 2026-12-30
# "Extend code1.yoda check to polyglot code and SQL predicates":
# https://github.com/dmitry-ai/harness/issues/1387
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotYodaScanner import PolyglotYodaScanner
class Code1YodaCheck:
	ASPECT_ID = 'code1.yoda'
	RULE_REF = 'CODE-1'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	# @used-by tests/181–200/187.py
	# @used-by tests/181–200/187.py::T187::t3
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		cur, base = CodeStyleChecker.analyze_context(ctx)
		if None is not cur:
			r = self.__eval_py(ctx, cur, base)
		else:
			# 2026-12-30
			# "Extend code1.yoda check to polyglot code and SQL predicates":
			# https://github.com/dmitry-ai/harness/issues/1387
			r = self.__eval_non_py(ctx)
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`Code1YodaCheck.evaluate()`
	@classmethod
	def __eval_non_py(cls, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		r: tuple[Violation, ...] = ()
		if PolyglotYodaScanner.is_supported(rel) and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx)):
			cur_hits = PolyglotYodaScanner.scan_hits(rel, ctx.raw_text() or '')
			if cur_hits:
				base_txt = ctx.baseline_text()
				if None is base_txt and callable(resolver := ctx.extra.get('git_head_resolver')):
					base_txt = resolver()
				base_cnt = len(PolyglotYodaScanner.scan_hits(rel, base_txt)) if None is not base_txt else 0
				if base_cnt < len(cur_hits):
					lines = sorted(set(cur_hits))
					r = (Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-1: Non-Yoda comparison(s) in {rel} at line(s) {lines[:5]}; place the constant or literal on the left (e.g., 0 === $x, 0 = col, ? = col)', line=lines[0]),)
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`Code1YodaCheck.evaluate()`
	@classmethod
	def __eval_py(cls, ctx: StageContext, cur: dict, base: dict | None) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		base_cnt = len(base['yoda']) if None is not base else 0
		if base_cnt < len(cur['yoda']):
			rel = Path(ctx.target.path).as_posix()
			r = (Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-1: Non-Yoda comparison(s) in {rel} at line(s) {cur['yoda'][:5]}; place the constant or literal on the left (e.g., None is x, 200 == status)", line=cur['yoda'][0]),)
		return r