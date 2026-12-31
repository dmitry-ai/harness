# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Implement Emergency Mode accountability gate across completion and stop planes":
# https://github.com/dmitry-ai/harness/issues/1166
from Df.Harness.Gate.EmergencyReportSpecification import EmergencyReportSpecification
# 2026-12-31
# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
# https://github.com/dmitry-ai/harness/issues/1539
from Df.Harness.Gate.SyntheticSystemMessageSpecification import SyntheticSystemMessageSpecification
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class AnswerChecksGate:
	__BLOCKED_REPORT_DEFERRED_GATES = frozenset({'code_lifecycle', 'issue_first', 'tdd'})
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	__REVIEW_AUTH_PREFIXES = ('Align unanswered tracked requests', 'Complete current research questions/gaps', 'Tracked analysis requests already have different')
	__REVIEW_AUTH_TOKENS = ('analysis.json', 'analysis schema 3', 'approval', 'authorize', 'before publication', 'package', 'prepare-review', 'quorum', 'review')
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-29
	# "Reorder interleaved gate classes to place instance methods before static helpers":
	# https://github.com/dmitry-ai/harness/issues/1261
	# @used-by :func:`agent_tools.gates.answer_checks.run_answer_gates()`
	# @used-by tests/101–120/116.py::T116::t3
	# @used-by tests/101–120/116.py::T116::t9
	# @used-by tests/201–220/212.py::T212::t4
	# @used-by tests/21–40/26.py::T26::t10
	# @used-by tests/21–40/37.py
	# @used-by tests/21–40/37.py::T37::t10
	# @used-by tests/21–40/37.py::T37::t13
	# @used-by tests/21–40/37.py::T37::t19
	# @used-by tests/21–40/37.py::T37::t2
	# @used-by tests/221–240/225.py::T225::t2
	# @used-by tests/61–80/66.py::T66::t1
	# @used-by tests/61–80/66.py::T66::t10
	# @used-by tests/61–80/66.py::T66::t2
	# @used-by tests/61–80/66.py::T66::t3
	# @used-by tests/61–80/66.py::T66::t4
	# @used-by tests/61–80/66.py::T66::t7
	# @used-by tests/61–80/66.py::T66::t8
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__addon_observability_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__architecture_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__compaction_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__delegation_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__doc4_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__ephemeral_artifact_link_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__evicted_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__heading_numbering_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__hook_crash_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__http_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__lifecycle_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__partial_read_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__plan_deliverable_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__problem_report_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__scatter_banner_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__scope_deferral_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__verification_obs_messages()`
	def run(self, ctx: dict) -> tuple[list[dict], dict[str, bool]]:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		issues, seen, lite_deferred = ([], set(), {})
		deferred = AnswerChecksGate.__BLOCKED_REPORT_DEFERRED_GATES if ctx.get('blocked_report') else frozenset()
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		lite_lease, pol = (AnswerChecksGate.__resolve_lite_lease(ctx), AnswerChecksGate.__resolve_policy(ctx))
		for gate_id, code, fn in AnswerChecksGate.ANSWER_GATES:
			if AnswerChecksGate.__is_policy_waived(gate_id, pol, lite_lease):
				continue
			# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
			msgs = AnswerChecksGate.__blocked_hygiene_messages(ctx, gate_id) if gate_id in deferred else fn(ctx)
			if msgs and ctx.get('embedded_artifacts'):
				from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
				msgs = PlanDeliverableSpecification.annotate_artifact_violations(str(ctx.get('response') or ''), msgs, ctx['embedded_artifacts'])
			defer_lite = None is not lite_lease and GateEnforcementPolicy.can_defer_answer_gate(gate_id)
			AnswerChecksGate.__record_gate_messages(gate_id, code, msgs, defer_lite, issues, seen, lite_deferred)
		if lite_deferred:
			ctx['lite_deferred_diagnostics'] = lite_deferred
			if isinstance(ctx.get('value'), dict):
				ctx['value']['lite_deferred_diagnostics'] = lite_deferred
		return (issues, AnswerChecksGate.__build_checks_map(ctx))
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __addon_observability_messages(ctx: dict) -> list[str]:
		chk = ctx.get('addon_obs_chk')
		if None is chk and None is not ctx.get('root'):
			from agent_tools.addon_observability import evaluate_addon_observability
			chk = evaluate_addon_observability(ctx['root'], ctx.get('native'), ctx.get('turn'), ctx.get('value'), ctx.get('response'))
			ctx['addon_obs_chk'] = chk
		return [] if (chk or {}).get('verified', True) else [str(chk['detail'])]
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __architecture_messages(ctx: dict) -> list[str]:
		chk = ctx.get('arch_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Arch.Evaluator import Evaluator
			from agent_tools.arch.evaluator import evaluate_response_architecture
			# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
			chk = evaluate_response_architecture(ctx.get('root'), ctx.get('turn'), ctx.get('response'), blocked_report=bool(ctx.get('blocked_report')), conversation_id=Evaluator.context_conversation_id(ctx.get('native'), ctx.get('value'), ctx.get('turn')), turn_state=ctx.get('value'))
			ctx['arch_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __blocked_hygiene_messages(ctx: dict, gate_id: str) -> list[str]:
		part = ctx.get('_blocked_hygiene_partition')
		if None is part:
			from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
			part = BlockedReportScopeSpecification.partition_hygiene_violations(ctx.get('root'), str(ctx.get('response') or ''), ctx.get('issue_first_chk'), ctx.get('lifecycle_chk'), ctx.get('tdd_chk'))
			ctx['_blocked_hygiene_partition'] = part
		raw = part[0].get(gate_id) or []
		return [f'EXEC-5 violation in active turn (code/issue lifecycle incomplete): {v}' for v in raw] if 'code_lifecycle' == gate_id else list(raw)
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __build_checks_map(ctx: dict) -> dict[str, bool]:
		return {
			'addon_observability': bool((ctx.get('addon_obs_chk') or {}).get('verified', True)), 'architecture': bool((ctx.get('arch_chk') or {}).get('verified', True)),
			'causal_probability': not ctx['prob_errs'], 'code_lifecycle': bool(ctx['lifecycle_chk'].get('verified', True)),
			'compaction': bool(ctx['comp_chk'].get('verified', True) and (not ctx['evicted_cited'])), 'delegation': bool(ctx['del_chk'].get('verified', True) and (not ctx['del_chk'].get('aa_partial_read_violations'))),
			# 2026-12-28
			# "Implement Emergency Mode accountability gate across completion and stop planes":
			# https://github.com/dmitry-ai/harness/issues/1166
			'doc4': not (ctx.get('doc4_errs') or []), 'emergency_report': bool((ctx.get('emergency_report_chk') or {}).get('verified', True)), 'ephemeral_artifact_link': bool((ctx.get('ephemeral_artifact_link_chk') or {}).get('verified', True)), 'exec5': bool(ctx['exec5_chk'].get('verified', True)),
			# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
			'heading_numbering': bool((ctx.get('heading_numbering_chk') or {}).get('verified', True)), 'hook_crash': bool((ctx.get('hook_crash_chk') or {}).get('verified', True)), 'http_fetch': bool(ctx['http_chk'].get('verified', True)),
			'issue_first': bool(ctx['issue_first_chk'].get('verified', True)), 'language_and_stub': not ctx['lang_errs'],
			# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
			'links': not ctx['link_errs'], 'plan_deliverable': bool((ctx.get('plan_deliverable_chk') or {}).get('verified', True)), 'problem_report': bool((ctx.get('problem_report_chk') or {}).get('verified', True)),
			# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
			'scatter_banner': bool((ctx.get('scatter_banner_chk') or {}).get('valid', True)), 'scope_deferral': bool((ctx.get('scope_deferral_chk') or {}).get('verified', True)),
			# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
			# 2026-12-31
			# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
			# https://github.com/dmitry-ai/harness/issues/1539
			'source_grounding': not ctx['source_errs'], 'synthetic_system_message': bool((ctx.get('synthetic_system_message_chk') or {}).get('verified', True)), 'tdd': bool(ctx['tdd_chk'].get('verified', True)), 'unfinished_work_banner': bool((ctx.get('unfinished_work_banner_chk') or {}).get('verified', True)),
			'verification_observability': bool((ctx.get('verification_observability_chk') or {}).get('verified', True)), 'workflow': not ctx['wf_errs'],
		}
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`AnswerChecksGate.__wf_bucket_messages()`
	@classmethod
	def __classify_wf_err(cls, msg: str, *, blocked_report: bool) -> str:
		if blocked_report:
			r = 'blocked_report'
		elif msg.startswith('KB-2 / DOC-1 violation in factual research note:'):
			r = 'factual_kb_note'
		elif msg.startswith(('Adopt all exact current requests', 'REVIEW-3 / REVIEW-4: Adopt current requests')):
			r = 'workflow'
		elif cls.__is_review_auth_err(msg):
			r = 'review_authorize'
		else:
			r = 'workflow'
		return r
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __compaction_messages(ctx: dict) -> list[str]:
		msgs: list[str] = []
		comp = ctx['comp_chk']
		if ctx['role'] in ('primary', 'child') and (not comp.get('verified', True)):
			unreread = comp.get('unreread_analysis_sources') or []
			msgs.append(('COMPACT-1 / KB-3 violation in active turn: analysis.md written after CHECKPOINT without re-reading evicted sibling source.md: ' + ', '.join(unreread)) if unreread else 'COMPACT-1 / KB-3 violation in active turn: context compaction (CHECKPOINT) occurred after tool calls without post-checkpoint recovery; run recover-checkpoint or inspect transcript_full.jsonl before answer-prepare')
		return msgs
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __delegation_messages(ctx: dict) -> list[str]:
		del_chk = ctx['del_chk']
		msgs: list[str] = []
		if 'primary' == ctx['role'] and (not del_chk.get('verified', True)):
			msgs.append(f"REVIEW-1 / KB-3 violation in active turn: bulk primary-agent research (tool_steps={del_chk.get('tool_step_count', 0)}, max_streak={del_chk.get('max_unpersisted_step_streak', 0)} > {del_chk.get('max_unpersisted_steps', 40)}) executed without A.F/A.A subagent delegation or incremental ꘖ/KB persistence")
		return msgs
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __doc4_messages(ctx: dict) -> list[str]:
		errs = ctx.get('doc4_errs')
		if None is errs and None is not ctx.get('response'):
			from Df.Harness.Aspect.AspectCatalog import AspectCatalog
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
			errs = PlanDeliverableSpecification.evaluate_answer_aspects(str(ctx.get('response') or ''), AspectCatalog.ANSWER_DOC4_ASPECT_IDS, policy=AnswerChecksGate.__resolve_policy(ctx))
			ctx['doc4_errs'] = errs
		return list(errs or ())
	# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __ephemeral_artifact_link_messages(ctx: dict) -> list[str]:
		chk = ctx.get('ephemeral_artifact_link_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
			viols = EphemeralArtifactLinkSpecification.violations(str(ctx.get('response') or ''))
			chk = {'verified': not viols, 'violations': viols}
			ctx['ephemeral_artifact_link_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __evicted_messages(ctx: dict) -> list[str]:
		ev = ctx['evicted_cited']
		return ['COMPACT-1 / KB-3 violation in active turn: primary source file(s) read before CHECKPOINT were evicted from context and cited in response without re-reading after checkpoint: ' + ', '.join(ev)] if ev else []
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __heading_numbering_messages(ctx: dict) -> list[str]:
		chk = ctx.get('heading_numbering_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
			chk = HeadingNumberingEvaluator(ctx.get('response')).evaluate()
			ctx['heading_numbering_chk'] = chk
			if isinstance(ctx.get('value'), dict):
				ctx['value']['heading_numbering_check'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __hook_crash_messages(ctx: dict) -> list[str]:
		chk = ctx.get('hook_crash_chk') or {}
		return [] if chk.get('verified', True) else [str(chk.get('detail') or 'DOC-5 / EXEC-5 hook_crash_check: unhandled JSON hook failure in active turn')]
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __http_messages(ctx: dict) -> list[str]:
		chk = ctx['http_chk']
		if chk.get('verified', True):
			r: list[str] = []
		else:
			cmds = [cmd for item in chk.get('violations') or [] for cmd in item.get('commands', [])]
			r = ['KB-3 / EXEC-1 violation in active turn (ad-hoc HTTP fetch in shell without persistent Evidence collection): ' + '; '.join(cmds)]
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __is_policy_waived(gate_id: str, pol, lite_lease: dict | None) -> bool:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		# 2026-12-28
		# "Implement Emergency Mode accountability gate across completion and stop planes":
		# https://github.com/dmitry-ai/harness/issues/1166
		return GateEnforcementPolicy.is_answer_gate_waived(gate_id, pol, lite_lease)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`AnswerChecksGate.__classify_wf_err()`
	@classmethod
	def __is_review_auth_err(cls, msg: str) -> bool:
		low = msg.lower()
		is_json_err = all((tok in low for tok in (': line ', ' column ', '(char ')))
		return msg.startswith(cls.__REVIEW_AUTH_PREFIXES) or is_json_err or any((tok in low for tok in cls.__REVIEW_AUTH_TOKENS))
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __lifecycle_messages(ctx: dict) -> list[str]:
		chk = ctx['lifecycle_chk']
		return [] if chk.get('verified', True) else [f'EXEC-5 violation in active turn (code/issue lifecycle incomplete): {v}' for v in chk.get('violations') or []]
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __partial_read_messages(ctx: dict) -> list[str]:
		p_viols = ctx['del_chk'].get('aa_partial_read_violations') or []
		return ['REVIEW-3 / REVIEW-4: Independent A.A reviewer subagent performed a partial/truncated read of the candidate response: ' + '; '.join(p_viols)] if p_viols else []
	# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __plan_deliverable_messages(ctx: dict) -> list[str]:
		chk = ctx.get('plan_deliverable_chk')
		if None is chk and (not ctx.get('blocked_report')) and None is not ctx.get('response'):
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			chk = PlanDeliverableSpecification.evaluate(ctx.get('turn'), str(ctx.get('response') or ''), embedded_artifacts=ctx.get('embedded_artifacts'))
			ctx['plan_deliverable_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __problem_report_messages(ctx: dict) -> list[str]:
		chk = ctx.get('problem_report_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Grounding.AnswerAuditContext import AnswerAuditContext
			from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
			# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
			# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
			reqs = list(turn.get('requests') or ()) if isinstance(turn := ctx.get('turn'), dict) and 'primary' == ctx.get('role') else []
			chk = ProblemReportEvaluator.from_context(ctx.get('response'), AnswerAuditContext(ctx.get('root'), native=ctx.get('native'), policy=AnswerChecksGate.__resolve_policy(ctx), requests=reqs, turn=turn, turn_state=ctx.get('value')), blocked_report=bool(ctx.get('blocked_report'))).evaluate()
			ctx['problem_report_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __record_gate_messages(gate_id: str, code: str, msgs: list[str], defer_lite: bool, issues: list[dict], seen: set[str], lite_deferred: dict[str, list[str]]) -> None:
		for msg in msgs:
			if not msg:
				continue
			if defer_lite:
				bucket = lite_deferred.setdefault(gate_id, [])
				if msg not in bucket:
					bucket.append(msg)
			elif msg not in seen:
				seen.add(msg)
				issues.append({'code': code, 'gate_id': gate_id, 'message': msg})
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __resolve_lite_lease(ctx: dict) -> dict | None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from Df.Harness.lib.completion_core import dfh_hash, dfh_turns_folder
		root = ctx.get('root')
		turns_dir = ctx.get('turns_dir') or (dfh_turns_folder(root) if None is not root else None)
		val = ctx.get('value') if isinstance(ctx.get('value'), dict) else {}
		nat = ctx.get('native') if isinstance(ctx.get('native'), dict) else {}
		cid = str(nat.get('conversation_id') or val.get('conversation_id') or ctx.get('conversation_id') or '').strip()
		tk = str(val.get('key') or ctx.get('turn_key') or '').strip()
		raw_resp = ctx.get('raw_chat_response') if None is not ctx.get('raw_chat_response') else ctx.get('response')
		body_sha = dfh_hash(HeaderRenderer.strip_leading(str(raw_resp)).encode('utf-8')) if None is not raw_resp else str(ctx.get('body_sha256') or '').strip()
		return GateEnforcementPolicy.load_active_lease(turns_dir, cid, tk, allow_prepared=bool(body_sha), response_sha256=body_sha or None) if None is not turns_dir and cid and tk else None
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`AnswerChecksGate.__doc4_messages()`
	# @used-by :meth:`AnswerChecksGate.__problem_report_messages()`
	# @used-by :meth:`AnswerChecksGate.__unfinished_work_banner_messages()`
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __resolve_policy(ctx: dict):
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		pol = ctx.get('aspect_policy')
		if not isinstance(pol, TurnAspectPolicy):
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			# 2026-12-28
			# "Implement Emergency Mode accountability gate across completion and stop planes":
			# https://github.com/dmitry-ai/harness/issues/1166
			val = ctx.get('value') if isinstance(ctx.get('value'), dict) else {}
			ts = {**val, 'aspect_policy': pol} if isinstance(pol, dict) else val
			pol = PlanDeliverableSpecification.resolve_answer_policy(root=ctx.get('root'), turns_dir=ctx.get('turns_dir'), conversation_id=ctx.get('conversation_id'), turn_key=ctx.get('turn_key'), turn=ctx.get('turn'), native=ctx.get('native'), turn_state=ts)
			ctx['aspect_policy'] = pol
		return pol
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`AnswerChecksGate.__scope_deferral_messages()`
	# @used-by :meth:`AnswerChecksGate.__unfinished_work_banner_messages()`
	@staticmethod
	def __resolve_scope_deferral(ctx: dict) -> dict:
		chk = ctx.get('scope_deferral_chk')
		if None is chk:
			from agent_tools.scope_deferral import evaluate_scope_deferral
			chk = evaluate_scope_deferral(ctx.get('turn'), ctx.get('value'), ctx.get('lifecycle_chk'), ctx.get('response'), blocked_report=bool(ctx.get('blocked_report')), project_root=ctx.get('root'))
			ctx['scope_deferral_chk'] = chk
		return chk
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __scatter_banner_messages(ctx: dict) -> list[str]:
		chk = ctx.get('scatter_banner_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
			from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
			issues = ScatterBannerAuditor(HeaderRenderer.strip_leading(str(ctx.get('response') or ''))).audit()
			chk = {'valid': not issues, 'issues': issues}
			ctx['scatter_banner_chk'] = chk
			if isinstance(ctx.get('value'), dict):
				ctx['value']['scatter_banner_check'] = chk
		return [] if (chk or {}).get('valid', True) else list((chk or {}).get('issues') or [])
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __scope_deferral_messages(ctx: dict) -> list[str]:
		# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
		return [] if (chk := AnswerChecksGate.__resolve_scope_deferral(ctx)).get('verified', True) else list(chk.get('violations') or ())
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __unfinished_work_banner_messages(ctx: dict) -> list[str]:
		chk = ctx.get('unfinished_work_banner_chk')
		if None is chk and 'primary' == ctx.get('role') and None is not ctx.get('root') and None is not ctx.get('response'):
			from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
			ops = ctx.get('ops') if isinstance(ctx.get('ops'), dict) else {}
			tdir = ctx.get('turns_dir') or (ops['folder'](ctx['root']) if callable(ops.get('folder')) else None)
			chk = RefusalBannerSpecification.evaluate_unfinished_work({'blocked_report': bool(ctx.get('blocked_report')), 'classifier_extractor': ctx.get('classifier_extractor'), 'native': ctx.get('native'), 'ops': ops, 'policy': AnswerChecksGate.__resolve_policy(ctx), 'response': str(ctx.get('response') or ''), 'root': ctx.get('root'), 'scope_deferral_chk': AnswerChecksGate.__resolve_scope_deferral(ctx), 'turn': ctx.get('turn'), 'turn_key': ctx.get('turn_key'), 'turn_state': ctx.get('value'), 'turns_dir': tdir})
			ctx['unfinished_work_banner_chk'] = chk
			if isinstance(ctx.get('value'), dict):
				ctx['value']['unfinished_work_banner_check'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __verification_obs_messages(ctx: dict) -> list[str]:
		chk = ctx.get('verification_observability_chk')
		if None is chk and None is not ctx.get('root'):
			from agent_tools.verification_observability import evaluate_verification_observability
			chk = evaluate_verification_observability(ctx['root'], ctx.get('native'), ctx.get('turn') or ctx.get('turn_obj'), ctx.get('value') or ctx.get('value_obj'), ctx.get('response'))
			ctx['verification_observability_chk'] = chk
		return [] if (chk or {}).get('verified', True) else [str(chk.get('detail') or 'EXEC-2 / VERIFY-4 verification_observability_check: unresolved shadow-replay failure in active turn')]
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __wf_bucket_messages(ctx: dict, bucket: str) -> list[str]:
		blk = bool(ctx.get('blocked_report'))
		return [m for m in (ctx.get('wf_errs') or ()) if isinstance(m, str) and bucket == AnswerChecksGate.__classify_wf_err(m, blocked_report=blk)]
	ANSWER_GATES = (
		# 2026-12-31
		# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
		# https://github.com/dmitry-ai/harness/issues/1539
		('synthetic_system_message', 'response.synthetic_system_message', SyntheticSystemMessageSpecification.check_context),
		# 2026-12-28
		# "Implement Emergency Mode accountability gate across completion and stop planes":
		# https://github.com/dmitry-ai/harness/issues/1166
		('emergency_report', 'response.emergency_report', EmergencyReportSpecification.check_context),
		# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
		('doc4', 'response.doc4', __doc4_messages),
		# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
		('heading_numbering', 'response.heading_numbering', __heading_numbering_messages),
		('links', 'response.links', lambda c: list(c['link_errs'])),
		# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
		('ephemeral_artifact_link', 'response.ephemeral_artifact_link', __ephemeral_artifact_link_messages),
		('plan_deliverable', 'response.plan_deliverable', __plan_deliverable_messages),
		('causal_probability', 'response.doc2', lambda c: list(c['prob_errs'])),
		('source_grounding', 'response.grounding', lambda c: list(c['source_errs'])),
		('problem_report', 'response.problem_report', __problem_report_messages),
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		('scatter_banner', 'response.file6', __scatter_banner_messages),
		# 2026-12-31
		# "Retire post-hoc exec5 git read gate in AnswerChecksGate":
		# https://github.com/dmitry-ai/harness/issues/1507
		('language_and_stub', 'response.language', lambda c: list(c['lang_errs'])),
		('hook_crash', 'turn.hook_crash', __hook_crash_messages),
		('addon_observability', 'turn.addon_observability', __addon_observability_messages),
		('verification_observability', 'turn.verification_observability', __verification_obs_messages),
		('architecture', 'response.architecture', __architecture_messages),
		('http_fetch', 'turn.http_fetch', __http_messages),
		('compaction', 'turn.compaction', __compaction_messages),
		('evicted_citations', 'turn.evicted_citations', __evicted_messages),
		('delegation', 'turn.delegation', __delegation_messages),
		('aa_partial_read', 'turn.aa_partial_read', __partial_read_messages),
		('issue_first', 'turn.issue_first', lambda c: [] if c['issue_first_chk'].get('verified', True) else list(c['issue_first_chk'].get('violations') or [])),
		('code_lifecycle', 'turn.code_lifecycle', __lifecycle_messages),
		('scope_deferral', 'turn.scope_deferral', __scope_deferral_messages),
		# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
		('unfinished_work_banner', 'response.file6', __unfinished_work_banner_messages),
		('tdd', 'turn.tdd', lambda c: [] if c['tdd_chk'].get('verified', True) else list(c['tdd_chk'].get('violations') or [])),
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		('blocked_report', 'turn.blocked_report', lambda c: AnswerChecksGate.__wf_bucket_messages(c, 'blocked_report')),
		('factual_kb_note', 'turn.factual_kb_note', lambda c: AnswerChecksGate.__wf_bucket_messages(c, 'factual_kb_note')),
		('review_authorize', 'turn.review_authorize', lambda c: AnswerChecksGate.__wf_bucket_messages(c, 'review_authorize')),
		('workflow', 'turn.workflow', lambda c: AnswerChecksGate.__wf_bucket_messages(c, 'workflow')),
	)
