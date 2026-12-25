# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
import re
# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
class StageAdapter:
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	__INACTIVE_TURN_STATUSES = frozenset({'abandoned', 'delivered', 'handed_off'})
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	__RULE_FILE_MARKERS = ('/\ua616/kb/', '/rules/', '/skills/', '/references/', '/platforms/')
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	__SCRATCH_ANSWER_RE = re.compile(r'^answer-([A-Za-z0-9_-]+)\.md$', re.IGNORECASE)
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	@staticmethod
	def __extract_path(args: dict[str, Any], cwd: str) -> str:
		raw = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('path') or '').strip()
		if not raw:
			r = ''
		else:
			p = Path(raw)
			r = str((Path(cwd) / p).resolve()) if cwd and (not p.is_absolute()) else raw
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_pointer_turn()`
	@classmethod
	def __follow_pointer_handoff(cls, tdir: Path | str, cid: str, ptr: Mapping[str, Any]) -> tuple[Path | str, Mapping[str, Any] | None]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		h_raw = str(ptr.get('handoff_target_root') or '').strip()
		if not h_raw:
			r: tuple[Path | str, Mapping[str, Any] | None] = (tdir, ptr)
		else:
			h_tdir = cls.__turns_dir_for_root(Path(h_raw))
			if None is h_tdir:
				r = (tdir, None)
			else:
				t_ptr = ActiveTurnPointer.read(h_tdir, cid)
				ptr_tk = str(ptr.get('turn_key') or '').strip()
				has_state = bool(ptr_tk) and (h_tdir / f'{ptr_tk}.json').is_file()
				r = (h_tdir, t_ptr if None is not t_ptr else (None if has_state else ptr))
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_pointer_turn()`
	@classmethod
	def __is_live_turn_state(cls, tdir: Path | str, tk: str) -> bool:
		st = cls.__read_turn_state_json(tdir, tk)
		return None is st or str(st.get('status') or '').strip().lower() not in cls.__INACTIVE_TURN_STATUSES
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	@staticmethod
	def __normalize_args(args: dict[str, Any]) -> dict[str, Any]:
		norm = dict(args)
		if 'CommandLine' not in norm and isinstance(norm.get('command'), str):
			norm['CommandLine'] = norm['command']
		return norm
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__is_live_turn_state()`
	# @used-by :meth:`StageAdapter.__scratch_target_allowed()`
	@staticmethod
	def __read_turn_state_json(tdir: Path | str, tk: str) -> dict[str, Any] | None:
		p = Path(tdir) / f'{tk}.json'
		r: dict[str, Any] | None = None
		if p.is_file():
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			import json
			if not HookWorkspaceLocator.is_link(p):
				try:
					obj = json.loads(p.read_text(encoding='utf-8'))
					r = obj if isinstance(obj, dict) else None
				except (OSError, ValueError):
					pass
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_policy_inputs()`
	@classmethod
	def __resolve_inferred_turn(cls, tdir: Path | str | None, cid: str | None, payload: Mapping[str, Any] | None, target_path: str | None) -> tuple[Path | str | None, str | None]:
		s_tdir, s_tk = cls.__resolve_scratch_target(target_path)
		if None is not s_tdir and s_tk:
			r: tuple[Path | str | None, str | None] = (s_tdir, s_tk) if cls.__scratch_target_allowed(s_tdir, s_tk, cid) else (tdir, None)
		elif isinstance(payload, Mapping) and None is not tdir and cid:
			r = cls.__resolve_pointer_turn(tdir, cid)
		else:
			r = (tdir, None)
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_inferred_turn()`
	@classmethod
	def __resolve_pointer_turn(cls, tdir: Path | str, cid: str) -> tuple[Path | str, str | None]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		ptr = ActiveTurnPointer.read(tdir, cid)
		eff_tdir, eff_tk = (tdir, None)
		if isinstance(ptr, Mapping) and 'child' != str(ptr.get('role') or '').strip().lower():
			eff_tdir, f_ptr = cls.__follow_pointer_handoff(tdir, cid, ptr)
			cand_tk = str(f_ptr.get('turn_key') or '').strip() if isinstance(f_ptr, Mapping) and 'child' != str(f_ptr.get('role') or '').strip().lower() else ''
			if cand_tk and cls.__is_live_turn_state(eff_tdir, cand_tk):
				eff_tk = cand_tk
		return (eff_tdir, eff_tk)
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	@classmethod
	def __resolve_policy_inputs(cls, *, root: Path | str | None, turns_dir: Path | str | None, conversation_id: str | None, turn_key: str | None, turn_state: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, target_path: str | None) -> tuple[Path | str | None, str | None, str | None, Mapping[str, Any] | None]:
		ts = turn_state if isinstance(turn_state, Mapping) else {}
		pol_doc = ts.get('aspect_policy') if isinstance(ts.get('aspect_policy'), Mapping) else None
		cid = conversation_id or str(ts.get('conversation_id') or '').strip() or None
		tk = turn_key or str(ts.get('key') or '').strip() or None
		tdir = turns_dir
		if None is pol_doc:
			tdir, cid = cls.__resolve_turns_and_cid(tdir, cid, root, payload)
			if not tk:
				tdir, tk = cls.__resolve_inferred_turn(tdir, cid, payload, target_path)
		return (tdir, cid, tk, pol_doc)
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_inferred_turn()`
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	@classmethod
	def __resolve_scratch_target(cls, target_path: str | None) -> tuple[Path | None, str | None]:
		r: tuple[Path | None, str | None] = (None, None)
		if target_path:
			p = Path(target_path)
			m = cls.__SCRATCH_ANSWER_RE.fullmatch(p.name)
			if None is not m and 'scratch' == p.parent.name.lower() and (cand := p.parent.parent / 'turns').is_dir():
				r = (cand, m.group(1))
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_policy_inputs()`
	@classmethod
	def __resolve_turns_and_cid(cls, tdir: Path | str | None, cid: str | None, root: Path | str | None, payload: Mapping[str, Any] | None) -> tuple[Path | str | None, str | None]:
		eff_tdir = tdir if None is not tdir else (cls.__turns_dir_for_root(Path(root)) if None is not root else None)
		eff_cid = cid
		if isinstance(payload, Mapping) and (None is eff_tdir or (not eff_cid)) and any((payload.get(k) for k in ('conversationId', 'conversation_id', 'cwd', 'sessionId', 'session_id', 'trajectory_id', 'transcriptPath', 'workspacePaths'))):
			from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
			p_cid, raw_root, _, p_found = HookWorkspaceLocator.resolve_payload_workspace(payload)
			eff_cid = eff_cid or p_cid or str(payload.get('trajectory_id') or payload.get('conversation_id') or payload.get('session_id') or '').strip() or None
			if None is eff_tdir:
				eff_tdir = p_found[1] if None is not p_found else (cls.__turns_dir_for_root(raw_root) if None is not raw_root else None)
		return (eff_tdir, eff_cid)
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	@staticmethod
	def __retry_pending_policy(turns_dir: Path | str | None, turn_key: str | None, conversation_id: str | None, policy: TurnAspectPolicy) -> TurnAspectPolicy:
		r = policy
		tk = str(turn_key or '').strip()
		if policy.pending_retry and None is not turns_dir and tk:
			try:
				from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
				retried = PolicyCompilerService.maybe_retry_pending(turns_dir, tk, conversation_id=str(conversation_id or '').strip() or None)
				r = TurnAspectPolicy.from_dict(retried) if isinstance(retried, Mapping) else StageAdapter.resolve_policy(turns_dir=turns_dir, conversation_id=conversation_id, turn_key=tk)
			except (OSError, RuntimeError, TimeoutError, ValueError):
				r = policy
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__resolve_inferred_turn()`
	@classmethod
	def __scratch_target_allowed(cls, s_tdir: Path, s_tk: str, cid: str | None) -> bool:
		st = cls.__read_turn_state_json(s_tdir, s_tk)
		if None is st or str(st.get('status') or '').strip().lower() in cls.__INACTIVE_TURN_STATUSES:
			r = False
		elif not cid:
			r = True
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			ptr = ActiveTurnPointer.read(s_tdir, cid)
			is_child = isinstance(ptr, Mapping) and 'child' == str(ptr.get('role') or '').strip().lower()
			r = (not is_child) and str(st.get('conversation_id') or '').strip().lower() == cid.strip().lower()
		return r
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`StageAdapter.__follow_pointer_handoff()`
	# @used-by :meth:`StageAdapter.__resolve_turns_and_cid()`
	@staticmethod
	def __turns_dir_for_root(root_path: Path) -> Path | None:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		found = HookWorkspaceLocator.fast_turns_dir(root_path)
		if None is not found:
			r: Path | None = found[1]
		else:
			from Df.Harness.lib import journal as dfh_journal
			r = dfh_journal.dfh_turns_dir(root_path, explicit_only=True)
		return r
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_06_r1_fixes_scratch_ownership_stale_pointer_historical_isolation_and_custom_overlay()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog()`
	@classmethod
	def allows_aspect_for_turn(cls, aspect_id: str, surface: str, *, root: Path | str | None=None, turns_dir: Path | str | None=None, conversation_id: str | None=None, turn_key: str | None=None, turn_state: Mapping[str, Any] | None=None, payload: Mapping[str, Any] | None=None, policy: TurnAspectPolicy | None=None, target_path: str | None=None) -> bool:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		spec = AspectCatalog.default_registry().get(aspect_id)
		r = False
		if None is not spec and ('any' in spec.allowed_surfaces or surface in spec.allowed_surfaces):
			if None is not policy:
				eff_pol = policy
			else:
				tdir, cid, tk, pol_doc = cls.__resolve_policy_inputs(root=root, turns_dir=turns_dir, conversation_id=conversation_id, turn_key=turn_key, turn_state=turn_state, payload=payload, target_path=target_path)
				eff_pol = cls.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc=pol_doc)
			r = not eff_pol.is_active(spec, TargetDescriptor(surface=surface))
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_markdown_slop_issues()`
	# @used-by :func:`test_df_analysis_aspect_checks._make_ctx()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.composite_targets()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_blocked_report()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__eval_segment()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_01_stage_context_heading_tree_is_lazy_and_memoized()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_02_scatter_banner_cli_hygiene_and_heading_numbering_checks_share_heading_tree()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_01_aspect_catalog_sub_registry_and_stage_context_memoized_doc4_scan()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_05_r1_fixes_transcript_path_session_id_link6_regex_and_doc4_ratchet_parity()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_02_file6_refusal_banner_aspect_is_hard_invariant_and_wired_in_blocked_report()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_02_evidence_index_provider_ingests_once_across_all_six_atomic_checks()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_03_turn_aspect_policy_waivers_skip_checks_and_skip_ingestion_when_all_waived()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_05_project_root_key_none_root_guard_and_lazy_prepopulated_index_hydration()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_01_stage_context_evidence_index_is_lazy_and_memoized()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	@staticmethod
	def for_answer_prepare(raw_text: str, *, surface: str='chat_reply', path: str='', segment_id: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		ext = Path(path).suffix.lower() if path else '.md'
		tgt = TargetDescriptor(surface=surface, path=path, file_ext=ext, segment_id=segment_id)
		return (tgt, StageContext(stage=Stage.ANSWER_PREPARE, target=tgt, raw_text=raw_text, baseline_text=None, extra=extra, allow_disk_baseline=False, policy=policy))
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify_per_file()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_09_staged_ast_guards_live_policy_and_ratchet()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_01_stage_context_heading_tree_is_lazy_and_memoized()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_01_aspect_catalog_registers_nonpy_specs_lazily_and_js_lexer_provider_memoizes()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_02_nonpy_atomic_checks_enforce_magento_scope_and_share_repo_and_lexer_cache()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_03_staged_checks_enforce_hook_specs_ast_guards_and_gate_policy_invariants()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_02_code1_atomic_checks_share_single_analysis_and_match_baseline_ratchet()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_03_test_sleep_budget_blocks_direct_sleep_unoverridden_canary_and_watchdog_and_exempts_live()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_06_r1_test_sleep_budget_ast_scoping_and_line_order()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root()`
	@staticmethod
	def for_git_staged(rel_path: str, staged_text: str, *, baseline_text: str | None=None, repo_root: str='', surface: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		ext = Path(rel_path).suffix.lower()
		tgt = TargetDescriptor(surface=StageAdapter.infer_surface(rel_path, surface), path=rel_path, file_ext=ext, repo_root=repo_root)
		return (tgt, StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=staged_text, baseline_text=baseline_text, extra=extra, allow_disk_baseline=False, policy=policy))
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :func:`test_cdp_browser_aspect_checks._eval_pre_tool()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.check()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_01_failfast_mutator_normalizes_and_denies_via_gate_engine()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_03_scratch_drafts_skip_root_scan_and_stateless_payloads_skip_policy_disk_io()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_01_file_tools_and_shell_bypasses_into_turns_dir_are_denied()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root()`
	@staticmethod
	def for_pre_tool(payload: dict[str, Any], *, raw_text: str | None=None, baseline_text: str | None=None, surface: str | None=None, extra: dict[str, Any] | None=None, allow_disk_baseline: bool | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		tc = payload.get('toolCall') if isinstance(payload.get('toolCall'), dict) else {}
		name = str(tc.get('name') or '').strip()
		args = StageAdapter.__normalize_args(tc.get('args') if isinstance(tc.get('args'), dict) else {})
		cwd = str(payload.get('cwd') or '').strip()
		path = StageAdapter.__extract_path(args, cwd)
		ext = Path(path).suffix.lower() if path else ''
		eff_raw = args['Content'] if None is raw_text and 'write_file' == name and isinstance(args.get('Content'), str) else raw_text
		tgt = TargetDescriptor(surface=StageAdapter.infer_surface(path, surface), path=path, tool_name=name or None, file_ext=ext, repo_root=cwd)
		return (tgt, StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text=eff_raw, baseline_text=baseline_text, tool_args=args, payload=payload, extra=extra, allow_disk_baseline=allow_disk_baseline, policy=policy))
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_05_journal_required_check_via_gate_engine_and_stop_gate_handoff_opt_out()`
	@staticmethod
	def for_turn_stop(state: dict[str, Any], *, raw_text: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		prep = state.get('prepared') if isinstance(state.get('prepared'), dict) else {}
		path = str(prep.get('response_file') or '').strip()
		tgt = TargetDescriptor(surface='chat_reply', path=path, file_ext='.md')
		return (tgt, StageContext(stage=Stage.TURN_STOP, target=tgt, raw_text=raw_text, baseline_text=None, payload=state, extra=extra, allow_disk_baseline=False, policy=policy))
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__evaluate()`
	# @used-by :meth:`StageAdapter.for_git_staged()`
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	@classmethod
	def infer_surface(cls, path: str, explicit: str | None=None) -> str:
		if explicit:
			r = explicit
		elif not path:
			r = 'any'
		else:
			norm = '/' + path.replace('\\', '/').lower().lstrip('/')
			ext = Path(norm).suffix
			if '.md' == ext:
				if '/data/scratch/answer-' in norm:
					r = 'chat_reply'
				elif any((m in norm for m in cls.__RULE_FILE_MARKERS)):
					r = 'rule_file'
				else:
					r = 'markdown_file'
			else:
				r = 'code_file' if ext else 'any'
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.resolve_answer_policy()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__load_live_turn_policy()`
	# @used-by :meth:`StageAdapter.__retry_pending_policy()`
	# @used-by :meth:`StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`StageAdapter.resolve_policy_for_pre_tool()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	@staticmethod
	def resolve_policy(*, turns_dir: Path | str | None=None, conversation_id: str | None=None, turn_key: str | None=None, policy_doc: Mapping[str, Any] | None=None, digest: Mapping[str, Any] | None=None) -> TurnAspectPolicy:
		if isinstance(digest, Mapping):
			r = TurnAspectPolicy.from_digest(digest)
		elif isinstance(policy_doc, Mapping):
			r = TurnAspectPolicy.from_dict(policy_doc)
		elif None is not turns_dir and str(turn_key or '').strip():
			tk, cid = (str(turn_key).strip(), str(conversation_id or '').strip())
			dig = None
			if cid:
				from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
				dig = ActivePolicyProjection.read_digest(turns_dir, cid, tk)
			if isinstance(dig, Mapping):
				r = TurnAspectPolicy.from_digest(dig)
			else:
				from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
				r = TurnPolicyRepository.read_policy(turns_dir, tk)
		else:
			r = TurnAspectPolicy.empty()
		return r
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_nonpy()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_python()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_03_pretool_retry_caps_at_single_attempt_and_keeps_hot_hook_budget_clean()`
	@classmethod
	def resolve_policy_for_pre_tool(cls, payload: Mapping[str, Any] | None, *, target_path: str | None=None) -> TurnAspectPolicy:
		has_cid = isinstance(payload, Mapping) and any((payload.get(k) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'trajectory_id', 'transcriptPath')))
		s_tdir, s_tk = cls.__resolve_scratch_target(target_path)
		has_scratch = None is not s_tdir and bool(s_tk) and (s_tdir / f'{s_tk}.json').is_file()
		if not (has_cid or has_scratch):
			r = TurnAspectPolicy.empty()
		else:
			tdir, cid, tk, pol_doc = cls.__resolve_policy_inputs(root=None, turns_dir=None, conversation_id=None, turn_key=None, turn_state=None, payload=payload, target_path=target_path)
			# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
			r = cls.__retry_pending_policy(tdir, tk, cid, cls.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc=pol_doc))
		return r