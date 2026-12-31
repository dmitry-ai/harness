# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
class HarnessGateSpecs:
	ANSWER_MAP: dict[str, tuple[str, ...]] = {
		'aa_partial_read': ('gate.delegation',),
		'addon_observability': ('gate.addon_observability',),
		'answer_prepare_receipt': ('file3.journal_required',),
		'arch_audit': ('gate.arch_audit',),
		'architecture': ('gate.arch_audit',),
		'blocked_report': ('gate.blocked_report',),
		'causal_probability': ('gate.causal_probability',),
		'code_lifecycle': ('gate.code_lifecycle',),
		'compaction': ('gate.compaction',),
		'delegation': ('gate.delegation',),
		'doc4': ('gate.markdown_slop',),
		'ephemeral_artifact_link': ('gate.ephemeral_artifact_link',),
		'evicted_citations': ('gate.compaction',),
		'exec5': ('gate.exec5',),
		'factual_kb_note': ('gate.factual_kb_note',),
		'heading_numbering': ('doc4.heading_numbering',),
		'hook_crash': ('gate.hook_crash',),
		'http_fetch': ('gate.http_fetch',),
		'issue_first': ('gate.issue_first',),
		'journal_admission': ('file3.journal_required',),
		# 2026-12-31
		# "Verify pre-existing journal baseline integrity in StopChecksGate":
		# https://github.com/dmitry-ai/harness/issues/1535
		'journal_integrity': ('file3.journal_required', 'gate.journal_write'),
		'language_and_stub': ('gate.language_and_stub',),
		'links': ('gate.links',),
		'plan_deliverable': ('gate.plan_deliverable',),
		'prepared': ('file3.journal_required',),
		'problem_report': ('gate.problem_report',),
		'review_authorize': ('gate.review_authorize',),
		'scatter_banner': ('file6.scatter_banner',),
		'scope_deferral': ('gate.scope_deferral',),
		'source_grounding': ('gate.source_grounding',),
		# 2026-12-31
		# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
		# https://github.com/dmitry-ai/harness/issues/1539
		'synthetic_system_message': ('gate.synthetic_system_message',),
		'tdd': ('gate.tdd',),
		'turn_unchanged': ('file3.journal_required',),
		# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
		'unfinished_work_banner': ('file6.refusal_banner',),
		'verification_observability': ('gate.verification_observability',),
		'workflow': ('gate.workflow',),
		'workflow_adoption': ('gate.workflow',),
	}
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	ASYNC_POLLING_ASPECT_ID = 'gate.async_polling'
	HOOK_MAP: dict[str, tuple[str, ...]] = {
		'markdown_slop': ('gate.markdown_slop',),
		'test_failfast': ('gate.test_failfast', 'gate.tdd'),
	}
	PRE_TOOL_MAP: dict[str, tuple[str, ...]] = {
		'app_aspects': ('gate.app_aspects',),
		'arch_audit': ('gate.arch_audit',),
		'ask_question_gate': ('gate.ask_question',),
		# 2026-12-31
		# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
		# https://github.com/dmitry-ai/harness/issues/1566
		'async_polling': (ASYNC_POLLING_ASPECT_ID,),
		'batch_synthesis': ('gate.batch_synthesis',),
		'browser_mcp': ('gate.browser_mcp',),
		'bulk_source_read': ('gate.bulk_source_read',),
		'cdp_bypass': ('gate.cdp_bypass',),
		'code_size': ('gate.code_size',),
		'code_style': ('gate.code_style',),
		'command_regex_ban': ('gate.command_regex_ban',),
		'epistemic_convergence': ('gate.epistemic_convergence',),
		'external_write': ('gate.external_write',),
		'git_write': ('gate.git_write',),
		'issue_comment': ('gate.issue_comment',),
		'issue_first': ('gate.issue_first',),
		'journal_write': ('gate.journal_write', 'file3.turn_state_perimeter'),
		'legacy_powershell': ('gate.legacy_powershell',),
		'main_checkout_git_mutation': ('gate.main_checkout_git_mutation',),
		'markdown_slop': ('gate.markdown_slop',),
		# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
		'on_demand_rule_read': ('gate.on_demand_rule_read',),
		'review_prompt': ('gate.review_prompt',),
		'reviewer_isolation': ('gate.reviewer_isolation',),
		'rules_budget': ('gate.rules_budget',),
		# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
		'rules_semantic_ratchet': ('gate.rules_semantic_ratchet',),
		'schedule_gate': ('gate.schedule',),
		'send_message_gate': ('gate.send_message',),
		'server_hygiene': ('gate.server_hygiene',),
		'stall_circuit': ('gate.stall_circuit',),
		'subagent_concurrency': ('gate.subagent_concurrency',),
		'subprocess_hygiene': ('gate.subprocess_hygiene',),
		# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
		# https://github.com/dmitry-ai/harness/issues/1540
		'tag_immutability': ('git.tag_immutability',),
		'tdd': ('gate.tdd',),
		'worktree_isolation': ('gate.worktree_isolation',),
		'xref': ('gate.xref',),
	}
	STAGED_MAP: dict[str, tuple[str, ...]] = {
		'arch_audit': ('gate.arch_audit',),
		# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
		'diff_plane_purity': ('exec5.issue_atomic_scope', 'gate.arch_audit'),
		'repo_link': ('gate.repo_link',),
		'rules_audit': ('gate.rules_audit',),
		# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
		'rules_semantic_ratchet': ('gate.rules_semantic_ratchet',),
		'xref': ('gate.xref',),
	}
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	TAG_IMMUTABILITY_ASPECT_ID = 'git.tag_immutability'
	__SPEC_ROWS: tuple[tuple[str, str, str], ...] = (
		('gate.addon_observability', 'VERIFY-4', 'Addon observability verification on completion'),
		('gate.app_aspects', 'SCOPE-1', 'All declarative App PreTool aspect gates'),
		('gate.arch_audit', 'ARCH-2', 'Architecture pattern specification and arch-auditor gate'),
		('gate.ask_question', 'SCOPE-2', 'ask_question clarity and anti-bypass gate'),
		# 2026-12-31
		# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
		# https://github.com/dmitry-ai/harness/issues/1566
		(ASYNC_POLLING_ASPECT_ID, 'EXEC-4', 'Async background task and subagent polling loop prevention gate'),
		('gate.batch_synthesis', 'EXEC-1', 'Batch synthesis PreTool guard'),
		('gate.blocked_report', 'SCOPE-2', 'Blocked report input validation gate'),
		('gate.browser_mcp', 'EXEC-3', 'Browser MCP autoconnect and user-tab protection gate'),
		('gate.bulk_source_read', 'EXEC-1', 'Bounded file read size gate'),
		('gate.causal_probability', 'DOC-2', 'Causal probability basis validation gate'),
		('gate.cdp_bypass', 'EXEC-3', 'Browser CDP port, cookie, and loopback guard'),
		('gate.code_lifecycle', 'EXEC-5', 'Code push, tag, issue close, and parity lifecycle gate'),
		('gate.code_size', 'CODE-4', 'Python file/function SLOC and McCabe complexity ratchet'),
		('gate.code_style', 'CODE-1', 'Code formatting and test AST guard PreTool gate'),
		('gate.command_regex_ban', 'EXEC-1', 'Command regex ban specification gate'),
		('gate.compaction', 'COMPACT-1', 'Post-compaction checkpoint recovery and citation gate'),
		('gate.delegation', 'REVIEW-1', 'Subagent delegation and A.A full-read verification gate'),
		('gate.ephemeral_artifact_link', 'FILE-3', 'Ephemeral artifact link ingestion gate'),
		('gate.epistemic_convergence', 'ARCH-2', 'Epistemic convergence and warm review dispatch gate'),
		('gate.exec5', 'EXEC-5', 'Git read --no-optional-locks hygiene gate'),
		('gate.external_write', 'SCOPE-2', 'External write confirmation gate'),
		('gate.factual_kb_note', 'KB-2', 'Factual KB note verification gate'),
		('gate.git_write', 'EXEC-5', 'Git mutation command guard'),
		('gate.hook_crash', 'DOC-5', 'Unhandled JSON hook crash completion gate'),
		('gate.http_fetch', 'EXEC-1', 'Ad-hoc shell HTTP fetch prohibition gate'),
		('gate.issue_comment', 'CODE-3', 'Contextual GitHub issue comment placement gate'),
		('gate.issue_first', 'EXEC-5', 'Parent GitHub issue before tests/code gate'),
		('gate.journal_write', 'FILE-3', 'Journal and turn-state perimeter write guard'),
		('gate.language_and_stub', 'TEXT-1', 'Response language match and anti-stub completion gate'),
		('gate.legacy_powershell', 'EXEC-1', 'Windows PowerShell 5.1 prohibition gate'),
		('gate.links', 'LINK-5', 'Link readability and target validation gate'),
		('gate.main_checkout_git_mutation', 'EXEC-5', 'Main-checkout Git mutation isolation gate'),
		('gate.markdown_slop', 'DOC-4', 'Markdown formatting and anti-slop gate'),
		# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
		('gate.on_demand_rule_read', 'SCOPE-4', 'Just-in-time on-demand model_decision and active app rule read gate'),
		('gate.plan_deliverable', 'FILE-3', 'Composite plan deliverable completion gate'),
		('gate.problem_report', 'DOC-5', 'Four-track problem report structure gate'),
		('gate.repo_link', 'LINK-6', 'Staged repository link format gate'),
		('gate.review_authorize', 'REVIEW-1', 'Workflow review authorization gate'),
		('gate.review_prompt', 'REVIEW-1', 'Neutral reviewer prompt specification gate'),
		('gate.reviewer_isolation', 'REVIEW-1', 'Read-only reviewer isolation gate'),
		('gate.rules_audit', 'SCOPE-4', 'Rules always-on byte budget and formatting audit'),
		('gate.rules_budget', 'SCOPE-4', 'PreTool rules byte budget gate'),
		# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
		('gate.rules_semantic_ratchet', 'SCOPE-4', 'Rule semantic preservation ratchet against silent anchor deletion and sibling shrinkage'),
		('gate.schedule', 'EXEC-4', 'Prohibition on active-task schedule timers'),
		('gate.scope_deferral', 'SCOPE-2', 'Undisclosed scope deferral completion gate'),
		('gate.send_message', 'REVIEW-1', 'Inter-agent send_message guard'),
		('gate.server_hygiene', 'EXEC-1', 'Background server and port hygiene gate'),
		('gate.source_grounding', 'VERIFY-1', 'Evidence grounding and quote verification gate'),
		('gate.stall_circuit', 'EXEC-4', 'Zero-progress stall circuit breaker'),
		('gate.subagent_concurrency', 'REVIEW-1', 'Subagent concurrency and quota pacing gate'),
		('gate.subprocess_hygiene', 'EXEC-1', 'Subprocess working-directory hygiene gate'),
		# 2026-12-31
		# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
		# https://github.com/dmitry-ai/harness/issues/1539
		('gate.synthetic_system_message', 'VERIFY-1', 'Unconditional fabricated SYSTEM_MESSAGE anti-spoofing gate'),
		('gate.tdd', 'EXEC-2', 'Red-First TDD and test execution gate'),
		('gate.test_duration', 'EXEC-2', 'Per-test 100ms duration limit gate'),
		('gate.test_failfast', 'EXEC-2', 'Fail-fast pytest command wrapping hook'),
		('gate.verification_observability', 'VERIFY-4', 'Shadow-replay verification observability gate'),
		('gate.workflow', 'FILE-3', 'Workflow state and adoption completion gate'),
		('gate.worktree_isolation', 'EXEC-5', 'Linked-worktree edit isolation gate'),
		('gate.xref', 'CODE-3', 'Cross-reference annotation sync gate'),
		# 2026-12-31
		# "Enforce Git tag immutability across Harness Git enforcement planes":
		# https://github.com/dmitry-ai/harness/issues/1529
		(TAG_IMMUTABILITY_ASPECT_ID, 'EXEC-5', 'Immutable published Git tags and destructive tag or force-push prohibition / иммутабельность опубликованных Git-тегов и запрет удаления или перезаписи тегов и force-push'),
	)
	__SPECS_CACHE: tuple[AspectSpec, ...] | None = None
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.allows_answer_gate()`
	# @used-by tests/21–40/36.py::T36::t2
	# @used-by tests/221–240/224.py::T224::t5
	# @used-by tests/61–80/66.py::T66::t7
	@classmethod
	def aspect_ids_for_answer(cls, gate_id: str | None) -> tuple[str, ...]:
		return cls.ANSWER_MAP.get(str(gate_id or '').strip(), ())
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__apply_policy_override()`
	# @used-by tests/21–40/36.py::T36::t2
	@staticmethod
	def aspect_ids_for_duration() -> tuple[str, ...]:
		return ('gate.test_duration', 'gate.tdd')
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.allows_hook_gate()`
	# @used-by tests/21–40/36.py::T36::t2
	@classmethod
	def aspect_ids_for_hook(cls, hook_id: str | None) -> tuple[str, ...]:
		return cls.HOOK_MAP.get(str(hook_id or '').strip(), ())
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.refresh_on_pre_tool_denial()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.allows_pre_tool_module()`
	# @used-by tests/21–40/36.py::T36::t2
	# @used-by tests/221–240/223.py::T223::t10
	# @used-by tests/221–240/223.py::T223::t9
	# @used-by tests/221–240/231.py::T231::t4
	# @used-by tests/41–60/50.py::T50::t6
	# @used-by tests/41–60/55.py::T55::t7
	@classmethod
	def aspect_ids_for_pre_tool(cls, mod_key: str | None) -> tuple[str, ...]:
		return cls.PRE_TOOL_MAP.get(str(mod_key or '').strip(), ())
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.allows_staged_gate()`
	# @used-by tests/21–40/36.py::T36::t2
	# @used-by tests/41–60/50.py::T50::t6
	# @used-by tests/61–80/77.py::T77::t1
	@classmethod
	def aspect_ids_for_staged(cls, staged_id: str | None) -> tuple[str, ...]:
		return cls.STAGED_MAP.get(str(staged_id or '').strip(), ())
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.build_registry()`
	# @used-by tests/21–40/36.py::T36::t2
	# @used-by tests/41–60/56.py::T56::t4
	@classmethod
	def specs(cls) -> tuple[AspectSpec, ...]:
		if None is cls.__SPECS_CACHE:
			surfs = frozenset({'any'})
			# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
			cls.__SPECS_CACHE = tuple((AspectSpec(id=aid, rule_ref=ref, polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset(), allowed_surfaces=surfs, default_lifetime='conversation', priority=500 + idx, module_path='', class_name='', description=desc) for idx, (aid, ref, desc) in enumerate(cls.__SPEC_ROWS)))
		return cls.__SPECS_CACHE
