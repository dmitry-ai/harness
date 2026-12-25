# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
@dataclass(frozen=True)
class TurnAspectPolicy:
	grants: dict[str, frozenset[str]] = field(default_factory=dict)
	restrictions: dict[str, frozenset[str]] = field(default_factory=dict)
	presets: frozenset[str] = frozenset()
	policy_sha256: str = ''
	policy_verification_required: bool = False
	pending_retry: bool = False
	# @used-by :meth:`TurnAspectPolicy.applied_event()`
	# @used-by :meth:`TurnAspectPolicy.is_active()`
	@staticmethod
	def __matches_surface(surfaces: frozenset[str] | None, surface: str) -> bool:
		return None is not surfaces and ('any' in surfaces or surface in surfaces)
	# @used-by :meth:`TurnAspectPolicy.from_dict()`
	# @used-by :meth:`TurnAspectPolicy.from_digest()`
	@staticmethod
	def __norm_surface_map(raw: Any) -> dict[str, frozenset[str]]:
		out: dict[str, frozenset[str]] = {}
		if isinstance(raw, Mapping):
			for key, vals in raw.items():
				aid = str(key or '').strip()
				if aid and isinstance(vals, (list, tuple, set, frozenset)):
					clean = frozenset((str(v).strip() for v in vals if str(v).strip()))
					if clean:
						out[aid] = clean
		return out
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	def applied_event(self, spec: AspectSpec, target: TargetDescriptor) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if Polarity.DEFAULT_ENFORCED == spec.polarity and spec.waivable and TurnAspectPolicy.__matches_surface(self.grants.get(spec.id), target.surface):
			r = {'action': 'GRANT', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
		elif Polarity.OPT_IN_RESTRICTION == spec.polarity and TurnAspectPolicy.__matches_surface(self.restrictions.get(spec.id), target.surface):
			r = {'action': 'RESTRICT', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
		return r
	# @used-by :func:`Df.Core.lib.lang.call._bind_named_param()`
	# @used-by :func:`Df.Core.lib.reflection.param.type.dfr_param_type()`
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_markdown_slop_issues()`
	# @used-by :func:`test_cdp_browser_aspect_checks._eval_pre_tool()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy_for_pre_tool()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__resolve_policy()`
	# @used-by :meth:`TurnAspectPolicy.from_dict()`
	# @used-by :meth:`TurnAspectPolicy.from_digest()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	@classmethod
	def empty(cls) -> TurnAspectPolicy:
		return cls()
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__retry_pending_policy()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.read_policy()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_08_app_aspect_pretool_and_select_before_io()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_09_staged_ast_guards_live_policy_and_ratchet()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_cdp_browser_aspect_checks.CdpBrowserAspectChecksTests.test_02_cdp_hard_invariants_cannot_be_waived_and_windows_lnk_is_waivable()`
	# @used-by :meth:`test_cdp_browser_aspect_checks.CdpBrowserAspectChecksTests.test_03_secondary_profile_grant_and_traversal_and_write_hardening()`
	# @used-by :meth:`test_cdp_browser_aspect_checks.CdpBrowserAspectChecksTests.test_04_browser_mcp_hard_invariants_lazy_selector_and_hot_hook_budgets()`
	# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_02_independent_chat_reply_and_plan_artifact_waivers_in_doc4_and_link6()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_02_scatter_banner_cli_hygiene_and_heading_numbering_checks_share_heading_tree()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_04_df_analysis_validator_resolves_policy_instances_and_persisted_repo()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_03_pretool_policy_grants_waive_nonpy_aspects()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_02_file6_refusal_banner_aspect_is_hard_invariant_and_wired_in_blocked_report()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_03_turn_aspect_policy_waivers_skip_checks_and_skip_ingestion_when_all_waived()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_05_journal_required_check_via_gate_engine_and_stop_gate_handoff_opt_out()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_05_r1_single_parse_pretool_policy_and_lite_non_deferral()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	@classmethod
	def from_dict(cls, data: Mapping[str, Any] | None) -> TurnAspectPolicy:
		if not isinstance(data, Mapping):
			r = cls.empty()
		else:
			eff = data.get('effective') if isinstance(data.get('effective'), Mapping) else {}
			grants = cls.__norm_surface_map(eff.get('grants'))
			restrictions = cls.__norm_surface_map(eff.get('restrictions'))
			raw_presets = data.get('presets')
			presets = frozenset((str(p).strip() for p in raw_presets if str(p).strip())) if isinstance(raw_presets, (list, tuple, set, frozenset)) else frozenset()
			r = cls(grants=grants, restrictions=restrictions, presets=presets, policy_sha256=str(data.get('policy_sha256') or '').strip(), policy_verification_required=bool(data.get('policy_verification_required')), pending_retry=bool(data.get('pending_retry')))
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	@classmethod
	def from_digest(cls, digest: Mapping[str, Any] | None) -> TurnAspectPolicy:
		if not isinstance(digest, Mapping):
			r = cls.empty()
		else:
			raw_presets = digest.get('presets')
			presets = frozenset((str(p).strip() for p in raw_presets if str(p).strip())) if isinstance(raw_presets, (list, tuple, set, frozenset)) else frozenset()
			r = cls(grants=cls.__norm_surface_map(digest.get('active_grants')), restrictions=cls.__norm_surface_map(digest.get('active_restrictions')), presets=presets, policy_sha256=str(digest.get('policy_sha256') or '').strip(), policy_verification_required=bool(digest.get('policy_verification_required')), pending_retry=bool(digest.get('pending_retry')))
		return r
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_01_turn_aspect_policy_polarities_and_from_dict()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	def is_active(self, spec: AspectSpec, target: TargetDescriptor) -> bool:
		if Polarity.HARD_INVARIANT == spec.polarity:
			r = True
		elif Polarity.OPT_IN_RESTRICTION == spec.polarity:
			r = TurnAspectPolicy.__matches_surface(self.restrictions.get(spec.id), target.surface)
		else:
			granted = spec.waivable and TurnAspectPolicy.__matches_surface(self.grants.get(spec.id), target.surface)
			r = not granted
		return r