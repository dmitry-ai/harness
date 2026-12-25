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
	# @used-by :func:`test_daemon_policy_adapters._build_registry()`
	# @used-by :func:`test_policy_compiler_lifecycle._build_registry()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.sub_registry_for_apps()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.build_registry()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.sub_registry()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_01_hard_invariant_forbids_waivable_and_excludes_from_waivable_schema()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_02_registry_select_filters_stage_surface_and_tool_with_zero_imports()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_03_registry_lazy_load_version_hash_and_duplicate_rejection()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_01_failfast_mutator_normalizes_and_denies_via_gate_engine()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	def __init__(self) -> None:
		self.__specs: dict[str, AspectSpec] = {}
		self.__checks: dict[str, AtomicCheck] = {}
		self.__version: str | None = None
	# @used-by :meth:`AspectRegistry.registry_version()`
	# @used-by :meth:`AspectRegistry.select()`
	# @used-by :meth:`AspectRegistry.waivable_specs()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.sub_registry()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_01_aspect_catalog_sub_registry_and_stage_context_memoized_doc4_scan()`
	def all_specs(self) -> tuple[AspectSpec, ...]:
		return tuple(sorted(self.__specs.values(), key=lambda s: (s.priority, s.id)))
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_03_registry_lazy_load_version_hash_and_duplicate_rejection()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_cdp_browser_aspect_checks.CdpBrowserAspectChecksTests.test_01_aspect_catalog_registers_cdp_and_browser_specs_with_hard_invariants_excluded_from_policy_schema()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_01_aspect_catalog_registers_all_eight_df_analysis_specs_lazily()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_01_aspect_catalog_sub_registry_and_stage_context_memoized_doc4_scan()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_01_aspect_catalog_registers_nonpy_specs_lazily_and_js_lexer_provider_memoizes()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_02_file6_refusal_banner_aspect_is_hard_invariant_and_wired_in_blocked_report()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_01_aspect_catalog_registers_response_auditor_specs_lazily()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_03_journal_required_aspect_drives_stop_gate_opt_out_without_raw_text_regex()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_01_aspect_catalog_registers_git_staged_hard_invariants_lazily()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_01_aspect_catalog_registers_python_style_and_hard_invariant_sleep_budget_lazily()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_01_aspect_catalog_registers_wave1_specs_with_zero_check_imports()`
	def get(self, aspect_id: str) -> AspectSpec | None:
		return self.__specs.get(aspect_id)
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_03_registry_lazy_load_version_hash_and_duplicate_rejection()`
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
	# @used-by :func:`test_daemon_policy_adapters._build_registry()`
	# @used-by :func:`test_policy_compiler_lifecycle._build_registry()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.sub_registry_for_apps()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.build_registry()`
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.sub_registry()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_01_hard_invariant_forbids_waivable_and_excludes_from_waivable_schema()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_02_registry_select_filters_stage_surface_and_tool_with_zero_imports()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_03_registry_lazy_load_version_hash_and_duplicate_rejection()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	def register(self, spec: AspectSpec) -> None:
		if spec.id in self.__specs:
			raise ValueError(f'Duplicate AspectSpec id: {spec.id}')
		self.__specs[spec.id] = spec
		self.__checks.pop(spec.id, None)
		self.__version = None
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.build()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_03_registry_lazy_load_version_hash_and_duplicate_rejection()`
	def registry_version(self) -> str:
		if None is self.__version:
			raw = json.dumps([s.to_metadata() for s in self.all_specs()], sort_keys=True, separators=(',', ':'))
			self.__version = hashlib.sha256(raw.encode('utf-8')).hexdigest()
		return self.__version
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_02_registry_select_filters_stage_surface_and_tool_with_zero_imports()`
	# @uses :meth:`Df.Harness.Aspect.AspectSpec.AspectSpec.matches()`
	def select(self, stage: Stage, target: TargetDescriptor) -> tuple[AspectSpec, ...]:
		return tuple((s for s in self.all_specs() if s.matches(stage, target)))
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_01_hard_invariant_forbids_waivable_and_excludes_from_waivable_schema()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_01_aspect_catalog_registers_all_eight_df_analysis_specs_lazily()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_01_aspect_catalog_registers_wave1_specs_with_zero_check_imports()`
	def waivable_ids(self) -> frozenset[str]:
		return frozenset((s.id for s in self.waivable_specs()))
	# @used-by :meth:`AspectRegistry.waivable_ids()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`Df.Harness.Policy.PolicyPromptBuilder.PolicyPromptBuilder.__catalog_entries()`
	# @used-by :meth:`Df.Harness.Policy.PolicyReportValidator.PolicyReportValidator.validate_report()`
	# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_01_hard_invariant_forbids_waivable_and_excludes_from_waivable_schema()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_01_aspect_catalog_registers_git_staged_hard_invariants_lazily()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_01_aspect_catalog_registers_python_style_and_hard_invariant_sleep_budget_lazily()`
	def waivable_specs(self) -> tuple[AspectSpec, ...]:
		return tuple(sorted((s for s in self.all_specs() if s.waivable and Polarity.HARD_INVARIANT != s.polarity), key=lambda s: s.id))