# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.lib.completion_core import dfh_now
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import re
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_disable()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_enable()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_status()`
class LiteOverrideStore:
	SCHEMA_VERSION = 1
	VALID_STATUSES = ('active', 'consumed', 'prepared_for_delivery', 'revoked')
	__MUTABLE_STATUSES = ('active', 'prepared_for_delivery')
	__SAFE_KEY_RE = re.compile(r'^[A-Za-z0-9._-]+$')
	__TERMINAL_STATUSES = ('consumed', 'revoked')
	# @used-by :meth:`LiteOverrideStore.enable()`
	@staticmethod
	def __build_active_lease(cid: str, turn_key: str, consent: dict[str, Any], reason: str, now: str, prev: dict[str, Any] | None) -> dict[str, Any]:
		step = consent.get('answer_step') if None is not consent.get('answer_step') else consent.get('ask_step')
		ans_id = consent.get('answer_id') or consent.get('request_id')
		created = str(prev.get('created_at') or now) if isinstance(prev, dict) else now
		gates = list(prev.get('deferred_gates') or ()) if isinstance(prev, dict) else []
		is_prep = isinstance(prev, dict) and 'prepared_for_delivery' == prev.get('status')
		status = 'prepared_for_delivery' if is_prep else 'active'
		prep_at = prev.get('prepared_at') if is_prep else None
		prep_sha = prev.get('prepared_response_sha256') if is_prep else None
		return {'consent_answer_id': ans_id, 'consent_source': consent.get('source'), 'consent_step': step, 'consent_text': str(consent.get('text') or '').strip(), 'consumed_at': None, 'conversation_id': cid, 'created_at': created, 'deferred_gates': gates, 'prepared_at': prep_at, 'prepared_response_sha256': prep_sha, 'reason': reason, 'revoked_at': None, 'schema_version': LiteOverrideStore.SCHEMA_VERSION, 'status': status, 'turn_key': turn_key, 'updated_at': now}
	# @used-by :meth:`LiteOverrideStore.enable()`
	@classmethod
	def __load_existing_for_enable(cls, turns_dir: Path, cid: str, tk: str) -> dict[str, Any] | None:
		lpath = cls.lease_path(turns_dir, tk)
		r: dict[str, Any] | None = None
		if lpath.exists():
			prev = cls.load_lease(turns_dir, tk)
			if None is prev:
				raise ValueError('Existing lite override lease file is corrupt or invalid; refusing to overwrite')
			if not cls.__matches_owner(prev, cid, tk):
				raise ValueError('Lite override lease belongs to a different conversation')
			if prev.get('status') in cls.__TERMINAL_STATUSES:
				raise ValueError(f"Cannot re-activate terminal lite override lease (status={prev.get('status')})")
			r = prev
		return r
	# @used-by :meth:`LiteOverrideStore.enable()`
	# @used-by :meth:`LiteOverrideStore.mark_consumed()`
	# @used-by :meth:`LiteOverrideStore.mark_prepared()`
	# @used-by :meth:`LiteOverrideStore.record_deferred_gates()`
	# @used-by :meth:`LiteOverrideStore.revoke()`
	@staticmethod
	def __lock_path(turns_dir: Path, turn_key: str) -> Path:
		tk = LiteOverrideStore.__validate_turn_key(turn_key)
		return Path(turns_dir) / f'{tk}-lite-override.lock'
	# @used-by :meth:`LiteOverrideStore.__load_existing_for_enable()`
	# @used-by :meth:`LiteOverrideStore.mark_consumed()`
	# @used-by :meth:`LiteOverrideStore.mark_prepared()`
	# @used-by :meth:`LiteOverrideStore.record_deferred_gates()`
	# @used-by :meth:`LiteOverrideStore.revoke()`
	@staticmethod
	def __matches_owner(lease: dict[str, Any] | None, conversation_id: str | None, turn_key: str | None) -> bool:
		cid_low = str(conversation_id or '').strip().lower()
		tk = str(turn_key or '').strip()
		return isinstance(lease, dict) and bool(cid_low) and bool(tk) and str(lease.get('conversation_id') or '').strip().lower() == cid_low and str(lease.get('turn_key') or '').strip() == tk
	# @used-by :meth:`LiteOverrideStore.mark_prepared()`
	# @used-by :meth:`LiteOverrideStore.record_deferred_gates()`
	@staticmethod
	def __merge_gates(existing: Sequence[Any], incoming: Sequence[str]) -> list[str]:
		items = [str(g).strip() for g in existing if str(g).strip()]
		items.extend((str(g).strip() for g in incoming if str(g).strip()))
		return list(dict.fromkeys(items))
	# @used-by :meth:`LiteOverrideStore.enable()`
	# @used-by :meth:`LiteOverrideStore.mark_consumed()`
	# @used-by :meth:`LiteOverrideStore.mark_prepared()`
	# @used-by :meth:`LiteOverrideStore.record_deferred_gates()`
	# @used-by :meth:`LiteOverrideStore.revoke()`
	@classmethod
	def __persist_lease(cls, turns_dir: Path, turn_key: str, lease: dict[str, Any]) -> None:
		raw = (json.dumps(lease, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8')
		dfh_replace_bytes(cls.lease_path(turns_dir, turn_key), raw)
	# @used-by :meth:`LiteOverrideStore.__lock_path()`
	# @used-by :meth:`LiteOverrideStore.enable()`
	# @used-by :meth:`LiteOverrideStore.lease_path()`
	@staticmethod
	def __validate_turn_key(turn_key: str) -> str:
		tk = str(turn_key or '').strip()
		if (not tk) or '..' in tk or '/' in tk or '\\' in tk or (not LiteOverrideStore.__SAFE_KEY_RE.fullmatch(tk)):
			raise ValueError(f'Invalid turn_key for lite override lease: {turn_key!r}')
		return tk
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__activate_if_consented()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.__seed_turn_and_lease()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_04_lite_isolation_consent_and_post_turn_auto_expiration()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_01_policy_classification_invariants_and_fail_closed_defaults()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_03_causal_probability_relocation_rejects_strict_and_defers_under_lite()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_04_answer_checks_gate_defers_deferrable_honors_prepared_sha_and_blocks_non_waivable()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_05_answer_preparer_and_reprepare_two_phase_header_telemetry()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_13_rules_server_gate_allow_flushes_deferred_gates_atomically()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_active_prepared_reprepare_and_consumed()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_revocation_isolation_and_corrupt_handling()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r1_f3_f4_f5_f6_prompt_hardening_store_invariants_cli_errors_and_evidence_scanners()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_02_gate_enforcement_policy_opencode_turn_binding_and_lite_lease()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_09_lite_mode_cross_gate_non_waivable_parity_prevents_stop_gate_self_lock()`
	@classmethod
	def enable(cls, turns_dir: Path, conversation_id: str, turn_key: str, *, consent: dict[str, Any], reason: str) -> dict[str, Any]:
		cid, clean_reason = (str(conversation_id or '').strip(), str(reason or '').strip())
		tk = cls.__validate_turn_key(turn_key)
		if not cid or (not clean_reason) or (not isinstance(consent, dict)) or (not consent.get('authorized')):
			raise ValueError('Enabling one-shot lite override requires conversation_id, turn_key, authorized consent, and reason')
		with dfh_locked(cls.__lock_path(turns_dir, tk)):
			prev = cls.__load_existing_for_enable(turns_dir, cid, tk)
			lease = cls.__build_active_lease(cid, tk, consent, clean_reason, dfh_now(), prev)
			cls.__persist_lease(turns_dir, tk, lease)
		return lease
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__finalize_delivered_sidecars()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__has_lite_candidate()`
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__activate_if_consented()`
	# @used-by :meth:`LiteOverrideStore.__load_existing_for_enable()`
	# @used-by :meth:`LiteOverrideStore.__persist_lease()`
	# @used-by :meth:`LiteOverrideStore.load_lease()`
	# @used-by :meth:`LiteOverrideStore.mark_consumed()`
	# @used-by :meth:`LiteOverrideStore.mark_prepared()`
	# @used-by :meth:`LiteOverrideStore.record_deferred_gates()`
	# @used-by :meth:`LiteOverrideStore.revoke()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_active_prepared_reprepare_and_consumed()`
	@staticmethod
	def lease_path(turns_dir: Path, turn_key: str) -> Path:
		tk = LiteOverrideStore.__validate_turn_key(turn_key)
		return Path(turns_dir) / f'{tk}-lite-override.json'
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.load_active_lease()`
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_status()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_active_prepared_reprepare_and_consumed()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_revocation_isolation_and_corrupt_handling()`
	@classmethod
	def load_effective_lease(cls, turns_dir: Path, conversation_id: str | None, turn_key: str | None, *, allow_prepared: bool=True, response_sha256: str | None=None, require_on_disk_turn: bool=False) -> dict[str, Any] | None:
		from Df.Harness.lib.lite_lease import dfh_resolve_turn_lite_lease
		return dfh_resolve_turn_lite_lease(turns_dir, conversation_id, turn_key, allow_prepared=allow_prepared, response_sha256=response_sha256, require_on_disk_turn=require_on_disk_turn)
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_disable()`
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_status()`
	# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.build_lite_override()`
	# @used-by :meth:`LiteOverrideStore.__load_existing_for_enable()`
	# @used-by :meth:`LiteOverrideStore.mark_consumed()`
	# @used-by :meth:`LiteOverrideStore.mark_prepared()`
	# @used-by :meth:`LiteOverrideStore.record_deferred_gates()`
	# @used-by :meth:`LiteOverrideStore.revoke()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_04_lite_isolation_consent_and_post_turn_auto_expiration()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_05_answer_preparer_and_reprepare_two_phase_header_telemetry()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_13_rules_server_gate_allow_flushes_deferred_gates_atomically()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_revocation_isolation_and_corrupt_handling()`
	@classmethod
	def load_lease(cls, turns_dir: Path, turn_key: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		try:
			path = cls.lease_path(turns_dir, turn_key)
		except ValueError:
			path = None
		if None is not path and path.is_file():
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and cls.SCHEMA_VERSION == data.get('schema_version') and data.get('status') in cls.VALID_STATUSES:
				r = data
		return r
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__finalize_delivered_sidecars()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_01_policy_classification_invariants_and_fail_closed_defaults()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_active_prepared_reprepare_and_consumed()`
	@classmethod
	def mark_consumed(cls, turns_dir: Path, conversation_id: str, turn_key: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		tk = str(turn_key or '').strip()
		# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
		if tk and cls.lease_path(turns_dir, tk).is_file():
			with dfh_locked(cls.__lock_path(turns_dir, tk)):
				lease = cls.load_lease(turns_dir, tk)
				if cls.__matches_owner(lease, conversation_id, tk) and lease.get('status') in cls.__MUTABLE_STATUSES:
					now = dfh_now()
					lease['status'] = 'consumed'
					lease['consumed_at'] = now
					lease['updated_at'] = now
					cls.__persist_lease(turns_dir, tk, lease)
					r = lease
		return r
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__mark_lite_prepared()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_05_corrupt_sidecar_owner_isolation_traversal_and_no_orphan_lock_sidecar()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_01_policy_classification_invariants_and_fail_closed_defaults()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_04_answer_checks_gate_defers_deferrable_honors_prepared_sha_and_blocks_non_waivable()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_active_prepared_reprepare_and_consumed()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_revocation_isolation_and_corrupt_handling()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r1_f3_f4_f5_f6_prompt_hardening_store_invariants_cli_errors_and_evidence_scanners()`
	@classmethod
	def mark_prepared(cls, turns_dir: Path, conversation_id: str, turn_key: str, *, response_sha256: str, deferred_gates: Sequence[str]=()) -> dict[str, Any] | None:
		sha = str(response_sha256 or '').strip()
		if not sha:
			raise ValueError('mark_prepared requires a non-empty response_sha256')
		r: dict[str, Any] | None = None
		tk = str(turn_key or '').strip()
		# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
		if tk and cls.lease_path(turns_dir, tk).is_file():
			with dfh_locked(cls.__lock_path(turns_dir, tk)):
				lease = cls.load_lease(turns_dir, tk)
				if cls.__matches_owner(lease, conversation_id, tk) and lease.get('status') in cls.__MUTABLE_STATUSES:
					now = dfh_now()
					lease['status'] = 'prepared_for_delivery'
					lease['prepared_at'] = now
					lease['prepared_response_sha256'] = sha
					lease['deferred_gates'] = cls.__merge_gates(lease.get('deferred_gates') or (), deferred_gates)
					lease['updated_at'] = now
					cls.__persist_lease(turns_dir, tk, lease)
					r = lease
		return r
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.record_deferred_pre_tool()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_active_prepared_reprepare_and_consumed()`
	@classmethod
	def record_deferred_gate(cls, turns_dir: Path, conversation_id: str, turn_key: str, gate_id: str) -> None:
		cls.record_deferred_gates(turns_dir, conversation_id, turn_key, (gate_id,))
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.flush_deferred_pre_tools()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.record_deferred_pre_tools()`
	# @used-by :meth:`LiteOverrideStore.record_deferred_gate()`
	@classmethod
	def record_deferred_gates(cls, turns_dir: Path, conversation_id: str, turn_key: str, gate_ids: Sequence[str]) -> None:
		tk = str(turn_key or '').strip()
		clean = [str(g).strip() for g in gate_ids if str(g).strip()]
		# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
		if tk and clean and cls.lease_path(turns_dir, tk).is_file():
			with dfh_locked(cls.__lock_path(turns_dir, tk)):
				lease = cls.load_lease(turns_dir, tk)
				if cls.__matches_owner(lease, conversation_id, tk) and lease.get('status') in cls.__MUTABLE_STATUSES:
					gates = cls.__merge_gates(lease.get('deferred_gates') or (), clean)
					if gates != lease.get('deferred_gates'):
						lease['deferred_gates'] = gates
						lease['updated_at'] = dfh_now()
						cls.__persist_lease(turns_dir, tk, lease)
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_disable()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_lite_override_store_revocation_isolation_and_corrupt_handling()`
	@classmethod
	def revoke(cls, turns_dir: Path, conversation_id: str, turn_key: str, *, reason: str='') -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		tk = str(turn_key or '').strip()
		# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
		if tk and cls.lease_path(turns_dir, tk).is_file():
			with dfh_locked(cls.__lock_path(turns_dir, tk)):
				lease = cls.load_lease(turns_dir, tk)
				if cls.__matches_owner(lease, conversation_id, tk) and lease.get('status') in cls.__MUTABLE_STATUSES:
					now = dfh_now()
					lease['status'] = 'revoked'
					lease['revoked_at'] = now
					lease['updated_at'] = now
					if str(reason or '').strip():
						lease['revoked_reason'] = str(reason).strip()
					cls.__persist_lease(turns_dir, tk, lease)
					r = lease
		return r