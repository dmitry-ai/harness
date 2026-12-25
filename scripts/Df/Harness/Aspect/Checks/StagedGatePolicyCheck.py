# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
from Df.Harness.Gate.StagedGates import StagedGates
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
from Df.Harness.Gate.TestPolicyInvariantSpecification import TestPolicyInvariantSpecification
class StagedGatePolicyCheck:
	ASPECT_ID = 'staged.gate_policy_invariant'
	RULE_REF = 'EXEC-5'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__staged_hard_specs()`
	# @used-by tests/1–20/5.py::T5::t2
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = StagedGates.norm_rel(ctx.target.path)
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		src = ctx.raw_text()
		msgs = list(GatePolicyInvariantSpecification.evaluate_source(src, rel_path=rel)) if GatePolicyInvariantSpecification.is_target(rel) else []
		if TestPolicyInvariantSpecification.is_target(rel):
			msgs.extend(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel))
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))