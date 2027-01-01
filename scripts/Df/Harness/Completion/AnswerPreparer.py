# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
# 2026-12-31
# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
# https://github.com/dmitry-ai/harness/issues/1590
from Df.Harness.Completion.AnswerCheckReceipt import AnswerCheckReceipt
# 2026-12-30
# "Implement FreestyleCompletionFastPath and revoked-step immunity":
# https://github.com/dmitry-ai/harness/issues/1309
from Df.Harness.Completion.FreestyleCompletionFastPath import FreestyleCompletionFastPath
# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
from Df.Harness.Completion.PrimaryDeliverableCheckpoint import PrimaryDeliverableCheckpoint
# 2026-12-28
# "Implement Emergency Mode accountability gate across completion and stop planes":
# https://github.com/dmitry-ai/harness/issues/1166
from Df.Harness.Gate.EmergencyReportSpecification import EmergencyReportSpecification
from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
# 2026-12-31
# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
# https://github.com/dmitry-ai/harness/issues/1539
from Df.Harness.Gate.SyntheticSystemMessageSpecification import SyntheticSystemMessageSpecification
from Df.Harness.Grounding.AnswerAuditContext import AnswerAuditContext
from Df.Harness.lib.blocked_report_ops import dfh_audit_runner_workflow_scope, dfh_pending_workflow_alignment_issues, dfh_prepare_and_sync_authorized_workflow, dfh_record_blocked_report_entry, dfh_sync_authorized_workflow_requests
from Df.Harness.lib.completion_checks import dfh_factual_kb_note_issues, dfh_is_client_deliverable_path
from Df.Harness.lib.completion_compaction import dfh_compact_compaction_check, dfh_find_evicted_cited_files, dfh_write_compaction_index_file
from Df.Harness.lib.completion_core import dfh_hash, dfh_json, dfh_now, dfh_persist, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turns_folder
from Df.Harness.lib.completion_record import dfh_matches_recorded_response, dfh_record
from Df.Harness.lib.completion_state import dfh_load_turn_state, dfh_unchanged
from Df.Harness.lib.path_resolve import dfh_project_paths
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class AnswerPreparer:
	# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
	# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
	# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__run_fast_preparer()`
	# @used-by tests/101–120/116.py::T116::t4
	# @used-by tests/141–160/156.py::T156::_make_preparer
	# @used-by tests/201–220/212.py
	# @used-by tests/201–220/212.py::T212::t3
	# @used-by tests/21–40/26.py::T26::t11
	# @used-by tests/21–40/33.py::T33::t11
	# @used-by tests/21–40/33.py::T33::t3
	# @used-by tests/21–40/33.py::T33::t4
	# @used-by tests/21–40/33.py::T33::t6
	# @used-by tests/21–40/33.py::T33::t8
	# @used-by tests/21–40/37.py::T37::_make_preparer
	# @used-by tests/21–40/37.py::T37::t9
	# @used-by tests/221–240/225.py::T225::t4
	# @used-by tests/221–240/225.py::T225::t6
	# @used-by tests/221–240/239.py::T239::_mk_preparer
	# @used-by tests/61–80/66.py::T66::_mk_preparer
	def __init__(self, root: str | Path, response: str, result: dict, native: dict, turn: dict, *, blocked_report: bool=False, response_path: Path | str | None=None, _ops: dict[str, Any] | None=None) -> None:
		self.__ops, self.pp = (_ops or {}, dfh_project_paths(root, exact_root=True))
		self.root, self.blocked_report, self.response_path, self.result, self.native, self.turn = (self.pp.root, bool(blocked_report), response_path, result, native, turn)
		self.__init_composite(response)
		state_fn = self.__ops.get('state') or (lambda r, n, t: dfh_load_turn_state(r, n, t, ops=self.__ops))
		self.path, self.value = state_fn(self.root, native, turn)
		self.allow_reprepare, self.workflow_path, self.wf_state, self.admission_check = (False, self.pp.workflow_json, None, None)
		self.wf_identifiers, self.wf_covered, self.is_finalized, self.has_substantive_hm = (set(), set(), False, False)
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		# 2026-12-31
		# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
		# https://github.com/dmitry-ai/harness/issues/1590
		self.__lite_deferred, self.__policy, self.__check_receipt_ok = ({}, None, False)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__is_gate_waived()`
	# @used-by :meth:`AnswerPreparer.__mark_lite_prepared()`
	# @used-by :meth:`AnswerPreparer._fail_gate()`
	def __active_lite_lease(self) -> dict[str, Any] | None:
		turns_dir, (cid, tk), body_sha = ((self.__ops.get('folder') or dfh_turns_folder)(self.root), self.__lite_owner(), self.__clean_body_sha())
		prep = self.value.get('prepared')
		same_prep = isinstance(prep, dict) and (dfh_matches_recorded_response(prep, self.response, self.sha, ops=self.__ops) or body_sha == prep.get('body_sha256'))
		return GateEnforcementPolicy.load_active_lease(turns_dir, cid, tk, allow_prepared=self.allow_reprepare or same_prep, response_sha256=None if self.allow_reprepare else body_sha)
	# @used-by :meth:`AnswerPreparer.run()`
	def __audit_workflow_scope(self) -> None:
		if self.workflow_path.exists():
			from agent_tools.workflow import load
			self.wf_state = load(self.root)
			self.wf_identifiers = {req['id'] for req in self.turn['requests']}
			self.wf_covered = {req['id'] for req in self.wf_state['requests']} & self.wf_identifiers
			self.is_finalized = 'complete' == self.wf_state.get('stages', {}).get('finalize', {}).get('status')
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		try:
			dfh_audit_runner_workflow_scope(self, factual_kb_fn=dfh_factual_kb_note_issues, is_deliv_fn=dfh_is_client_deliverable_path)
		except ValueError as exc:
			if 'Adopt all exact current requests' in str(exc):
				self._fail_gate('workflow', str(exc), cause=exc)
			else:
				raise
	# @used-by :meth:`AnswerPreparer.run()`
	def __authorize_and_sync_workflow(self) -> None:
		now_fn = self.__ops.get('now') or dfh_now
		if self.blocked_report:
			dfh_record_blocked_report_entry(self)
		elif None is self.wf_state or (not self.wf_covered):
			self._record_journal_entry()
		elif self.is_finalized and (not self.has_substantive_hm):
			self.__post_finalize_workflow(now_fn)
		else:
			from agent_tools.review import authorize
			# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
			approval = None
			try:
				approval = authorize(self.root, self.wf_state, response=self.response, request_ids=self.wf_identifiers)
			except (OSError, ValueError) as exc:
				self._fail_gate('review_authorize', str(exc), cause=exc)
			if None is approval:
				self._record_journal_entry()
			else:
				self.__sync_authorized_workflow(approval, now_fn)
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`AnswerPreparer.__finalize_prepared_state()`
	def __build_prepared_result(self, title_sync: Any) -> dict[str, Any]:
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		r = {**self.result, 'compaction_check': dfh_compact_compaction_check(self.value['compaction_check']), **(self.value.get('prepared') or {}), 'ready': True, 'status': 'prepared', 'delivery_verified': False, 'admission_verification': self.admission_check}
		if None is not title_sync:
			r['conversation_title_sync'] = title_sync
		# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
		for k in ('lite_deferred_diagnostics', 'primary_deliverables_sealed'):
			if self.value.get(k):
				r[k] = dict(self.value[k])
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	def __check_aa_partial_read(self) -> None:
		if aa_part_errs := self.value['delegation_check'].get('aa_partial_read_violations') or []:
			self._fail_gate('aa_partial_read', 'REVIEW-3 / REVIEW-4: Independent A.A reviewer subagent performed a partial/truncated read of the candidate response: ' + '; '.join(aa_part_errs))
	# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
	# @used-by :meth:`AnswerPreparer.run()`
	def __check_blocked_report_input(self) -> None:
		if self.blocked_report:
			from Df.Harness.Completion.BlockedReportInputSpecification import BlockedReportInputSpecification
			if None is not (err := BlockedReportInputSpecification(self.pp).issue(self.response_path)):
				self._fail_gate('blocked_report', err)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.run()`
	def __check_causal_probability(self) -> None:
		from agent_tools.causal_checks import unsupported_probability_claims
		issues = unsupported_probability_claims(self.response)
		self.value['causal_probability_check'] = {'verified': not issues, 'issues': issues}
		if issues:
			self._fail_gate('causal_probability', 'Unsupported causal probability basis: ' + '; '.join(issues))
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	def __check_evicted_citations(self) -> None:
		if unreread_cited := dfh_find_evicted_cited_files(self.root, self.pp, self.result['turn_key'], self.value['compaction_check'], self.response):
			self._fail_gate('evicted_citations', 'COMPACT-1 / KB-3 violation in active turn: primary source file(s) read before CHECKPOINT were evicted from context and cited in response without re-reading after checkpoint: ' + ', '.join(unreread_cited), extra={'cited_files': unreread_cited})
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.run()`
	def __check_scatter_banner(self) -> None:
		from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		issues = ScatterBannerAuditor(HeaderRenderer.strip_leading(self.response or '')).audit()
		self.value['scatter_banner_check'] = {'valid': not issues, 'issues': issues}
		if issues:
			self._fail_gate('scatter_banner', '; '.join(issues))
	# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
	# @used-by :meth:`AnswerPreparer.run()`
	def __check_source_grounding(self) -> None:
		from agent_tools.response_grounding import response_source_and_kb_issues
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		source_issues = response_source_and_kb_issues(AnswerAuditContext(self.root, doc4_checked=True, native=self.native, policy=self.active_policy(), requests=self.turn['requests'], skip_df_analysis=True, touched_files=self.turn.get('touched_files'), turn=self.turn, turn_state=self.value), self.response)
		self.value['source_kb_check'] = {'verified': not source_issues, 'issues': source_issues}
		if source_issues:
			self._fail_gate('source_grounding', '; '.join(source_issues))
	# @used-by :meth:`AnswerPreparer.run()`
	# @used-by tests/21–40/33.py::T33::t11
	# @used-by tests/21–40/33.py::T33::t3
	def __check_turn_hygiene(self) -> None:
		# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
		self.__seal_primary_deliverables()
		# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
		# 2026-12-28
		# "Implement Emergency Mode accountability gate across completion and stop planes":
		# https://github.com/dmitry-ai/harness/issues/1166
		EmergencyReportSpecification.check_runner(self)
		EphemeralArtifactLinkSpecification.check_runner(self)
		PlanDeliverableSpecification.check_runner(self)
		self.__check_violation_gates()
		self.__check_evicted_citations()
		if not self.value['delegation_check']['verified']:
			dc = self.value['delegation_check']
			# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
			self._fail_gate('delegation', f"REVIEW-1 / KB-3 violation in active turn: bulk primary-agent research (tool_steps={dc['tool_step_count']}, max_streak={dc.get('max_unpersisted_step_streak', 0)} > {dc['max_unpersisted_steps']}, or unpersisted_source_reads={dc.get('max_unpersisted_source_reads', 0)} >= {dc.get('max_allowed_unpersisted_source_reads', 10)}) executed without A.F/A.A subagent delegation or incremental ꘖ/KB persistence")
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		# 2026-12-31
		# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
		# https://github.com/dmitry-ai/harness/issues/1590
		if not self.__check_receipt_ok:
			AnswerCheckReceipt.run_hygiene(self, self.__ops, self.__seal_primary_deliverables)
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		self.__check_aa_partial_read()
		# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
		self.__check_unfinished_work_banner()
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	def __check_unfinished_work_banner(self) -> None:
		from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
		tdir = (self.__ops.get('folder') or dfh_turns_folder)(self.root)
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		res = RefusalBannerSpecification.evaluate_unfinished_work({'blocked_report': self.blocked_report, 'native': self.native, 'ops': self.__ops, 'policy': self.active_policy(), 'response': self.response or '', 'root': self.root, 'scope_deferral_chk': self.value.get('scope_deferral_check'), 'turn': self.turn, 'turn_key': self.value.get('key') or self.result.get('turn_key'), 'turn_state': self.value, 'turns_dir': tdir})
		self.value['unfinished_work_banner_check'] = res
		if not res.get('verified', True):
			self._fail_gate('unfinished_work_banner', '; '.join((str(v) for v in (res.get('violations') or ()))) or 'FILE-6 unfinished-work refusal banner missing')
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	def __check_violation_gates(self) -> None:
		# 2026-12-31
		# "Retire http_fetch blocking check in AnswerPreparer and completion_checks":
		# https://github.com/dmitry-ai/harness/issues/1561
		# 2026-12-31
		# "Retire exec5 blocking check in AnswerPreparer and completion_checks":
		# https://github.com/dmitry-ai/harness/issues/1505
		if not self.value['compaction_check']['verified']:
			unreread_src = self.value['compaction_check'].get('unreread_analysis_sources') or []
			detail = ('COMPACT-1 / KB-3 violation in active turn: analysis.md written after CHECKPOINT without re-reading evicted sibling source.md: ' + ', '.join(unreread_src)) if unreread_src else 'COMPACT-1 / KB-3 violation in active turn: context compaction (CHECKPOINT) occurred after tool calls without post-checkpoint recovery; run recover-checkpoint or inspect transcript_full.jsonl before answer-prepare'
			self._fail_gate('compaction', detail)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__active_lite_lease()`
	# @used-by :meth:`AnswerPreparer.__mark_lite_prepared()`
	def __clean_body_sha(self) -> str:
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		return (self.__ops.get('hash') or dfh_hash)(HeaderRenderer.strip_leading(self.raw_chat_response or '').encode('utf-8'))
	# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
	# @used-by :meth:`AnswerPreparer.__init__()`
	def __init_composite(self, response: str) -> None:
		self.raw_chat_response = response
		eff_resp, self.embedded_artifacts = PlanDeliverableSpecification.assemble_for_turn(response, self.turn)
		self.response = eff_resp
		if isinstance(self.turn, dict):
			if self.embedded_artifacts:
				self.turn['embedded_artifacts'] = self.embedded_artifacts
			else:
				self.turn.pop('embedded_artifacts', None)
		self.sha = (self.__ops.get('hash') or dfh_hash)(eff_resp.encode('utf-8'))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`AnswerPreparer.__sync_authorized_workflow()`
	# @used-by :meth:`AnswerPreparer._fail_gate()`
	# @used-by :meth:`AnswerPreparer._record_journal_entry()`
	def __is_gate_waived(self, gate_id: str) -> bool:
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		# 2026-12-28
		# "Implement Emergency Mode accountability gate across completion and stop planes":
		# https://github.com/dmitry-ai/harness/issues/1166
		return GateEnforcementPolicy.is_answer_gate_waived(gate_id, self.active_policy(), self.__active_lite_lease())
	# @used-by :meth:`AnswerPreparer.run()`
	# @used-by tests/21–40/33.py::T33::t4
	def __finalize_prepared_state(self) -> dict[str, Any]:
		now_fn = self.__ops.get('now') or dfh_now
		persist_fn = self.__ops.get('persist') or (lambda p, v: dfh_persist(p, v, ops=self.__ops))
		self.value['status'] = 'prepared'
		self.value.pop('reserved_journal_steps', None)
		if not self.value.get('readiness_check', {}).get('verified'):
			self.value['readiness_check'] = {'verified': True, 'checked_at': now_fn()}
		if self.value.get('compaction_check', {}).get('occurred') and (not self.turn.get('completed')):
			self.value['compaction_check']['index_file'] = dfh_write_compaction_index_file(self.root, self.value['key'], self.turn, self.value['compaction_check'], folder_fn=self.__ops.get('folder') or dfh_turns_folder, now_fn=now_fn, json_fn=self.__ops.get('json') or dfh_json, hash_fn=self.__ops.get('hash') or dfh_hash)
		# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
		AnswerPrepareReceipt.stamp_prepared(self.value, deferred_gates=self.__lite_deferred.keys())
		persist_fn(self.path, self.value)
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		self.__mark_lite_prepared()
		title_sync = dfh_sync_antigravity_conversation_title(self.root, self.native, self.value['journal'], ops=self.__ops)
		# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
		self.__record_prepared_telemetry()
		# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
		return self.__build_prepared_result(title_sync)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__active_lite_lease()`
	# @used-by :meth:`AnswerPreparer.__mark_lite_prepared()`
	def __lite_owner(self) -> tuple[str, str]:
		cid = str(self.native.get('conversation_id') or self.value.get('conversation_id') or '').strip()
		tk = str(self.value.get('key') or self.result.get('turn_key') or '').strip()
		return (cid, tk)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__finalize_prepared_state()`
	def __mark_lite_prepared(self) -> None:
		if None is not self.__active_lite_lease():
			turns_dir = (self.__ops.get('folder') or dfh_turns_folder)(self.root)
			cid, tk = self.__lite_owner()
			LiteOverrideStore.mark_prepared(turns_dir, cid, tk, response_sha256=self.__clean_body_sha(), deferred_gates=list(self.__lite_deferred.keys()))
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer._record_journal_entry()`
	def __persist_lite_diagnostics(self) -> None:
		persist_fn = self.__ops.get('persist') or (lambda p, v: dfh_persist(p, v, ops=self.__ops))
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		if not self.__lite_deferred:
			if None is not self.value.pop('lite_deferred_diagnostics', None):
				persist_fn(self.path, self.value)
		else:
			self.value['lite_deferred_diagnostics'] = {k: list(v) for k, v in self.__lite_deferred.items()}
			persist_fn(self.path, self.value)
	# @used-by :meth:`AnswerPreparer.__authorize_and_sync_workflow()`
	def __post_finalize_workflow(self, now_fn) -> None:
		from agent_tools.workflow import update
		self._record_journal_entry()
		# @used-by :meth:`AnswerPreparer.__post_finalize_workflow()`
		def _change(state: dict) -> None:
			for req in state.get('requests', []):
				if req['id'] in self.wf_identifiers and (not req.get('response_prepared') or self.allow_reprepare):
					req['response_prepared'] = {'sha256': self.sha, 'prepared_at': now_fn()}
		update(self.root, {'action': 'post_finalize_answer', 'request_ids': sorted(self.wf_identifiers)}, _change)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer._fail_gate()`
	def __record_and_raise_gate_failure(self, gate_id: str, detail: str, *, admission_failed: bool, status: str | None, extra: dict | None, cause: BaseException | None) -> None:
		now_fn = self.__ops.get('now') or dfh_now
		persist_fn = self.__ops.get('persist') or (lambda p, v: dfh_persist(p, v, ops=self.__ops))
		if admission_failed:
			self.value['admission_failure'] = {'detail': detail, 'checked_at': now_fn()}
		if None is not status:
			self.value['status'] = status
		rc: dict[str, Any] = {'verified': False, 'gate_id': gate_id, 'checked_at': now_fn(), 'detail': detail}
		if extra:
			rc.update(extra)
		# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
		if self.value.get('primary_deliverables_sealed'):
			from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
			rc['sealed_primary_summary'] = BlockedReportScopeSpecification.sealed_primary_summary(self.value, self.turn, response=self.response)
		# 2026-12-31
		# "Persist prepare_attempts and last_failed_prepare_gate in AnswerPreparer gate failures":
		# https://github.com/dmitry-ai/harness/issues/1549
		self.value.update({'last_failed_prepare_gate': gate_id, 'prepare_attempts': max(0, int(self.value.get('prepare_attempts') or 0)) + 1, 'readiness_check': rc})
		persist_fn(self.path, self.value)
		if None is cause:
			raise ValueError(detail)
		raise cause
	# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
	# @used-by :meth:`AnswerPreparer.__finalize_prepared_state()`
	def __record_prepared_telemetry(self) -> None:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		TelemetryDigestWriter.record_prepared(self.root, self.native, self.turn, self.value, ops=self.__ops)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.run()`
	def __resolve_reprepare_and_conflict(self) -> None:
		if self.value['prepared'] and (not dfh_matches_recorded_response(self.value['prepared'], self.response, self.sha, ops=self.__ops)):
			if None is not self.value.get('delivery') or 'delivered' == self.value.get('status') or self.turn.get('completed'):
				raise ValueError('Prepared response bytes are immutable after delivery; preserve the earlier version and reconcile before a corrective turn')
			self.allow_reprepare = True
		if 'conflict' == self.value['status']:
			raise ValueError('Resolve the native delivery conflict without overwriting journal history')
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	# @used-by :meth:`AnswerPreparer.run()`
	def __seal_primary_deliverables(self) -> None:
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		PrimaryDeliverableCheckpoint.seal_turn_state(self.value, self.turn, sealed_at=(self.__ops.get('now') or dfh_now)(), response=self.response)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`AnswerPreparer.__authorize_and_sync_workflow()`
	# @used-by tests/21–40/37.py::T37::t9
	def __sync_authorized_workflow(self, approval: dict, now_fn) -> None:
		if not (self.__is_gate_waived('review_authorize') or self.__is_gate_waived('workflow') or self.__is_gate_waived('journal_admission')):
			dfh_prepare_and_sync_authorized_workflow(self, approval, now_fn)
		else:
			align_errs = dfh_pending_workflow_alignment_issues(self.wf_state, self.native['conversation_id'], self.wf_identifiers, response_sha=self.sha, allow_reprepare=self.allow_reprepare)
			if align_errs:
				self._fail_gate('review_authorize', '; '.join(align_errs))
			self._record_journal_entry()
			if isinstance(self.value.get('prepared'), dict):
				try:
					dfh_sync_authorized_workflow_requests(self, approval, now_fn)
				except ValueError:
					if not (self.__is_gate_waived('review_authorize') or self.__is_gate_waived('workflow')):
						raise
	# @used-by :meth:`AnswerPreparer.run()`
	def __verify_delivered_fast_path(self) -> dict[str, Any] | None:
		if 'delivered' != self.value['status']:
			r: dict[str, Any] | None = None
		else:
			recorded = dfh_recorded(self.value)
			if not recorded or (not dfh_matches_recorded_response(recorded, self.response, self.sha, ops=self.__ops)):
				raise ValueError('Delivered response bytes are immutable; preserve the completed turn')
			hash_fn = self.__ops.get('hash') or dfh_hash
			if not self.turn.get('completed') or self.value['delivery'].get('native_response_sha256') != hash_fn(self.turn['response'].encode('utf-8')):
				raise ValueError('The saved native delivery requires foreground reconciliation before preparation')
			record_fn = self.__ops.get('record') or (lambda r_p, n, t, resp, d, **kw: dfh_record(r_p, n, t, resp, d, ops=self.__ops, **kw))
			recorded, admission_check = record_fn(self.root, self.native, self.turn, self.response, self.value['journal'], existing=recorded, purpose='observation')
			r = {**self.result, **recorded, 'ready': True, 'status': 'delivered', 'delivery_verified': True, 'preparation_verified': self.value['delivery'].get('preparation_verified', False), 'admission_verification': admission_check}
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__audit_workflow_scope()`
	# @used-by :meth:`AnswerPreparer.__authorize_and_sync_workflow()`
	# @used-by :meth:`AnswerPreparer.__check_aa_partial_read()`
	# @used-by :meth:`AnswerPreparer.__check_blocked_report_input()`
	# @used-by :meth:`AnswerPreparer.__check_causal_probability()`
	# @used-by :meth:`AnswerPreparer.__check_evicted_citations()`
	# @used-by :meth:`AnswerPreparer.__check_scatter_banner()`
	# @used-by :meth:`AnswerPreparer.__check_source_grounding()`
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	# @used-by :meth:`AnswerPreparer.__check_unfinished_work_banner()`
	# @used-by :meth:`AnswerPreparer.__check_violation_gates()`
	# @used-by :meth:`AnswerPreparer.__sync_authorized_workflow()`
	# @used-by :meth:`AnswerPreparer._record_journal_entry()`
	# @used-by :meth:`AnswerPreparer.run()`
	# @used-by tests/101–120/116.py::T116::t4
	# @used-by tests/21–40/33.py::T33::t6
	# @used-by tests/21–40/37.py::T37::t3
	def _fail_gate(self, gate_id: str, detail: str, *, admission_failed: bool=False, status: str | None=None, extra: dict | None=None, cause: BaseException | None=None) -> None:
		eff_detail = PlanDeliverableSpecification.annotate_detail(self.response, detail, self.embedded_artifacts) if self.embedded_artifacts else detail
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		lease = self.__active_lite_lease()
		waived = self.__is_gate_waived(gate_id)
		if not (waived or (None is not lease and GateEnforcementPolicy.can_defer_answer_gate(gate_id))):
			self.__record_and_raise_gate_failure(gate_id, eff_detail, admission_failed=admission_failed, status=status, extra=extra, cause=cause)
		else:
			bucket = self.__lite_deferred.setdefault(gate_id, [])
			if eff_detail not in bucket:
				bucket.append(eff_detail)
	# @used-by :meth:`AnswerPreparer.__authorize_and_sync_workflow()`
	# @used-by :meth:`AnswerPreparer.__post_finalize_workflow()`
	# @used-by :meth:`AnswerPreparer.__sync_authorized_workflow()`
	# @used-by tests/21–40/37.py::T37::t9
	def _record_journal_entry(self) -> None:
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		self.__persist_lite_diagnostics()
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		rec_ops = {**self.__ops, 'lang_issues': lambda _reqs, _resp: []} if self.__is_gate_waived('language_and_stub') else self.__ops
		record_fn = self.__ops.get('record') or (lambda r_p, n, t, resp, d, **kw: dfh_record(r_p, n, t, resp, d, ops=rec_ops, **kw))
		try:
			self.value['prepared'], self.admission_check = record_fn(self.root, self.native, self.turn, self.response, self.value['journal'], existing=None if self.allow_reprepare else dfh_recorded(self.value), allow_reprepare=self.allow_reprepare)
		except (OSError, ValueError) as exc:
			self._fail_gate('journal_admission', str(exc), admission_failed=True, cause=exc)
		self.value.pop('admission_failure', None)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :meth:`AnswerPreparer.__check_source_grounding()`
	# @used-by :meth:`AnswerPreparer.__check_unfinished_work_banner()`
	# @used-by :meth:`AnswerPreparer.__is_gate_waived()`
	# @used-by tests/201–220/212.py
	def active_policy(self) -> Any:
		if None is self.__policy:
			turns_dir = (self.__ops.get('folder') or dfh_turns_folder)(self.root)
			self.__policy = PlanDeliverableSpecification.resolve_answer_policy(root=self.root, turns_dir=turns_dir, turn=self.turn, native=self.native, turn_state=self.value)
		return self.__policy
	# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
	# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__run_fast_preparer()`
	# @used-by tests/141–160/156.py::T156::t1
	# @used-by tests/141–160/156.py::T156::t2
	# @used-by tests/141–160/156.py::T156::t3
	# @used-by tests/141–160/156.py::T156::t8
	# @used-by tests/141–160/156.py::T156::t9
	# @used-by tests/201–220/212.py::T212::t3
	# @used-by tests/21–40/26.py::T26::t11
	# @used-by tests/21–40/33.py::T33::t8
	# @used-by tests/221–240/225.py::T225::t4
	# @used-by tests/221–240/225.py::T225::t6
	# @used-by tests/221–240/239.py::T239::t4
	# @used-by tests/61–80/66.py::T66::t5
	def run(self) -> dict[str, Any]:
		# 2026-12-31
		# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
		# https://github.com/dmitry-ai/harness/issues/1539
		SyntheticSystemMessageSpecification.check_preparer(self)
		# 2026-12-30
		# "Implement FreestyleCompletionFastPath and revoked-step immunity":
		# https://github.com/dmitry-ai/harness/issues/1309
		if None is not (fast := self.__verify_delivered_fast_path() or FreestyleCompletionFastPath.try_run(self, ops=self.__ops)):
			r = fast
		else:
			# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
			self.__resolve_reprepare_and_conflict()
			# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
			self.__seal_primary_deliverables()
			# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
			self.__check_blocked_report_input()
			# 2026-12-31
			# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
			# https://github.com/dmitry-ai/harness/issues/1590
			self.__check_receipt_ok = AnswerCheckReceipt.run_pre_hygiene(self, self.__ops, (self.__check_causal_probability, self.__check_scatter_banner))
			self.__check_turn_hygiene()
			self.__audit_workflow_scope()
			if not self.__check_receipt_ok:
				self.__check_source_grounding()
			self.__authorize_and_sync_workflow()
			try:
				dfh_unchanged(self.root, self.native, self.turn, ops=self.__ops)
			except (OSError, ValueError, sqlite3.Error) as exc:
				self._fail_gate('turn_unchanged', str(exc), status='preparation_unverified', cause=exc)
			r = self.__finalize_prepared_state()
		return r