# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
@dataclass(frozen=True)
class Violation:
	aspect_id: str
	rule_ref: str
	message: str
	line: int | None = None
	fingerprint: str = ''
	severity: str = 'error'
	# @used-by :meth:`Df.Harness.Aspect.ViolationRatchet.ViolationRatchet.__filter_aspect_excess()`
	# @used-by :meth:`Df.Harness.Aspect.ViolationRatchet.ViolationRatchet.filter_new()`
	def effective_fingerprint(self) -> str:
		return self.fingerprint if self.fingerprint else f'{self.aspect_id}:{self.message}'