# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
class Code1YodaCheck:
	ASPECT_ID = 'code1.yoda'
	RULE_REF = 'CODE-1'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		cur, base = CodeStyleChecker.analyze_context(ctx)
		r: tuple[Violation, ...] = ()
		if None is not cur:
			base_cnt = len(base['yoda']) if None is not base else 0
			if base_cnt < len(cur['yoda']):
				rel = Path(ctx.target.path).as_posix()
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"CODE-1: Non-Yoda comparison(s) in {rel} at line(s) {cur['yoda'][:5]}; place the constant or literal on the left (e.g., None is x, 200 == status)", line=cur['yoda'][0]),)
		return r