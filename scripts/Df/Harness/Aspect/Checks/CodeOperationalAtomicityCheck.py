# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
# 2026-12-31
# "Implement polyglot operational atomicity gate and AspectCatalog registration":
# https://github.com/dmitry-ai/harness/issues/1470
class CodeOperationalAtomicityCheck:
	ASPECT_ID = 'code.operational_atomicity'
	RULE_REF = 'EXEC-7'
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`CodeOperationalAtomicityCheck.evaluate()`
	def __eval_bytes(self, rel: str, ctx: StageContext) -> tuple[Violation, ...]:
		raw_bytes = ctx.extra.get('raw_bytes')
		base_bytes = ctx.extra.get('baseline_bytes')
		r: tuple[Violation, ...] = ()
		if isinstance(raw_bytes, (bytes, bytearray)):
			cur = self.__wrap(ResourceAtomicitySpecification.check_raw_bytes(rel, bytes(raw_bytes)))
			if cur and isinstance(base_bytes, (bytes, bytearray)):
				r = ViolationRatchet.filter_new(cur, self.__wrap(ResourceAtomicitySpecification.check_raw_bytes(rel, bytes(base_bytes))))
			else:
				r = cur
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`CodeOperationalAtomicityCheck.evaluate()`
	def __eval_source(self, rel: str, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if self.is_target_rel(rel) and (raw := ctx.raw_text()):
			tree = ctx.py_ast() if '.py' == df_path_suffix(rel) else None
			cur = self.__wrap(ResourceAtomicitySpecification.check_source(rel, raw, tree=tree))
			if cur:
				base = ctx.baseline_text()
				resolver = ctx.extra.get('git_head_resolver')
				base = resolver() if None is base and callable(resolver) else base
				r = ViolationRatchet.filter_new(cur, self.__wrap(ResourceAtomicitySpecification.check_source(rel, base))) if None is not base else cur
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`CodeOperationalAtomicityCheck.__eval_bytes()`
	# @used-by :meth:`CodeOperationalAtomicityCheck.__eval_source()`
	# @used-by :meth:`CodeOperationalAtomicityCheck.evaluate()`
	def __wrap(self, msgs: list[str]) -> tuple[Violation, ...]:
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m, fingerprint=ResourceAtomicitySpecification.violation_key(m)) for m in msgs))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__staged_hard_specs()`
	# @used-by tests/201–220/205.py::T205::t6
	# @used-by tests/201–220/205.py::T205::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = str(ctx.target.path or '').strip().replace('\\', '/').lstrip('./')
		return self.__wrap(ResourceAtomicitySpecification.check_tracked_path(rel)) + self.__eval_bytes(rel, ctx) + self.__eval_source(rel, ctx)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`CodeOperationalAtomicityCheck.__eval_source()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__filter_binary_rels()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__needs_head_baseline()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__verify_binary_files()`
	@staticmethod
	def is_target_rel(rel: str) -> bool:
		return ResourceAtomicitySpecification.is_target_rel(rel) or bool(ResourceAtomicitySpecification.check_tracked_path(rel))