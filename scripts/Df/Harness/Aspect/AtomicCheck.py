# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any, Protocol, runtime_checkable
from Df.Harness.Aspect.Violation import Violation
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
@runtime_checkable
class AtomicCheck(Protocol):
	# @used-by :meth:`Df.Harness.Aspect.AspectRegistry.AspectRegistry.load_check()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_03_registry_lazy_load_version_hash_and_duplicate_rejection()`
	def evaluate(self, ctx: Any) -> tuple[Violation, ...]: ...