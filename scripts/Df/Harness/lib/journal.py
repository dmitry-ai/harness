# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Codec.PathUriCodec import PathUriCodec
# 2026-11-26 "Create Df/Harness library for shared Harness helpers": https://github.com/dmitry-ai/harness/issues/379
# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
# Strip `file:///` scheme prefixes before Windows drive paths and trim trailing whitespace.
# @used-by :func:`check_stop_gate._strip_local_file_scheme()`
def dfh_strip_local_file_scheme(text: str) -> str:
	return PathUriCodec.strip_local_file_scheme(text)
# Resolve the canonical turns state directory for a Harness workspace root.
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._route_oc_turn_state()`
# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops.dfh_resolve_opencode_pre_invocation_target()`
# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops.dfh_resolve_pre_invocation_target()`
# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops.dfh_routed_pre_invocation_root()`
# @used-by :func:`Df.Harness.lib.lite_lease.dfh_follow_handoff_turns_dir()`
# @used-by :func:`Df.Harness.lib.lite_lease.dfh_resolve_effective_turns_dir()`
# @used-by :func:`Df.Harness.lib.lite_lease.dfh_same_turns_root()`
# @used-by :func:`check_pre_invocation._turns_dir()`
# @used-by :func:`check_stop_gate._turns_dir()`
# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.turns_dir_for_root()`
# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_routed_fallback()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.build_journal_metadata()`
# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.check_stop_state()`
# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.resolve_capture_provenance()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.build_journal_metadata()`
# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__resolve_routed_binding()`
# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__resolve_turns_dir()`
# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_unfinished_work_banner()`
# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__resolve_lite_lease()`
# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__resolve_policy()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__format_begin_response()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__sync_handed_off_pointer()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__write_active_pointer()`
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_handoff()`
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__load_corrupt_ag_state_context()`
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__load_opencode_state_context()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__turn_state_from_obj()`
# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.build_lite_override()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_segment_turn_state()`
# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.resolve_handoff_turns_dir()`
# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__turns_dir_for_root()`
# @used-by tests/221–240/230.py
def dfh_turns_dir(root: Path, *, explicit_only: bool=False) -> Path:
	try:
		# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
		from Df.Harness.lib.path_resolve import dfh_project_paths
		pp = dfh_project_paths(root, exact_root=True)
		if explicit_only:
			r = pp.turns_dir if pp.has_explicit_path('turns_dir') else (pp.data_dir / 'turns')
		else:
			r = pp.turns_dir
	except Exception:
		r = (root / '_/ꘖ/data/turns') if (root / '_/ꘖ').is_dir() else (root / 'ꘖ/data/turns')
	return r