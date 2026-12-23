# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from collections.abc import Sequence
from Df.Harness.Aspect.Violation import Violation
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
class ViolationRatchet:
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_04_violation_ratchet_suppresses_baseline_and_reports_new_occurrences()`
	@staticmethod
	def filter_new(candidate: Sequence[Violation], baseline: Sequence[Violation]) -> tuple[Violation, ...]:
		credit = Counter(((v.aspect_id, v.effective_fingerprint()) for v in baseline))
		out: list[Violation] = []
		for v in candidate:
			key = (v.aspect_id, v.effective_fingerprint())
			if 0 < credit.get(key, 0):
				credit[key] -= 1
			else:
				out.append(v)
		return tuple(out)