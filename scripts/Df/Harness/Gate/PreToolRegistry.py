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
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		'app_aspects': frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'}),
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
		# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
		'on_demand_rule_read': frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'}),
		# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		'review_prompt': frozenset({'invoke_subagent', 'send_message', 'subagent'}),
		# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		'reviewer_isolation': frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec', 'exec_command', 'multi_replace_file_content', 'patch', 'read', 'read_file', 'replace_file_content', 'run_command', 'shell', 'view_file', 'write', 'write_file', 'write_to_file'}),
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		'rules_budget': frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'}),
		# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		'rules_semantic_ratchet': frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'}),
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
	# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
	__SCOPED_TOOLS = BUILTIN_TOOLS_MANIFEST['on_demand_rule_read'] | BUILTIN_TOOLS_MANIFEST['stall_circuit']
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	__SHELL_TOOLS = frozenset({'bash', 'exec_command', 'run_command', 'shell'})
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	__WRITE_CLASS_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# @used-by :func:`agent_tools.gates.run_pre_tool_gates()`
	# @used-by :meth:`PreToolRegistry.discover()`
	# @used-by tests/101–120/103.py::T103::t7
	# @used-by tests/141–160/152.py::T152::t3
	# @used-by tests/141–160/152.py::T152::t4
	# @used-by tests/141–160/152.py::T152::t5
	# @used-by tests/141–160/154.py::T154::t1
	# @used-by tests/141–160/154.py::T154::t13
	# @used-by tests/141–160/154.py::T154::t15
	# @used-by tests/141–160/154.py::T154::t16
	# @used-by tests/141–160/154.py::T154::t4
	# @used-by tests/141–160/154.py::T154::t5
	# @used-by tests/141–160/154.py::T154::t8
	# @used-by tests/141–160/154.py::T154::t9
	# @used-by tests/161–180/175.py
	# @used-by tests/161–180/175.py::T175::t1
	# @used-by tests/161–180/175.py::T175::t5
	# @used-by tests/161–180/175.py::T175::t8
	# @used-by tests/1–20/19.py::T19::t10
	# @used-by tests/1–20/19.py::T19::t11
	# @used-by tests/201–220/206.py::T206::t1
	# @used-by tests/201–220/206.py::T206::t2
	# @used-by tests/21–40/23.py
	# @used-by tests/21–40/23.py::T23::t4
	# @used-by tests/21–40/36.py::T36::t12
	# @used-by tests/21–40/36.py::T36::t16
	# @used-by tests/21–40/36.py::T36::t17
	# @used-by tests/41–60/42.py::T42::t5
	# @used-by tests/41–60/50.py
	# @used-by tests/41–60/50.py::T50::t4
	# @used-by tests/41–60/53.py::T53::t7
	# @used-by tests/41–60/55.py::T55::t4
	# @used-by tests/41–60/55.py::T55::t9
	# @used-by tests/61–80/63.py::T63::t14
	# @used-by tests/61–80/63.py::T63::t3
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t6
	# @used-by tests/81–100/98.py::T98::t4
	def __init__(self, pkg_name: str='agent_tools.gates', pkg_dir: Path | None=None) -> None:
		self.__pkg_name = pkg_name
		self.__pkg_dir = Path(pkg_dir) if None is not pkg_dir else Path(__file__).resolve().parents[3] / 'agent_tools/gates'
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`PreToolRegistry.__try_defer_gate()`
	def __builtin_mod_key(self, gate: dict) -> str | None:
		# 2026-12-29
		# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
		# https://github.com/dmitry-ai/harness/issues/1285
		mod_name, prefix = (str(gate.get('module') or ''), 'agent_tools.gates.')
		suffix = mod_name[len(prefix):] if 'agent_tools.gates' == self.__pkg_name and mod_name.startswith(prefix) else ''
		return suffix if suffix and '.' not in suffix else None
	# @used-by :meth:`PreToolRegistry.__load_builtins()`
	# @used-by :meth:`PreToolRegistry.run()`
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
	# @uses :func:`agent_tools.gates.on_demand_rule_read.check()`
	# @uses :func:`agent_tools.gates.review_prompt.check()`
	# @uses :func:`agent_tools.gates.reviewer_isolation.check()`
	# @uses :func:`agent_tools.gates.rules_budget.check()`
	# @uses :func:`agent_tools.gates.rules_semantic_ratchet.check()`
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
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`PreToolRegistry.__record_post_allow()`
	def __record_issue_first_receipt(self, call: tuple[str, dict], payload: dict, decision: dict, *, defer_shell: bool=False) -> None:
		name, args = call
		is_shell, is_write = (name in PreToolRegistry.__SHELL_TOOLS, name in PreToolRegistry.__WRITE_CLASS_TOOLS)
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and (is_write or (is_shell and (not defer_shell))) and isinstance(payload, dict) and payload:
			raw_p = str((args or {}).get('Path') or (args or {}).get('TargetFile') or (args or {}).get('AbsolutePath') or (args or {}).get('filePath') or (args or {}).get('file_path') or (args or {}).get('path') or '').strip() if is_write else ''
			# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
			if (is_shell or (raw_p and (not PreToolRegistry.__is_issue_first_meta_path(raw_p)))) and (not PreToolRegistry.__receipts_suppressed()):
				from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
				IssueFirstPreToolReceipt.record_allowed_call(name, args, payload, decision)
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __record_post_allow(self, call: tuple[str, dict], payload: dict, decision: dict, *, defer_shell: bool=False) -> None:
		name, args = call
		self.__record_worktree_edit(name, args, payload, decision)
		self.__record_write_classification(name, args, payload, decision)
		self.__record_read_digest(name, args, payload, decision)
		self.__record_repo_touch(name, args, payload, decision)
		# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
		self.__record_issue_first_receipt(call, payload, decision, defer_shell=defer_shell)
	# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
	# @used-by :meth:`PreToolRegistry.__record_post_allow()`
	def __record_read_digest(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and (name in ('read', 'read_file', 'view_file') or name.endswith(('read_file', 'view_file'))) and isinstance(payload, dict) and any((payload.get(k) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath'))):
			raw_p = next((str((args or {}).get(k) or '').strip() for k in ('Path', 'AbsolutePath', 'filePath', 'file_path', 'path') if str((args or {}).get(k) or '').strip()), '')
			if raw_p:
				from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
				CompactionHashVerifier.record_pre_read_digest(raw_p, payload)
				norm_r = f"/{raw_p.replace('\\', '/').lower().lstrip('/')}"
				if norm_r.endswith('.md') and ('/rules/' in norm_r) and ('/.agents/rules/' not in norm_r):
					from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
					OnDemandRuleReadGate.record_allowed_read(raw_p, args, payload)
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`PreToolRegistry.__record_post_allow()`
	def __record_repo_touch(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and name in PreToolRegistry.__WRITE_CLASS_TOOLS and isinstance(payload, dict) and payload:
			from Df.Harness.Gate.RepoTouchLedger import RepoTouchLedger
			RepoTouchLedger.record_allowed_write(name, args, payload, decision)
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __record_stall_outcome(self, name: str, args: dict, payload: dict, decision: dict, denied_gate: str | None, denied_reason: str | None) -> None:
		if 'agent_tools.gates' == self.__pkg_name and name in PreToolRegistry.BUILTIN_TOOLS_MANIFEST['stall_circuit'] and isinstance(payload, dict) and payload:
			from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
			StallCircuitGate().record_outcome(name, args, payload, decision, denied_gate=denied_gate, denied_reason=denied_reason)
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __record_unresolved_action(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'agent_tools.gates' == self.__pkg_name and isinstance(payload, dict) and payload and name in (PreToolRegistry.__WRITE_CLASS_TOOLS | {'apply_patch', 'bash', 'exec_command', 'patch', 'run_command', 'shell'}):
			from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
			UnresolvedActionLedger.record_outcome(name, args, payload, decision)
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`PreToolRegistry.__record_post_allow()`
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
	# @used-by :meth:`PreToolRegistry.__record_post_allow()`
	def __record_write_classification(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and name in PreToolRegistry.__WRITE_CLASS_TOOLS:
			raw_p = str((args or {}).get('Path') or (args or {}).get('TargetFile') or (args or {}).get('AbsolutePath') or (args or {}).get('path') or '').strip()
			if raw_p:
				p_obj = Path(raw_p)
				# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
				if (p_obj.suffix.lower() not in PreToolRegistry.__FAST_NON_CODE_EXTS or 'cmakelists.txt' == p_obj.name.lower()) and (not PreToolRegistry.__receipts_suppressed()):
					from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
					WriteClassificationReceipt.record_allowed_write(name, args, payload, decision)
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`PreToolRegistry.run()`
	def __run_chain(self, name: str, args: dict, payload: dict, *, extra_dirs: list[Path] | tuple[Path, ...] | None, record_stall: bool, pending_deferrals: dict | None) -> dict:
		import time
		r, denied_gate, denied_reason = ({'decision': 'allow'}, None, None)
		lease_box, policy_box, deferred_mods, timings = ([], [], [], {})
		for gate in PreToolRegistry.discover(tool_name=name, extra_dirs=extra_dirs, pkg_name=self.__pkg_name, pkg_dir=self.__pkg_dir):
			t0 = time.perf_counter()
			err = gate['check'](name, args, payload)
			timings[gate['name']] = round((time.perf_counter() - t0) * 1000.0, 3)
			# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
			# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
			if err and (not self.__try_defer_gate(gate, payload, lease_box, deferred_mods, policy_box=policy_box, tool_name=name, tool_args=args, reason=str(err))):
				denied_gate, denied_reason = (gate['name'], str(err))
				r = {'decision': 'deny', 'reason': f"REJECTED ({gate['name']}): {err}"}
				break
		self.__record_gate_timings(timings)
		PreToolRegistry.__finalize_deferrals(r, lease_box, deferred_mods, pending_deferrals)
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
		# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
		# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
		# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
		self.__record_post_allow((name, args), payload, r, defer_shell=None is not pending_deferrals)
		# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
		self.__record_unresolved_action(name, args, payload, r)
		if record_stall:
			self.__record_stall_outcome(name, args, payload, r, denied_gate, denied_reason)
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	def __try_defer_gate(self, gate: dict, payload: dict, lease_box: list, deferred_mods: list[str], *, policy_box: list | None=None, tool_name: str | None=None, tool_args: dict | None=None, reason: str='') -> bool:
		mod_key = self.__builtin_mod_key(gate)
		# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		pbox = policy_box if None is not policy_box else []
		# 2026-12-29
		# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
		# https://github.com/dmitry-ai/harness/issues/1285
		allowed = self.__allowed_by_policy(payload, mod_key, pbox, tool_name=tool_name, tool_args=tool_args) or PreToolRegistry.__try_refresh_policy(payload, mod_key, pbox, (gate, tool_name, tool_args, reason))
		if allowed:
			if pbox and pbox[0][0].is_emergency():
				from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
				EmergencyOverrideStore.record_bypassed_for_payload(payload, str(gate.get('name') or mod_key or 'gate'))
			r = True
		else:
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
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :func:`agent_tools.gates.run_pre_tool_gates()`
	# @used-by tests/101–120/103.py::T103::t7
	# @used-by tests/141–160/152.py::T152::t3
	# @used-by tests/141–160/152.py::T152::t4
	# @used-by tests/141–160/152.py::T152::t5
	# @used-by tests/141–160/154.py::T154::t1
	# @used-by tests/141–160/154.py::T154::t13
	# @used-by tests/141–160/154.py::T154::t15
	# @used-by tests/141–160/154.py::T154::t16
	# @used-by tests/141–160/154.py::T154::t4
	# @used-by tests/141–160/154.py::T154::t5
	# @used-by tests/141–160/154.py::T154::t8
	# @used-by tests/141–160/154.py::T154::t9
	# @used-by tests/161–180/175.py
	# @used-by tests/161–180/175.py::T175::t1
	# @used-by tests/161–180/175.py::T175::t5
	# @used-by tests/161–180/175.py::T175::t8
	# @used-by tests/1–20/19.py::T19::t10
	# @used-by tests/1–20/19.py::T19::t11
	# @used-by tests/201–220/206.py::T206::t1
	# @used-by tests/201–220/206.py::T206::t2
	# @used-by tests/21–40/23.py
	# @used-by tests/21–40/23.py::T23::t4
	# @used-by tests/21–40/36.py::T36::t12
	# @used-by tests/21–40/36.py::T36::t16
	# @used-by tests/21–40/36.py::T36::t17
	# @used-by tests/41–60/42.py::T42::t5
	# @used-by tests/41–60/50.py
	# @used-by tests/41–60/50.py::T50::t4
	# @used-by tests/41–60/53.py::T53::t7
	# @used-by tests/41–60/55.py::T55::t4
	# @used-by tests/41–60/55.py::T55::t9
	# @used-by tests/61–80/63.py::T63::t14
	# @used-by tests/61–80/63.py::T63::t3
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t6
	# @used-by tests/81–100/98.py::T98::t4
	def run(self, name: str, args: dict, payload: dict, *, extra_dirs: list[Path] | tuple[Path, ...] | None=None, record_stall: bool=True, pending_deferrals: dict | None=None) -> dict:
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
		if 'agent_tools.gates' == self.__pkg_name and None is not (fast := FreestyleReadOnlyGuard.fast_path_decision(name, args, payload, loader=self.__load_builtin_entry)):
			r = fast
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		elif PreToolRegistry.__is_priority0_emergency_cli(name, args, payload):
			r = {'decision': 'allow'}
		# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
		elif not ('agent_tools.gates' == self.__pkg_name and name in PreToolRegistry.__SCOPED_TOOLS and isinstance(payload, dict) and payload):
			r = self.__run_chain(name, args, payload, extra_dirs=extra_dirs, record_stall=record_stall, pending_deferrals=pending_deferrals)
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
			from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
			# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
			from Df.Harness.Platform.OpenCode.PreToolSnapshotCache import PreToolSnapshotCache
			from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
			with ActiveTurnPointer.scoped_turn_context(), ExecutionReceiptRepository.scoped_read_cache(), PreToolSnapshotCache.scoped_cache(), TranscriptSpanReader.session():
				r = self.__run_chain(name, args, payload, extra_dirs=extra_dirs, record_stall=record_stall, pending_deferrals=pending_deferrals)
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`PreToolRegistry.__try_defer_gate()`
	# @used-by :meth:`PreToolRegistry.__try_refresh_policy()`
	# @used-by tests/41–60/47.py::T47::t13
	# @used-by tests/41–60/47.py::T47::t15
	@staticmethod
	def __allowed_by_policy(payload: dict, mod_key: str | None, policy_box: list, *, tool_name: str | None=None, tool_args: dict | None=None) -> bool:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		if not policy_box:
			policy_box.append(PreToolRegistry.__policy_and_surfaces(payload, str(tool_name or ''), dict(tool_args) if isinstance(tool_args, dict) else {}))
		pol, surfs = policy_box[0][:2]
		if None is mod_key:
			r = bool(pol.is_unrestricted())
		else:
			req = (tuple((s for s in surfs if 'rule_file' == s)) or surfs) if mod_key in ('rules_budget', 'rules_semantic_ratchet') else surfs
			r = all((GateEnforcementPolicy.allows_pre_tool_module(mod_key, pol, surface=s) for s in req))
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
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	# @used-by :meth:`PreToolRegistry.__record_issue_first_receipt()`
	@staticmethod
	def __is_issue_first_meta_path(raw_p: str) -> bool:
		parts = Path(raw_p).parts if raw_p else ()
		wt = next((i + 4 for i in range(len(parts) - 3) if ('\ua616', 'data', 'worktrees') == (parts[i], parts[i + 1].lower(), parts[i + 2].lower())), 0)
		return any((p in ('\ua616', '\ua66e', '.git') for p in parts[wt:]))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`PreToolRegistry.run()`
	@staticmethod
	def __is_priority0_emergency_cli(name: str, args: dict, payload: dict) -> bool:
		r = False
		if name in PreToolRegistry.__SHELL_TOOLS:
			cmd = str((args or {}).get('CommandLine') or (args or {}).get('command') or (args or {}).get('cmd') or '')
			if cmd and 'emergency-' in cmd:
				from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
				r = (not EmergencyOverrideStore.is_child_or_reviewer_payload(payload)) and EmergencyOverrideStore.is_clean_emergency_cli(cmd)
		return r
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
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`PreToolRegistry.__allowed_by_policy()`
	@staticmethod
	def __policy_and_surfaces(payload: dict, tname: str, eff_args: dict) -> tuple[object, tuple[str, ...], str | None, bool]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eff = {**(payload if isinstance(payload, dict) else {}), 'toolCall': {'args': eff_args, 'name': tname}}
		tgt, _ = StageAdapter.for_pre_tool(eff, surface='shell' if tname in PreToolRegistry.__SHELL_TOOLS else None)
		tpaths: tuple[str, ...] = ()
		if tname in PreToolRegistry.BUILTIN_TOOLS_MANIFEST['rules_budget']:
			from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
			tpaths = AppWriteContentProjector.target_paths(tname, eff_args, payload)
		tpath = tpaths[0] if tpaths else (tgt.path or None)
		surfs = tuple(dict.fromkeys((StageAdapter.infer_surface(p) for p in tpaths))) if tpaths else (tgt.surface,)
		return (StageAdapter.resolve_policy_for_pre_tool(payload, target_path=tpath), surfs, tpath, False)
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	# @used-by :meth:`PreToolRegistry.__record_issue_first_receipt()`
	# @used-by :meth:`PreToolRegistry.__record_write_classification()`
	@staticmethod
	def __receipts_suppressed() -> bool:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		return ExecutionReceiptRepository.is_suppressed(from_runner=True)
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
	# @used-by :meth:`PreToolRegistry.__load_builtins()`
	# @used-by :meth:`PreToolRegistry.__load_extra_dir()`
	@staticmethod
	def __tool_matches(tool_name: str | None, tools: frozenset[str] | None) -> bool:
		# 2026-12-29
		# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
		# https://github.com/dmitry-ai/harness/issues/1285
		return True if None is tool_name or None is tools else any((tool_name.startswith(pat[:-1]) if pat.endswith('*') else tool_name == pat for pat in tools))
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :meth:`PreToolRegistry.__try_defer_gate()`
	@staticmethod
	def __try_refresh_policy(payload: dict, mod_key: str | None, pbox: list, ctx: tuple) -> bool:
		r, (gate, tname, targs, reason) = (False, ctx)
		if None is not mod_key and 'app_aspects' != mod_key and pbox and (not (3 < len(pbox[0]) and pbox[0][3])):
			pol, surfs, tpath = (pbox[0][0], pbox[0][1], pbox[0][2] if 2 < len(pbox[0]) else None)
			pbox[0] = (pol, surfs, tpath, True)
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			eff_args = {**(dict(targs) if isinstance(targs, dict) else {}), **({'Path': tpath} if tpath else {})}
			ref = StageAdapter.refresh_on_pre_tool_denial({**(payload if isinstance(payload, dict) else {}), 'toolCall': {'args': eff_args, 'name': str(tname or '')}}, mod_key, surfs, reason)
			if None is not ref and ref.policy_sha256 != pol.policy_sha256:
				pbox[0] = (ref, surfs, tpath, True)
				r = PreToolRegistry.__allowed_by_policy(payload, mod_key, pbox, tool_name=tname, tool_args=targs) or (not gate['check'](tname, targs, payload))
		return r
	# @used-by :func:`agent_tools.gates.discover_pre_tool_gates()`
	# @used-by :meth:`PreToolRegistry.__run_chain()`
	# @used-by tests/21–40/23.py
	# @used-by tests/21–40/23.py::T23::t4
	# @used-by tests/21–40/36.py
	# @used-by tests/41–60/41.py
	# @used-by tests/41–60/41.py::T41::t1
	# @used-by tests/41–60/42.py
	# @used-by tests/41–60/42.py::T42::t5
	# @used-by tests/41–60/50.py
	# @used-by tests/41–60/55.py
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
	# @used-by unused
	@classmethod
	def last_run_metrics(cls) -> dict:
		return {**cls.__LAST_METRICS, 'gate_timings_ms': dict(cls.__LAST_METRICS['gate_timings_ms'])}
