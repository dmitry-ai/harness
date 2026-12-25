# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import importlib
import importlib.util
import pkgutil
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class PreToolRegistry:
	BUILTIN_TOOLS_MANIFEST = {
		# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
		'app_aspects': frozenset({'edit_file', 'run_command', 'write_file'}),
		'arch_audit': frozenset({'write_file', 'edit_file'}),
		# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
		'ask_question_gate': frozenset({'ask_question'}),
		'batch_synthesis': frozenset({'run_command', 'write_file', 'edit_file'}),
		'browser_mcp': frozenset({'mcp_*', 'invoke_subagent', 'write_file', 'edit_file'}),
		'bulk_source_read': frozenset({'read_file'}),
		'cdp_bypass': frozenset({'run_command', 'read_file', 'write_file', 'edit_file'}),
		'code_size': frozenset({'write_file', 'edit_file'}),
		'code_style': frozenset({'write_file', 'edit_file'}),
		# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
		'command_regex_ban': frozenset({'write_file', 'edit_file'}),
		# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		'epistemic_convergence': frozenset({'invoke_subagent', 'run_command', 'send_message', 'subagent'}),
		'external_write': frozenset({'run_command'}),
		'git_write': frozenset({'run_command'}),
		'issue_comment': frozenset({'write_file', 'edit_file'}),
		'issue_first': frozenset({'run_command', 'write_file', 'edit_file'}),
		'journal_write': frozenset({'run_command', 'write_file', 'edit_file'}),
		# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
		'legacy_powershell': frozenset({'run_command'}),
		# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
		'main_checkout_git_mutation': frozenset({'run_command'}),
		# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
		'markdown_slop': frozenset({'edit_file', 'write_file'}),
		# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		'review_prompt': frozenset({'invoke_subagent', 'send_message', 'subagent'}),
		# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
		'reviewer_isolation': frozenset({'edit_file', 'read_file', 'run_command', 'write_file'}),
		'rules_budget': frozenset({'write_file', 'edit_file'}),
		'schedule_gate': frozenset({'schedule'}),
		'send_message_gate': frozenset({'send_message'}),
		'server_hygiene': frozenset({'run_command', 'write_file', 'edit_file'}),
		# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
		'stall_circuit': frozenset({'write_file', 'edit_file', 'run_command', 'invoke_subagent'}),
		# 2026-12-21 "Enforce subagent concurrency cap, 5h quota floor, and weekly uniform-pacing guard": https://github.com/dmitry-ai/harness/issues/810
		# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
		'subagent_concurrency': frozenset({'invoke_subagent', 'subagent'}),
		# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
		'subprocess_hygiene': frozenset({'write_file', 'edit_file', 'run_command'}),
		'tdd': frozenset({'run_command', 'write_file', 'edit_file'}),
		# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
		'worktree_isolation': frozenset({'write_file', 'edit_file', 'run_command'}),
		'xref': frozenset({'write_file', 'edit_file'}),
	}
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	SLOW_GATE_SLA_MS = 500.0
	__FAST_NON_CODE_EXTS = frozenset({'.csv', '.ini', '.json', '.jsonl', '.log', '.md', '.rst', '.toml', '.txt', '.xml', '.yaml', '.yml'})
	__LAST_METRICS: dict = {'culprit_elapsed_ms': 0.0, 'culprit_gate': None, 'gate_timings_ms': {}}
	__MODULE_ENTRY_CACHE: dict[str, dict | None] = {}
	__NON_PRE_TOOL_MODULES = frozenset({'answer_checks', 'stop_checks'})
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	__WRITE_CLASS_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# @used-by :func:`agent_tools.gates.run_pre_tool_gates()`
	# @used-by :meth:`PreToolRegistry.discover()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_01_unchanged_pre_checkpoint_file_auto_verified_after_recover_checkpoint()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_02_modified_or_deleted_file_after_checkpoint_still_blocks_evicted_citations()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_04_r1_no_circular_self_hash_multi_checkpoint_baseline_unreread_analysis_and_file_uri_decoding()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_05_r2_post_allow_digest_isolation_subdir_scanner_exclusion_multi_cp_and_v1_root()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_gate_classes_enforce_python_and_pretool_checks()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_gate_registry_repo_tag_and_rules_auditor()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_04_registry_priority_and_non_waivable_policy_under_lite_lease()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_05_registry_non_waivable_policy_and_runtime_json_config()`
	# @used-by :meth:`test_subprocess_hygiene_run_command_nul.SubprocessHygieneRunCommandNulTests.test_03_registry_wiring_and_non_waivable_policy()`
	# @used-by :meth:`test_tdd_same_step_and_retired_worktree.TddSameStepAndRetiredWorktreeTests.test_03_post_green_comment_edit_versus_multiline_string_hash_line_classification()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_01_all_five_write_tools_full_file_classification_and_multiline_string_guard()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_08_chunk_allow_multiple_fail_closed_window_and_cmakelists_guard()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_03_pre_tool_registry_tracks_elapsed_ms_and_culprit_gate()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_04_pre_disk_write_record_and_malformed_sources_fail_closed()`
	def __init__(self, pkg_name: str='agent_tools.gates', pkg_dir: Path | None=None) -> None:
		self.__pkg_name = pkg_name
		self.__pkg_dir = Path(pkg_dir) if None is not pkg_dir else Path(__file__).resolve().parents[3] / 'agent_tools/gates'
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`PreToolRegistry.__try_defer_gate()`
	def __builtin_mod_key(self, gate: dict) -> str | None:
		r: str | None = None
		mod_name = str(gate.get('module') or '')
		prefix = 'agent_tools.gates.'
		if 'agent_tools.gates' == self.__pkg_name and mod_name.startswith(prefix):
			suffix = mod_name[len(prefix):]
			if suffix and '.' not in suffix:
				r = suffix
		return r
	# @used-by :meth:`PreToolRegistry.__load_builtin_entry()`
	# @used-by :meth:`PreToolRegistry.__load_extra_dir()`
	@staticmethod
	def __extract_entry(mod) -> dict | None:
		name = getattr(mod, 'NAME', None)
		priority = getattr(mod, 'PRIORITY', None)
		check = getattr(mod, 'check', None)
		raw_tools = getattr(mod, 'TOOLS', None)
		tools = frozenset((str(t) for t in raw_tools)) if isinstance(raw_tools, (set, frozenset, list, tuple)) else None
		return {'name': str(name), 'priority': int(priority), 'check': check, 'module': getattr(mod, '__name__', ''), 'tools': tools} if isinstance(name, str) and isinstance(priority, int) and callable(check) else None
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	@staticmethod
	def __finalize_deferrals(decision: dict, lease_box: list, deferred_mods: list[str], pending_deferrals: dict | None) -> None:
		if 'allow' == decision.get('decision') and deferred_mods and lease_box and None is not lease_box[0]:
			if None is pending_deferrals:
				from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
				GateEnforcementPolicy.record_deferred_pre_tools(lease_box[0][0], lease_box[0][1], lease_box[0][2], deferred_mods)
			else:
				pending_deferrals['resolved'] = lease_box[0]
				pending_deferrals.setdefault('gates', []).extend(deferred_mods)
	# @used-by :meth:`PreToolRegistry.__load_builtins()`
	# @uses :func:`agent_tools.gates.app_aspects.check()`
	# @uses :func:`agent_tools.gates.arch_audit.check()`
	# @uses :func:`agent_tools.gates.ask_question_gate.check()`
	# @uses :func:`agent_tools.gates.batch_synthesis.check()`
	# @uses :func:`agent_tools.gates.browser_mcp.check()`
	# @uses :func:`agent_tools.gates.bulk_source_read.check()`
	# @uses :func:`agent_tools.gates.cdp_bypass.check()`
	# @uses :func:`agent_tools.gates.code_size.check()`
	# @uses :func:`agent_tools.gates.code_style.check()`
	# @uses :func:`agent_tools.gates.command_regex_ban.check()`
	# @uses :func:`agent_tools.gates.epistemic_convergence.check()`
	# @uses :func:`agent_tools.gates.external_write.check()`
	# @uses :func:`agent_tools.gates.git_write.check()`
	# @uses :func:`agent_tools.gates.issue_comment.check()`
	# @uses :func:`agent_tools.gates.issue_first.check()`
	# @uses :func:`agent_tools.gates.journal_write.check()`
	# @uses :func:`agent_tools.gates.legacy_powershell.check()`
	# @uses :func:`agent_tools.gates.main_checkout_git_mutation.check()`
	# @uses :func:`agent_tools.gates.markdown_slop.check()`
	# @uses :func:`agent_tools.gates.review_prompt.check()`
	# @uses :func:`agent_tools.gates.reviewer_isolation.check()`
	# @uses :func:`agent_tools.gates.rules_budget.check()`
	# @uses :func:`agent_tools.gates.schedule_gate.check()`
	# @uses :func:`agent_tools.gates.send_message_gate.check()`
	# @uses :func:`agent_tools.gates.server_hygiene.check()`
	# @uses :func:`agent_tools.gates.stall_circuit.check()`
	# @uses :func:`agent_tools.gates.subagent_concurrency.check()`
	# @uses :func:`agent_tools.gates.subprocess_hygiene.check()`
	# @uses :func:`agent_tools.gates.tdd.check()`
	# @uses :func:`agent_tools.gates.worktree_isolation.check()`
	# @uses :func:`agent_tools.gates.xref.check()`
	def __load_builtin_entry(self, mod_name: str) -> dict | None:
		key = f'{self.__pkg_name}.{mod_name}'
		if key not in PreToolRegistry.__MODULE_ENTRY_CACHE:
			mod = importlib.import_module(key)
			PreToolRegistry.__MODULE_ENTRY_CACHE[key] = PreToolRegistry.__extract_entry(mod)
		return PreToolRegistry.__MODULE_ENTRY_CACHE[key]
	# @used-by :meth:`PreToolRegistry.discover()`
	def __load_builtins(self, *, tool_name: str | None=None) -> list[dict]:
		found: list[dict] = []
		for info in pkgutil.iter_modules([str(self.__pkg_dir)]):
			if info.name.startswith('_') or info.name in PreToolRegistry.__NON_PRE_TOOL_MODULES:
				continue
			known_tools = PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get(info.name)
			if None is not tool_name and None is not known_tools and (not PreToolRegistry.__tool_matches(tool_name, known_tools)):
				continue
			entry = self.__load_builtin_entry(info.name)
			if None is not entry and PreToolRegistry.__tool_matches(tool_name, entry['tools']):
				found.append(entry)
		found.sort(key=lambda item: (item['priority'], item['name']))
		return found
	# @used-by :meth:`PreToolRegistry.discover()`
	@staticmethod
	def __load_extra_dir(directory: Path, *, tool_name: str | None=None) -> list[dict]:
		out: list[dict] = []
		for pyf in sorted(Path(directory).glob('*.py')):
			if pyf.name.startswith('_'):
				continue
			spec = importlib.util.spec_from_file_location(f'_harness_gate_ext_{pyf.stem}', pyf)
			if None is not spec and None is not spec.loader:
				mod = importlib.util.module_from_spec(spec)
				spec.loader.exec_module(mod)
				entry = PreToolRegistry.__extract_entry(mod)
				if None is not entry and PreToolRegistry.__tool_matches(tool_name, entry['tools']):
					out.append(entry)
		return out
	# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __record_read_digest(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and 'read_file' == name and isinstance(payload, dict) and any((payload.get(k) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id'))):
			raw_p = str((args or {}).get('Path') or (args or {}).get('AbsolutePath') or (args or {}).get('path') or '').strip()
			if raw_p:
				from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
				CompactionHashVerifier.record_pre_read_digest(raw_p, payload)
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __record_stall_outcome(self, name: str, args: dict, payload: dict, decision: dict, denied_gate: str | None, denied_reason: str | None) -> None:
		if 'agent_tools.gates' == self.__pkg_name and name in PreToolRegistry.BUILTIN_TOOLS_MANIFEST['stall_circuit'] and isinstance(payload, dict) and payload:
			from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
			StallCircuitGate().record_outcome(name, args, payload, decision, denied_gate=denied_gate, denied_reason=denied_reason)
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __record_worktree_edit(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and name in ('write_file', 'edit_file'):
			raw_p = str((args or {}).get('Path') or '').strip()
			if raw_p:
				cwd_raw = str((payload or {}).get('cwd') or '').strip()
				cand = Path(raw_p)
				target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
				start = target if target.is_dir() else target.parent
				wt = next((anc for anc in (start, *start.parents) if (anc / '.git').exists()), None)
				if None is not wt and (wt / '.git').is_file() and target.is_relative_to(wt):
					from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
					# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
					from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
					_, new_text, _, _ = TddEnforcement.compute_edited_content(name, args, target)
					WorktreeAuditPolicy.record_allowed_worktree_edit(wt, target.relative_to(wt).as_posix(), new_text=new_text)
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	@classmethod
	def __record_gate_timings(cls, timings: dict[str, float]) -> None:
		culprit, max_ms = max(timings.items(), key=lambda item: item[1], default=(None, 0.0))
		over_sla = None is not culprit and cls.SLOW_GATE_SLA_MS < max_ms
		cls.__LAST_METRICS = {'culprit_elapsed_ms': max_ms if over_sla else 0.0, 'culprit_gate': culprit if over_sla else None, 'gate_timings_ms': dict(timings)}
		if over_sla:
			import sys
			sys.stderr.write(f'[PreToolRegistry] SLA warning: culprit_gate={culprit} elapsed_ms={max_ms:.1f} (> {cls.SLOW_GATE_SLA_MS:.0f}ms)\n')
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __record_write_classification(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and name in PreToolRegistry.__WRITE_CLASS_TOOLS:
			raw_p = str((args or {}).get('Path') or (args or {}).get('TargetFile') or (args or {}).get('AbsolutePath') or (args or {}).get('path') or '').strip()
			if raw_p:
				p_obj = Path(raw_p)
				if p_obj.suffix.lower() not in PreToolRegistry.__FAST_NON_CODE_EXTS or 'cmakelists.txt' == p_obj.name.lower():
					from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
					WriteClassificationReceipt.record_allowed_write(name, args, payload, decision)
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`PreToolRegistry.run()`
	def __run_chain(self, name: str, args: dict, payload: dict, *, extra_dirs: list[Path] | tuple[Path, ...] | None, record_stall: bool, pending_deferrals: dict | None) -> dict:
		import time
		r, denied_gate, denied_reason = ({'decision': 'allow'}, None, None)
		lease_box, deferred_mods, timings = ([], [], {})
		for gate in PreToolRegistry.discover(tool_name=name, extra_dirs=extra_dirs, pkg_name=self.__pkg_name, pkg_dir=self.__pkg_dir):
			t0 = time.perf_counter()
			err = gate['check'](name, args, payload)
			timings[gate['name']] = round((time.perf_counter() - t0) * 1000.0, 3)
			# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
			if err and (not self.__try_defer_gate(gate, payload, lease_box, deferred_mods, tool_name=name, reason=str(err))):
				denied_gate, denied_reason = (gate['name'], str(err))
				r = {'decision': 'deny', 'reason': f"REJECTED ({gate['name']}): {err}"}
				break
		self.__record_gate_timings(timings)
		PreToolRegistry.__finalize_deferrals(r, lease_box, deferred_mods, pending_deferrals)
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		self.__record_worktree_edit(name, args, payload, r)
		# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
		self.__record_write_classification(name, args, payload, r)
		# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
		self.__record_read_digest(name, args, payload, r)
		if record_stall:
			self.__record_stall_outcome(name, args, payload, r, denied_gate, denied_reason)
		return r
	# @used-by :meth:`PreToolRegistry.__load_builtins()`
	# @used-by :meth:`PreToolRegistry.__load_extra_dir()`
	@staticmethod
	def __tool_matches(tool_name: str | None, tools: frozenset[str] | None) -> bool:
		if None is tool_name or None is tools:
			r = True
		else:
			r = any((tool_name.startswith(pat[:-1]) if pat.endswith('*') else tool_name == pat for pat in tools))
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __try_defer_gate(self, gate: dict, payload: dict, lease_box: list, deferred_mods: list[str], *, tool_name: str | None=None, reason: str='') -> bool:
		mod_key = self.__builtin_mod_key(gate)
		r = False
		if None is not mod_key:
			from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
			if GateEnforcementPolicy.can_defer_pre_tool_violation(mod_key, reason, tool_name=tool_name):
				if not lease_box:
					lease_box.append(GateEnforcementPolicy.resolve_pre_tool_lease(payload))
				if None is not lease_box[0]:
					deferred_mods.append(mod_key)
					r = True
		return r
	# @used-by :func:`agent_tools.gates.discover_pre_tool_gates()`
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask()`
	# @used-by :meth:`test_arch_thrash_gate_removed.ArchThrashGateRemovedTests.test_01_arch_thrash_gate_is_deregistered_and_modules_deleted()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_gate_registry_repo_tag_and_rules_auditor()`
	# @used-by :meth:`test_markdown_slop_builtin_gate.MarkdownSlopBuiltinGateTests.test_01_markdown_slop_registered_as_builtin_gate_and_deferrable_policy()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_04_registry_priority_and_non_waivable_policy_under_lite_lease()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_05_registry_non_waivable_policy_and_runtime_json_config()`
	# @used-by :meth:`test_subprocess_hygiene_run_command_nul.SubprocessHygieneRunCommandNulTests.test_03_registry_wiring_and_non_waivable_policy()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_01_turn_budget_gate_physically_deleted_and_deregistered()`
	@staticmethod
	def discover(*, tool_name: str | None=None, extra_dirs: list[Path] | tuple[Path, ...] | None=None, pkg_name: str='agent_tools.gates', pkg_dir: Path | None=None) -> list[dict]:
		reg = PreToolRegistry(pkg_name=pkg_name, pkg_dir=pkg_dir)
		gates = reg.__load_builtins(tool_name=tool_name)
		if extra_dirs:
			for d in extra_dirs:
				gates.extend(PreToolRegistry.__load_extra_dir(Path(d), tool_name=tool_name))
			gates.sort(key=lambda item: (item['priority'], item['name']))
		return gates
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_03_pre_tool_registry_tracks_elapsed_ms_and_culprit_gate()`
	@classmethod
	def last_run_metrics(cls) -> dict:
		return {**cls.__LAST_METRICS, 'gate_timings_ms': dict(cls.__LAST_METRICS['gate_timings_ms'])}
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :func:`agent_tools.gates.run_pre_tool_gates()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_01_unchanged_pre_checkpoint_file_auto_verified_after_recover_checkpoint()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_02_modified_or_deleted_file_after_checkpoint_still_blocks_evicted_citations()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_04_r1_no_circular_self_hash_multi_checkpoint_baseline_unreread_analysis_and_file_uri_decoding()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_05_r2_post_allow_digest_isolation_subdir_scanner_exclusion_multi_cp_and_v1_root()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_gate_classes_enforce_python_and_pretool_checks()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_04_registry_priority_and_non_waivable_policy_under_lite_lease()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_05_registry_non_waivable_policy_and_runtime_json_config()`
	# @used-by :meth:`test_subprocess_hygiene_run_command_nul.SubprocessHygieneRunCommandNulTests.test_03_registry_wiring_and_non_waivable_policy()`
	# @used-by :meth:`test_tdd_same_step_and_retired_worktree.TddSameStepAndRetiredWorktreeTests.test_03_post_green_comment_edit_versus_multiline_string_hash_line_classification()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_01_all_five_write_tools_full_file_classification_and_multiline_string_guard()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_08_chunk_allow_multiple_fail_closed_window_and_cmakelists_guard()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_03_pre_tool_registry_tracks_elapsed_ms_and_culprit_gate()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_04_pre_disk_write_record_and_malformed_sources_fail_closed()`
	def run(self, name: str, args: dict, payload: dict, *, extra_dirs: list[Path] | tuple[Path, ...] | None=None, record_stall: bool=True, pending_deferrals: dict | None=None) -> dict:
		if not ('agent_tools.gates' == self.__pkg_name and name in PreToolRegistry.BUILTIN_TOOLS_MANIFEST['stall_circuit'] and isinstance(payload, dict) and payload):
			r = self.__run_chain(name, args, payload, extra_dirs=extra_dirs, record_stall=record_stall, pending_deferrals=pending_deferrals)
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
			from Df.Harness.Platform.OpenCode.PreToolSnapshotCache import PreToolSnapshotCache
			from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
			with ActiveTurnPointer.scoped_turn_context(), ExecutionReceiptRepository.scoped_read_cache(), PreToolSnapshotCache.scoped_cache():
				r = self.__run_chain(name, args, payload, extra_dirs=extra_dirs, record_stall=record_stall, pending_deferrals=pending_deferrals)
		return r
