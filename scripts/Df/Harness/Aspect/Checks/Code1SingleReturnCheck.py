# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
class Code1SingleReturnCheck:
	ASPECT_ID = 'code1.single_return'
	RULE_REF = 'CODE-1'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		cur, base = CodeStyleChecker.analyze_context(ctx)
		out: list[Violation] = []
		if None is not cur:
			rel = Path(ctx.target.path).as_posix()
			base_ret = base['returns'] if None is not base else {}
			for qname, cnt in cur['returns'].items():
				lim = max(1, base_ret.get(qname, 1))
				if lim < cnt:
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'CODE-1: Function {rel}:{qname} has {cnt} return statements (limit {lim}); assign result to `r` and use a single return point'))
		return tuple(out)