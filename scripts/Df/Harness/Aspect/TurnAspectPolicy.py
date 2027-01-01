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
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	ANALYTICAL_PRESET = 'analytical'
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	EMERGENCY_PRESET = 'emergency'
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	FREESTYLE_PRESET = 'freestyle'
	FREESTYLE_PROTECTED_ASPECTS = frozenset({'browser.mcp_config_autoconnect', 'browser.profile_access', 'browser.user_tab_guard', 'cdp.active_port', 'cdp.cookie_storage', 'cdp.loopback_script', 'cdp.windows_lnk_max_path', 'file3.journal_required', 'file3.turn_state_perimeter', 'gate.browser_mcp', 'gate.cdp_bypass', 'gate.epistemic_convergence', 'gate.journal_write', 'gate.review_prompt', 'gate.reviewer_isolation'})
	# 2026-12-31
	# "Distinguish intrinsic read-only freestyle from user freestyle in TurnAspectPolicy":
	# https://github.com/dmitry-ai/harness/issues/1486
	INTRINSIC_FREESTYLE_PRESET = 'intrinsic_freestyle'
	UNRESTRICTED_PRESET = 'unrestricted'
	grants: dict[str, frozenset[str]] = field(default_factory=dict)
	restrictions: dict[str, frozenset[str]] = field(default_factory=dict)
	presets: frozenset[str] = frozenset()
	policy_sha256: str = ''
	policy_verification_required: bool = False
	pending_retry: bool = False
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	# @used-by :meth:`TurnAspectPolicy.applied_event()`
	def __free_or_analytical_action(self) -> str:
		return 'PRESET_FREESTYLE' if self.is_freestyle() else 'PRESET_ANALYTICAL'
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	# @used-by :meth:`TurnAspectPolicy.applied_event()`
	# @used-by :meth:`TurnAspectPolicy.is_active()`
	def __is_free_or_analytical(self) -> bool:
		return self.is_freestyle() or self.is_analytical()
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @used-by tests/101–120/103.py::T103::t3
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/145.py::T145::t9
	# @used-by tests/141–160/153.py::T153::t7
	# @used-by tests/21–40/36.py::T36::t4
	# @used-by tests/21–40/36.py::T36::t8
	def applied_event(self, spec: AspectSpec, target: TargetDescriptor) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		if self.is_emergency():
			r = {'action': 'PRESET_EMERGENCY', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
		# 2026-12-29
		# "Implement FreestyleOverrideStore policy preset and CLI":
		# https://github.com/dmitry-ai/harness/issues/1283
		# 2026-12-30
		# "Add turn-scoped analytical preset to Control Plane policy compiler":
		# https://github.com/dmitry-ai/harness/issues/1338
		elif Polarity.OPT_IN_RESTRICTION == spec.polarity and (not self.is_unrestricted()) and (not self.__is_free_or_analytical()) and TurnAspectPolicy.__matches_surface(self.restrictions.get(spec.id), target.surface):
			r = {'action': 'RESTRICT', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
		elif Polarity.DEFAULT_ENFORCED == spec.polarity and spec.waivable:
			if self.is_unrestricted():
				r = {'action': 'PRESET_UNRESTRICTED', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
			# 2026-12-29
			# "Implement FreestyleOverrideStore policy preset and CLI":
			# https://github.com/dmitry-ai/harness/issues/1283
			# 2026-12-30
			# "Add turn-scoped analytical preset to Control Plane policy compiler":
			# https://github.com/dmitry-ai/harness/issues/1338
			elif self.__is_free_or_analytical() and spec.id not in self.FREESTYLE_PROTECTED_ASPECTS:
				r = {'action': self.__free_or_analytical_action(), 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
			elif TurnAspectPolicy.__matches_surface(self.grants.get(spec.id), target.surface):
				r = {'action': 'GRANT', 'aspect_id': spec.id, 'policy_sha256': self.policy_sha256, 'surface': target.surface}
		return r
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__resolve_release_mode()`
	# @used-by :meth:`Df.Harness.Arch.DesignlessCodeDiffCapSpecification.DesignlessCodeDiffCapSpecification.__is_waived()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.__policy_flags()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.is_aspect_waived()`
	# @used-by :meth:`Df.Harness.Arch.SubtaskSliceSpecification.SubtaskSliceSpecification.is_waived()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.__policy_flags()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.__policy_flags()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__check_turn_perimeter()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__policy_allows_journal()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.__code_size_flags()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.is_waived()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__policy_grants()`
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__apply_policy_override()`
	# @used-by tests/101–120/117.py::T117::t5
	# @used-by tests/141–160/151.py::T151::t1
	# @used-by tests/141–160/151.py::T151::t2
	# @used-by tests/141–160/151.py::T151::t3
	# @used-by tests/141–160/151.py::T151::t4
	# @used-by tests/141–160/151.py::T151::t6
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/151.py::T151::t8
	# @used-by tests/21–40/36.py::T36::t10
	# @used-by tests/21–40/36.py::T36::t4
	# @used-by tests/41–60/42.py::T42::t4
	# @used-by tests/41–60/42.py::T42::t6
	# @used-by tests/41–60/56.py::T56::t11
	# @used-by tests/41–60/56.py::T56::t5
	def grants_aspect(self, aspect_id: str, surface: str='any') -> bool:
		return self.is_unrestricted() or TurnAspectPolicy.__matches_surface(self.grants.get(aspect_id), surface)
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_checks()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by tests/101–120/103.py::T103::t3
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/145.py::T145::t9
	# @used-by tests/141–160/153.py::T153::t7
	# @used-by tests/21–40/36.py::T36::t3
	# @used-by tests/21–40/36.py::T36::t4
	# @used-by tests/21–40/36.py::T36::t8
	def is_active(self, spec: AspectSpec, target: TargetDescriptor) -> bool:
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		if self.is_emergency():
			r = False
		elif Polarity.HARD_INVARIANT == spec.polarity:
			r = True
		elif Polarity.OPT_IN_RESTRICTION == spec.polarity:
			# 2026-12-29
			# "Implement FreestyleOverrideStore policy preset and CLI":
			# https://github.com/dmitry-ai/harness/issues/1283
			# 2026-12-30
			# "Add turn-scoped analytical preset to Control Plane policy compiler":
			# https://github.com/dmitry-ai/harness/issues/1338
			r = (not self.is_unrestricted()) and (not self.__is_free_or_analytical()) and TurnAspectPolicy.__matches_surface(self.restrictions.get(spec.id), target.surface)
		else:
			# 2026-12-29
			# "Implement FreestyleOverrideStore policy preset and CLI":
			# https://github.com/dmitry-ai/harness/issues/1283
			# 2026-12-30
			# "Add turn-scoped analytical preset to Control Plane policy compiler":
			# https://github.com/dmitry-ai/harness/issues/1338
			fs_waived = self.__is_free_or_analytical() and spec.id not in self.FREESTYLE_PROTECTED_ASPECTS
			waived = spec.waivable and (self.is_unrestricted() or fs_waived or TurnAspectPolicy.__matches_surface(self.grants.get(spec.id), target.surface))
			r = not waived
		return r
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.refresh_on_pre_tool_denial()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy_for_pre_tool()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.enforce_pre_tool_policy()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.strip_analytical()`
	# @used-by :meth:`TurnAspectPolicy.__is_free_or_analytical()`
	# @used-by tests/141–160/151.py::T151::t10
	# @used-by tests/141–160/152.py::T152::t7
	# @used-by tests/141–160/153.py::T153::t7
	# @used-by tests/161–180/175.py::T175::t4
	def is_analytical(self) -> bool:
		return any((self.ANALYTICAL_PRESET == str(p or '').strip().lower() for p in self.presets))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__resolve_release_mode()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__verify_mutating()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__is_emergency_active()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyCompletionSpecification.EmergencyCompletionSpecification.overlay_policy()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.overlay_policy()`
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__validate_emergency_skip()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_commit_msg()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_commit()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_push()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.validate()`
	# @used-by :meth:`TurnAspectPolicy.applied_event()`
	# @used-by :meth:`TurnAspectPolicy.is_active()`
	# @used-by :meth:`TurnAspectPolicy.is_unrestricted()`
	# @used-by tests/101–120/103.py::T103::t12
	# @used-by tests/101–120/103.py::T103::t14
	# @used-by tests/101–120/103.py::T103::t15
	# @used-by tests/101–120/103.py::T103::t3
	# @used-by tests/101–120/103.py::T103::t4
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/151.py::T151::t2
	# @used-by tests/141–160/151.py::T151::t3
	# @used-by tests/141–160/151.py::T151::t4
	# @used-by tests/141–160/151.py::T151::t6
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/151.py::T151::t8
	# @used-by tests/141–160/151.py::T151::t9
	def is_emergency(self) -> bool:
		return any((self.EMERGENCY_PRESET == str(p or '').strip().lower() for p in self.presets))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__resolve_release_mode()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.overlay_policy()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.overlay_policy()`
	# @used-by :meth:`TurnAspectPolicy.__free_or_analytical_action()`
	# @used-by :meth:`TurnAspectPolicy.__is_free_or_analytical()`
	# @used-by :meth:`TurnAspectPolicy.is_unrestricted_cli()`
	# @used-by tests/101–120/117.py::T117::t5
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t14
	# @used-by tests/141–160/145.py::T145::t4
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/151.py::T151::t3
	# @used-by tests/141–160/151.py::T151::t4
	# @used-by tests/141–160/151.py::T151::t6
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/151.py::T151::t8
	# @used-by tests/141–160/151.py::T151::t9
	def is_freestyle(self) -> bool:
		return any((self.FREESTYLE_PRESET == str(p or '').strip().lower() for p in self.presets))
	# 2026-12-31
	# "Distinguish intrinsic read-only freestyle from user freestyle in TurnAspectPolicy":
	# https://github.com/dmitry-ai/harness/issues/1486
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__resolve_release_mode()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.overlay_policy()`
	# @used-by :meth:`TurnAspectPolicy.is_unrestricted_cli()`
	# @used-by :meth:`TurnAspectPolicy.without_intrinsic_freestyle()`
	# @used-by tests/141–160/145.py::T145::t14
	def is_intrinsic_freestyle(self) -> bool:
		return any((self.INTRINSIC_FREESTYLE_PRESET == str(p or '').strip().lower() for p in self.presets))
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Arch.DesignlessCodeDiffCapSpecification.DesignlessCodeDiffCapSpecification.__is_waived()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.is_aspect_waived()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.check_modified_tests()`
	# @used-by :meth:`Df.Harness.Arch.SubtaskSliceSpecification.SubtaskSliceSpecification.is_waived()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__policy_allows_journal()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__expand_aggregate_policy()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.filter_unwaived_paths()`
	# @used-by :meth:`Df.Harness.Git.WorktreeAtomicityVerifier.WorktreeAtomicityVerifier.__policy_grants()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__apply_policy_override()`
	# @used-by :meth:`TurnAspectPolicy.applied_event()`
	# @used-by :meth:`TurnAspectPolicy.grants_aspect()`
	# @used-by :meth:`TurnAspectPolicy.is_active()`
	# @used-by :meth:`TurnAspectPolicy.is_unrestricted_cli()`
	# @used-by tests/101–120/103.py::T103::t3
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/21–40/36.py::T36::t4
	# @used-by tests/21–40/36.py::T36::t8
	def is_unrestricted(self) -> bool:
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		return self.is_emergency() or any((self.UNRESTRICTED_PRESET == str(p or '').strip().lower() for p in self.presets))
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__verify_mutating()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_commit_msg()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_commit()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_push()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__apply_policy_override()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.validate()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_agent_staged()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.is_waived()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticFirewallPolicyGate.HermeticFirewallPolicyGate.is_unrestricted_cli()`
	# @used-by tests/101–120/117.py::T117::t5
	def is_unrestricted_cli(self) -> bool:
		return self.is_unrestricted() or (self.is_freestyle() and (not self.is_intrinsic_freestyle()))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyCompletionSpecification.EmergencyCompletionSpecification.overlay_policy()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.overlay_policy()`
	# @used-by tests/101–120/103.py::T103::t3
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/101–120/117.py::T117::t1
	# @used-by tests/101–120/117.py::T117::t2
	# @used-by tests/101–120/117.py::T117::t5
	# @used-by tests/141–160/151.py::T151::t2
	# @used-by tests/141–160/151.py::T151::t4
	# @used-by tests/181–200/182.py::T182::t18
	# @used-by tests/201–220/201.py::T201::t9
	# @used-by tests/221–240/227.py::T227::t13
	# @used-by tests/221–240/231.py::T231::t4
	def with_emergency(self, active: bool) -> TurnAspectPolicy:
		nxt = set(self.presets)
		nxt.add(self.EMERGENCY_PRESET) if active else nxt.discard(self.EMERGENCY_PRESET)
		return TurnAspectPolicy(grants=self.grants, restrictions=self.restrictions, presets=frozenset(nxt), policy_sha256=self.policy_sha256, policy_verification_required=self.policy_verification_required, pending_retry=self.pending_retry)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# 2026-12-31
	# "Distinguish intrinsic read-only freestyle from user freestyle in TurnAspectPolicy":
	# https://github.com/dmitry-ai/harness/issues/1486
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.overlay_policy()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.overlay_policy()`
	# @used-by :meth:`TurnAspectPolicy.without_intrinsic_freestyle()`
	# @used-by tests/101–120/117.py::T117::t10
	# @used-by tests/101–120/117.py::T117::t5
	# @used-by tests/101–120/117.py::T117::t6
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t14
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/145.py::T145::t9
	# @used-by tests/181–200/182.py::T182::t18
	# @used-by tests/201–220/201.py::T201::t10
	# @used-by tests/201–220/201.py::T201::t9
	# @used-by tests/221–240/223.py::T223::t6
	# @used-by tests/221–240/223.py::T223::t7
	# @used-by tests/221–240/231.py::T231::t4
	# @used-by tests/241–260/251.py::T251::t5
	# @used-by tests/241–260/257.py::T257::t6
	def with_freestyle(self, active: bool, *, intrinsic: bool=False) -> TurnAspectPolicy:
		nxt = set(self.presets)
		if not active:
			nxt.discard(self.FREESTYLE_PRESET)
			nxt.discard(self.INTRINSIC_FREESTYLE_PRESET)
		else:
			nxt.add(self.FREESTYLE_PRESET)
			nxt.add(self.INTRINSIC_FREESTYLE_PRESET) if intrinsic else nxt.discard(self.INTRINSIC_FREESTYLE_PRESET)
		return TurnAspectPolicy(grants=self.grants, restrictions=self.restrictions, presets=frozenset(nxt), policy_sha256=self.policy_sha256, policy_verification_required=self.policy_verification_required, pending_retry=self.pending_retry)
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.filter_unwaived_paths()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_agent_staged()`
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.is_waived()`
	# @used-by tests/101–120/117.py::T117::t5
	def without_intrinsic_freestyle(self) -> TurnAspectPolicy:
		return self.with_freestyle(False) if self.is_intrinsic_freestyle() else self
	# @used-by :meth:`TurnAspectPolicy.applied_event()`
	# @used-by :meth:`TurnAspectPolicy.grants_aspect()`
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
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_markdown_slop_issues()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.resolve_policy()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy_for_pre_tool()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__probe_emergency_mutating()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_commit_msg()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_commit()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_push()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.validate()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__resolve_scope_policy()`
	# @used-by :meth:`TurnAspectPolicy.from_dict()`
	# @used-by :meth:`TurnAspectPolicy.from_digest()`
	# @used-by tests/101–120/103.py::T103::t12
	# @used-by tests/101–120/103.py::T103::t3
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/101–120/114.py
	# @used-by tests/101–120/114.py::T114::_iso
	# @used-by tests/101–120/115.py::T115::t1
	# @used-by tests/101–120/115.py::T115::t2
	# @used-by tests/101–120/115.py::T115::t3
	# @used-by tests/101–120/115.py::T115::t4
	# @used-by tests/101–120/115.py::T115::t8
	# @used-by tests/101–120/115.py::T115::t9
	# @used-by tests/101–120/117.py::T117::t1
	# @used-by tests/101–120/117.py::T117::t10
	# @used-by tests/101–120/117.py::T117::t2
	# @used-by tests/101–120/117.py::T117::t5
	# @used-by tests/101–120/117.py::T117::t6
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/141–160/142.py::T142::t2
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t14
	# @used-by tests/141–160/145.py::T145::t4
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/145.py::T145::t9
	# @used-by tests/141–160/151.py::T151::t2
	# @used-by tests/141–160/151.py::T151::t4
	# @used-by tests/141–160/151.py::T151::t9
	# @used-by tests/141–160/154.py::T154::t7
	# @used-by tests/161–180/166.py::T166::_run_close_verify
	# @used-by tests/161–180/166.py::T166::_run_lib_turn_audit
	# @used-by tests/161–180/166.py::T166::_run_turn_audit
	# @used-by tests/161–180/166.py::T166::t12
	# @used-by tests/161–180/166.py::T166::t6
	# @used-by tests/161–180/166.py::T166::t8
	# @used-by tests/161–180/166.py::T166::t9
	# @used-by tests/181–200/182.py::T182::t18
	# @used-by tests/181–200/193.py
	# @used-by tests/1–20/20.py::T20::t6
	# @used-by tests/201–220/201.py::T201::t10
	# @used-by tests/201–220/201.py::T201::t3
	# @used-by tests/201–220/201.py::T201::t4
	# @used-by tests/201–220/201.py::T201::t8
	# @used-by tests/201–220/201.py::T201::t9
	# @used-by tests/201–220/204.py::T204::t11
	# @used-by tests/201–220/204.py::T204::t2
	# @used-by tests/201–220/204.py::T204::t7
	# @used-by tests/201–220/204.py::T204::t8
	# @used-by tests/201–220/205.py::T205::t11
	# @used-by tests/201–220/205.py::T205::t12
	# @used-by tests/201–220/205.py::T205::t13
	# @used-by tests/201–220/205.py::T205::t14
	# @used-by tests/201–220/212.py::T212::t4
	# @used-by tests/201–220/212.py::T212::t6
	# @used-by tests/201–220/213.py::T213::t13
	# @used-by tests/21–40/26.py::T26::t8
	# @used-by tests/21–40/31.py::T31::t10
	# @used-by tests/21–40/36.py::T36::t10
	# @used-by tests/21–40/36.py::T36::t11
	# @used-by tests/21–40/36.py::T36::t12
	# @used-by tests/21–40/36.py::T36::t13
	# @used-by tests/21–40/36.py::T36::t14
	# @used-by tests/21–40/36.py::T36::t3
	# @used-by tests/21–40/36.py::T36::t4
	# @used-by tests/21–40/37.py
	# @used-by tests/21–40/37.py::T37::t1
	# @used-by tests/21–40/37.py::T37::t10
	# @used-by tests/21–40/37.py::T37::t11
	# @used-by tests/21–40/37.py::T37::t12
	# @used-by tests/21–40/37.py::T37::t19
	# @used-by tests/21–40/37.py::T37::t2
	# @used-by tests/21–40/37.py::T37::t6
	# @used-by tests/21–40/37.py::T37::t8
	# @used-by tests/221–240/221.py::T221::t1
	# @used-by tests/221–240/221.py::T221::t2
	# @used-by tests/221–240/221.py::T221::t3
	# @used-by tests/221–240/223.py::T223::t10
	# @used-by tests/221–240/223.py::T223::t6
	# @used-by tests/221–240/223.py::T223::t7
	# @used-by tests/221–240/226.py::T226::t4
	# @used-by tests/221–240/227.py::T227::t13
	# @used-by tests/221–240/227.py::T227::t6
	# @used-by tests/221–240/227.py::T227::t8
	# @used-by tests/221–240/228.py::T228::t5
	# @used-by tests/221–240/231.py::T231::t4
	# @used-by tests/221–240/232.py::T232::t4
	# @used-by tests/241–260/251.py::T251::t5
	# @used-by tests/241–260/257.py::T257::t1
	# @used-by tests/241–260/257.py::T257::t6
	# @used-by tests/41–60/50.py::T50::t7
	# @used-by tests/41–60/55.py::T55::t4
	# @used-by tests/61–80/63.py::T63::t14
	# @used-by tests/61–80/63.py::T63::t3
	# @used-by tests/61–80/66.py::T66::t1
	# @used-by tests/61–80/66.py::T66::t2
	# @used-by tests/61–80/66.py::T66::t3
	# @used-by tests/61–80/66.py::T66::t4
	# @used-by tests/61–80/66.py::T66::t7
	# @used-by tests/61–80/66.py::T66::t8
	# @used-by tests/61–80/75.py::T75::t10
	# @used-by tests/61–80/75.py::T75::t12
	# @used-by tests/61–80/75.py::T75::t14
	# @used-by tests/61–80/75.py::T75::t2
	# @used-by tests/61–80/75.py::T75::t4
	# @used-by tests/61–80/75.py::T75::t5
	# @used-by tests/61–80/75.py::T75::t6
	# @used-by tests/61–80/75.py::T75::t7
	# @used-by tests/61–80/75.py::T75::t8
	# @used-by tests/61–80/75.py::T75::t9
	# @used-by tests/61–80/76.py::T76::t5
	# @used-by tests/61–80/76.py::T76::t6
	# @used-by tests/61–80/76.py::T76::t9
	# @used-by tests/61–80/77.py::T77::t5
	# @used-by tests/61–80/78.py::T78::t1
	# @used-by tests/61–80/78.py::T78::t2
	# @used-by tests/61–80/78.py::T78::t3
	# @used-by tests/61–80/78.py::T78::t4
	# @used-by tests/61–80/79.py::T79::t4
	# @used-by tests/61–80/80.py::T80::t2
	# @used-by tests/81–100/82.py
	# @used-by tests/81–100/82.py::T82::_edit_scope_ctx
	# @used-by tests/81–100/82.py::T82::t3
	# @used-by tests/81–100/82.py::T82::t4
	# @used-by tests/81–100/89.py::T89::t11
	# @used-by tests/81–100/89.py::T89::t4
	# @used-by tests/81–100/89.py::T89::t5
	# @used-by tests/81–100/89.py::T89::t6
	# @used-by tests/81–100/89.py::T89::t8
	# @used-by tests/81–100/89.py::T89::t9
	# @used-by tests/81–100/97.py::T97::_hermetic
	@classmethod
	def empty(cls) -> TurnAspectPolicy:
		return cls()
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__resolve_policy()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__run_locked()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.read_policy()`
	# @used-by tests/101–120/116.py::T116::_answer_ctx
	# @used-by tests/101–120/117.py::T117::t5
	# @used-by tests/1–20/20.py::T20::t9
	# @used-by tests/21–40/25.py::T25::t2
	# @used-by tests/21–40/25.py::T25::t3
	# @used-by tests/21–40/36.py::T36::t8
	@classmethod
	def from_dict(cls, data: Mapping[str, Any] | None) -> TurnAspectPolicy:
		if not isinstance(data, Mapping):
			r = cls.empty()
		else:
			eff = data.get('effective') if isinstance(data.get('effective'), Mapping) else {}
			grants = cls.__norm_surface_map(eff.get('grants'))
			restrictions = cls.__norm_surface_map(eff.get('restrictions'))
			raw_presets = data.get('presets')
			# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
			presets = frozenset((str(p).strip().lower() for p in raw_presets if str(p).strip())) if isinstance(raw_presets, (list, tuple, set, frozenset)) else frozenset()
			r = cls(grants=grants, restrictions=restrictions, presets=presets, policy_sha256=str(data.get('policy_sha256') or '').strip(), policy_verification_required=bool(data.get('policy_verification_required')), pending_retry=bool(data.get('pending_retry')))
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by tests/21–40/36.py::T36::t8
	@classmethod
	def from_digest(cls, digest: Mapping[str, Any] | None) -> TurnAspectPolicy:
		if not isinstance(digest, Mapping):
			r = cls.empty()
		else:
			raw_presets = digest.get('presets')
			# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
			presets = frozenset((str(p).strip().lower() for p in raw_presets if str(p).strip())) if isinstance(raw_presets, (list, tuple, set, frozenset)) else frozenset()
			r = cls(grants=cls.__norm_surface_map(digest.get('active_grants')), restrictions=cls.__norm_surface_map(digest.get('active_restrictions')), presets=presets, policy_sha256=str(digest.get('policy_sha256') or '').strip(), policy_verification_required=bool(digest.get('policy_verification_required')), pending_retry=bool(digest.get('pending_retry')))
		return r