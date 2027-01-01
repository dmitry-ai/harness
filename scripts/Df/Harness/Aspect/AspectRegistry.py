# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import hashlib
import importlib
import json
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.AtomicCheck import AtomicCheck
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement stdlib AspectCore metadata registry and violation ratchet": https://github.com/dmitry-ai/harness/issues/844
class AspectRegistry:
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.sub_registry_for_apps()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.build_registry()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.sub_registry()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__binary_engines()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__merged_registry()`
	# @used-by tests/141–160/150.py::T150::t3
	# @used-by tests/161–180/169.py::T169::_seed
	# @used-by tests/161–180/170.py::T170::_seed
	# @used-by tests/181–200/185.py::T185::_seed
	# @used-by tests/1–20/14.py::T14::t7
	# @used-by tests/81–100/91.py::T91::t1
	# @used-by tests/81–100/97.py::T97::_fast_ops
	def __init__(self) -> None:
		self.__specs: dict[str, AspectSpec] = {}
		self.__checks: dict[str, AtomicCheck] = {}
		self.__version: str | None = None
	# @used-by :meth:`AspectRegistry.registry_version()`
	# @used-by :meth:`AspectRegistry.select()`
	# @used-by :meth:`AspectRegistry.waivable_specs()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.sub_registry()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__expand_aggregate_policy()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__merged_registry()`
	# @used-by tests/121–140/130.py
	# @used-by tests/201–220/204.py
	# @used-by tests/21–40/31.py
	# @used-by tests/21–40/36.py::T36::t3
	# @used-by tests/81–100/83.py
	# @used-by tests/81–100/89.py
	def all_specs(self) -> tuple[AspectSpec, ...]:
		return tuple(sorted(self.__specs.values(), key=lambda s: (s.priority, s.id)))
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__binary_engines()`
	# @used-by tests/141–160/142.py::T142::t2
	# @used-by tests/141–160/145.py::T145::t9
	# @used-by tests/141–160/153.py::T153::t7
	# @used-by tests/1–20/2.py::T2::t4
	# @used-by tests/1–20/20.py::T20::t7
	# @used-by tests/21–40/25.py::T25::t1
	# @used-by tests/21–40/36.py::T36::t3
	# @used-by tests/21–40/36.py::T36::t4
	# @used-by tests/221–240/223.py::T223::t1
	# @used-by tests/41–60/50.py::T50::t6
	# @used-by tests/41–60/55.py::T55::t7
	# @used-by tests/61–80/77.py::T77::t1
	# @used-by tests/81–100/83.py::T83::t5
	# @used-by tests/81–100/89.py::T89::t1
	def get(self, aspect_id: str) -> AspectSpec | None:
		return self.__specs.get(aspect_id)
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by tests/121–140/130.py
	# @used-by tests/81–100/83.py
	# @uses :meth:`Df.Harness.Aspect.AtomicCheck.AtomicCheck.evaluate()`
	def load_check(self, spec: AspectSpec) -> AtomicCheck:
		cached = self.__checks.get(spec.id)
		if None is not cached:
			r = cached
		else:
			mod = importlib.import_module(spec.module_path)
			cls = getattr(mod, spec.class_name)
			inst = cls()
			if not isinstance(inst, AtomicCheck):
				raise TypeError(f'{spec.module_path}.{spec.class_name} does not implement AtomicCheck')
			self.__checks[spec.id] = inst
			r = inst
		return r
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.sub_registry_for_apps()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.build_registry()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.sub_registry()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__binary_engines()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__merged_registry()`
	# @used-by tests/141–160/150.py::T150::t3
	# @used-by tests/161–180/169.py::T169::_seed
	# @used-by tests/161–180/170.py::T170::_seed
	# @used-by tests/181–200/185.py::T185::_seed
	# @used-by tests/1–20/14.py::T14::t7
	# @used-by tests/81–100/91.py::T91::t1
	def register(self, spec: AspectSpec) -> None:
		if spec.id in self.__specs:
			raise ValueError(f'Duplicate AspectSpec id: {spec.id}')
		self.__specs[spec.id] = spec
		self.__checks.pop(spec.id, None)
		self.__version = None
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.build()`
	def registry_version(self) -> str:
		if None is self.__version:
			raw = json.dumps([s.to_metadata() for s in self.all_specs()], sort_keys=True, separators=(',', ':'))
			self.__version = hashlib.sha256(raw.encode('utf-8')).hexdigest()
		return self.__version
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @uses :meth:`Df.Harness.Aspect.AspectSpec.AspectSpec.matches()`
	def select(self, stage: Stage, target: TargetDescriptor) -> tuple[AspectSpec, ...]:
		return tuple((s for s in self.all_specs() if s.matches(stage, target)))
	# @used-by tests/201–220/205.py::T205::t11
	# @used-by tests/21–40/25.py::T25::t1
	# @used-by tests/21–40/36.py::T36::t2
	def waivable_ids(self) -> frozenset[str]:
		return frozenset((s.id for s in self.waivable_specs()))
	# @used-by :meth:`AspectRegistry.waivable_ids()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.__catalog_entries()`
	# @used-by :meth:`Df.Harness.Policy.PolicyReportValidator.PolicyReportValidator.validate_report()`
	# @used-by tests/141–160/150.py::T150::t1
	def waivable_specs(self) -> tuple[AspectSpec, ...]:
		return tuple(sorted((s for s in self.all_specs() if s.waivable and Polarity.HARD_INVARIANT != s.polarity), key=lambda s: s.id))