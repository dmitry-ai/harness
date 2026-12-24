# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
from Df.Harness.Aspect.AnswerPrepareReceipt import AnswerPrepareReceipt
from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.lib.blocked_report_ops import dfh_audit_runner_workflow_scope, dfh_evaluate_runner_code_hygiene, dfh_prepare_and_sync_authorized_workflow, dfh_record_blocked_report_entry
from Df.Harness.lib.completion_checks import dfh_factual_kb_note_issues, dfh_intermediate_or_language_issues, dfh_is_client_deliverable_path, dfh_issue_first_status, dfh_tdd_status
from Df.Harness.lib.completion_compaction import dfh_compact_compaction_check, dfh_find_evicted_cited_files, dfh_write_compaction_index_file
from Df.Harness.lib.completion_core import dfh_hash, dfh_json, dfh_now, dfh_persist, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turns_folder
from Df.Harness.lib.completion_record import dfh_matches_recorded_response, dfh_record
from Df.Harness.lib.completion_state import dfh_load_turn_state, dfh_unchanged
from Df.Harness.lib.path_resolve import dfh_project_paths
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class AnswerPreparer:
	# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_prepare_once()`
	# @used-by :func:`test_answer_prepare_receipt._prepare_turn()`
	# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_04_cli_execute_threads_response_file_without_type_error()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_01_answer_check_prepare_and_grounding_parity_on_doc4_surface_grants()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_02_link6_waiver_honored_uniformly_across_links_and_source_grounding()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_03_blocked_report_doc4_parity_and_lazy_answer_checks_gate()`
	# @used-by :meth:`test_df_harness_s11_wave2d_tail_cov.DfHarnessS11Wave2dTailCovTests.test_completion_tail()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_04_answer_preparer_builds_composite_preserves_raw_body_sha_and_writes_artifacts_header()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_07_arch1_inside_embedded_plan_and_preparer_doc4_block()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_09_lite_mode_cross_gate_non_waivable_parity_prevents_stop_gate_self_lock()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
	# @used-by :meth:`test_turn_completion.AnswerPreparationRunnerTests.test_gate_id_auto_clearing_and_resolve_journal_dir()`
	def __init__(self, root: str | Path, response: str, result: dict, native: dict, turn: dict, *, blocked_report: bool=False, response_path: Path | str | None=None, _ops: dict[str, Any] | None=None) -> None:
		self.__ops = _ops or {}
		self.pp = dfh_project_paths(root, exact_root=True)
		self.root, self.blocked_report, self.response_path = (self.pp.root, bool(blocked_report), response_path)
		self.result, self.native, self.turn = (result, native, turn)
		self.__init_composite(response)
		state_fn = self.__ops.get('state') or (lambda r, n, t: dfh_load_turn_state(r, n, t, ops=self.__ops))
		self.path, self.value = state_fn(self.root, native, turn)
		self.allow_reprepare, self.workflow_path = (False, self.pp.workflow_json)
		self.wf_state, self.admission_check = (None, None)
		self.wf_identifiers, self.wf_covered = (set(), set())
		self.is_finalized, self.has_substantive_hm = (False, False)
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		self.__lite_deferred: dict[str, list[str]] = {}
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__mark_lite_prepared()`
	# @used-by :meth:`AnswerPreparer.__persist_lite_diagnostics()`
	# @used-by :meth:`AnswerPreparer._fail_gate()`
	def __active_lite_lease(self) -> dict[str, Any] | None:
		turns_dir = (self.__ops.get('folder') or dfh_turns_folder)(self.root)
		cid, tk = self.__lite_owner()
		body_sha = self.__clean_body_sha()
		prep = self.value.get('prepared')
		same_prep = isinstance(prep, dict) and (dfh_matches_recorded_response(prep, self.response, self.sha, ops=self.__ops) or body_sha == prep.get('body_sha256'))
		allow_prep = self.allow_reprepare or same_prep
		req_sha = None if self.allow_reprepare else body_sha
		return GateEnforcementPolicy.load_active_lease(turns_dir, cid, tk, allow_prepared=allow_prep, response_sha256=req_sha)
	# @used-by :meth:`AnswerPreparer.run()`
	def __audit_workflow_scope(self) -> None:
		if self.workflow_path.exists():
			from agent_tools.workflow import load
			self.wf_state = load(self.root)
			self.wf_identifiers = {req['id'] for req in self.turn['requests']}
			self.wf_covered = {req['id'] for req in self.wf_state['requests']} & self.wf_identifiers
			self.is_finalized = 'complete' == self.wf_state.get('stages', {}).get('finalize', {}).get('status')
		dfh_audit_runner_workflow_scope(self, factual_kb_fn=dfh_factual_kb_note_issues, is_deliv_fn=dfh_is_client_deliverable_path)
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
			try:
				approval = authorize(self.root, self.wf_state, response=self.response, request_ids=self.wf_identifiers)
			except (OSError, ValueError) as exc:
				self._fail_gate('review_authorize', str(exc), cause=exc)
			dfh_prepare_and_sync_authorized_workflow(self, approval, now_fn)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	def __check_aa_partial_read(self) -> None:
		aa_part_errs = self.value['delegation_check'].get('aa_partial_read_violations') or []
		if aa_part_errs:
			self._fail_gate('aa_partial_read', 'REVIEW-3 / REVIEW-4: Independent A.A reviewer subagent performed a partial/truncated read of the candidate response: ' + '; '.join(aa_part_errs))
	# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
	# @used-by :meth:`AnswerPreparer.run()`
	def __check_blocked_report_input(self) -> None:
		if self.blocked_report:
			from Df.Harness.Completion.BlockedReportInputSpecification import BlockedReportInputSpecification
			err = BlockedReportInputSpecification(self.pp).issue(self.response_path)
			if None is not err:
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
		unreread_cited = dfh_find_evicted_cited_files(self.root, self.pp, self.result['turn_key'], self.value['compaction_check'], self.response)
		if unreread_cited:
			detail = 'COMPACT-1 / KB-3 violation in active turn: primary source file(s) read before CHECKPOINT were evicted from context and cited in response without re-reading after checkpoint: ' + ', '.join(unreread_cited)
			self._fail_gate('evicted_citations', detail, extra={'cited_files': unreread_cited})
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
		source_issues = response_source_and_kb_issues(self.root, self.response, self.turn['requests'], touched_files=self.turn.get('touched_files'), turn=self.turn, native=self.native, turn_state=self.value, skip_df_analysis=True)
		self.value['source_kb_check'] = {'verified': not source_issues, 'issues': source_issues}
		if source_issues:
			self._fail_gate('source_grounding', '; '.join(source_issues))
	# @used-by :meth:`AnswerPreparer.run()`
	def __check_turn_hygiene(self) -> None:
		from agent_tools.issue_lifecycle import code_and_issue_lifecycle_status
		# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
		EphemeralArtifactLinkSpecification.check_runner(self)
		PlanDeliverableSpecification.check_runner(self)
		self.__check_violation_gates()
		self.__check_evicted_citations()
		if not self.value['delegation_check']['verified']:
			dc = self.value['delegation_check']
			detail = f"REVIEW-1 / KB-3 violation in active turn: bulk primary-agent research (tool_steps={dc['tool_step_count']}, max_streak={dc.get('max_unpersisted_step_streak', 0)} > {dc['max_unpersisted_steps']}, or unpersisted_source_reads={dc.get('max_unpersisted_source_reads', 0)} >= {dc.get('max_allowed_unpersisted_source_reads', 10)}) executed without A.F/A.A subagent delegation or incremental \ua616/KB persistence"
			self._fail_gate('delegation', detail)
		dfh_evaluate_runner_code_hygiene(self, issue_first_fn=self.__ops.get('issue_first_status') or dfh_issue_first_status, lifecycle_fn=self.__ops.get('code_lifecycle_status') or code_and_issue_lifecycle_status, tdd_fn=self.__ops.get('tdd_status') or dfh_tdd_status)
		lang_issues = (self.__ops.get('lang_issues') or (lambda reqs, resp: dfh_intermediate_or_language_issues(reqs, resp, ops=self.__ops)))(self.turn['requests'], self.response)
		self.value['language_and_stub_check'] = {'verified': not lang_issues, 'issues': lang_issues}
		if lang_issues:
			self._fail_gate('language_and_stub', '; '.join(lang_issues))
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		self.__check_aa_partial_read()
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	def __check_violation_gates(self) -> None:
		if not self.value['exec5_check']['verified']:
			commands = [cmd for item in self.value['exec5_check']['violations'] for cmd in item.get('commands', [])]
			self._fail_gate('exec5', 'EXEC-5 violation in active turn (git read command without --no-optional-locks; run recover-turn-violation to record retrospective violation receipt before answer-prepare): ' + '; '.join(commands))
		if not self.value['http_fetch_check']['verified']:
			commands = [cmd for item in self.value['http_fetch_check']['violations'] for cmd in item.get('commands', [])]
			self._fail_gate('http_fetch', 'KB-3 / EXEC-1 violation in active turn (ad-hoc HTTP fetch in shell without persistent Evidence collection; use collect/collect-http or run recover-turn-violation to record retrospective violation receipt before answer-prepare): ' + '; '.join(commands))
		if not self.value['compaction_check']['verified']:
			unreread_src = self.value['compaction_check'].get('unreread_analysis_sources') or []
			detail = ('COMPACT-1 / KB-3 violation in active turn: analysis.md written after CHECKPOINT without re-reading evicted sibling source.md: ' + ', '.join(unreread_src)) if unreread_src else 'COMPACT-1 / KB-3 violation in active turn: context compaction (CHECKPOINT) occurred after tool calls without post-checkpoint recovery; run recover-checkpoint or inspect transcript_full.jsonl before answer-prepare'
			self._fail_gate('compaction', detail)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerPreparer.__active_lite_lease()`
	# @used-by :meth:`AnswerPreparer.__mark_lite_prepared()`
	def __clean_body_sha(self) -> str:
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		clean = HeaderRenderer.strip_leading(self.raw_chat_response or '')
		return (self.__ops.get('hash') or dfh_hash)(clean.encode('utf-8'))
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
	# @used-by :meth:`AnswerPreparer.run()`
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
		r = {**self.result, 'compaction_check': dfh_compact_compaction_check(self.value['compaction_check']), **self.value['prepared'], 'ready': True, 'status': 'prepared', 'delivery_verified': False, 'admission_verification': self.admission_check}
		if None is not title_sync:
			r['conversation_title_sync'] = title_sync
		if self.value.get('lite_deferred_diagnostics'):
			r['lite_deferred_diagnostics'] = dict(self.value['lite_deferred_diagnostics'])
		return r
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
		if None is self.__active_lite_lease() or (not self.__lite_deferred):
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
		self.value['readiness_check'] = rc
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
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._fail_hygiene_gates()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_audit_runner_workflow_scope()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_prepare_and_sync_authorized_workflow()`
	# @used-by :func:`Df.Harness.lib.hook_addon_ops.dfh_check_runner_addon_observability()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_check_runner_hook_crashes()`
	# @used-by :func:`Df.Harness.lib.hook_verif_ops.dfh_check_runner_verification_observability()`
	# @used-by :meth:`AnswerPreparer.__authorize_and_sync_workflow()`
	# @used-by :meth:`AnswerPreparer.__check_aa_partial_read()`
	# @used-by :meth:`AnswerPreparer.__check_blocked_report_input()`
	# @used-by :meth:`AnswerPreparer.__check_causal_probability()`
	# @used-by :meth:`AnswerPreparer.__check_evicted_citations()`
	# @used-by :meth:`AnswerPreparer.__check_scatter_banner()`
	# @used-by :meth:`AnswerPreparer.__check_source_grounding()`
	# @used-by :meth:`AnswerPreparer.__check_turn_hygiene()`
	# @used-by :meth:`AnswerPreparer.__check_violation_gates()`
	# @used-by :meth:`AnswerPreparer._record_journal_entry()`
	# @used-by :meth:`AnswerPreparer.run()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.check_runner()`
	# @used-by :meth:`Df.Harness.Gate.EphemeralArtifactLinkSpecification.EphemeralArtifactLinkSpecification.check_runner()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.__check_answer_doc4()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.check_runner()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingEvaluator.HeadingNumberingEvaluator.check_runner()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.check_runner()`
	# @used-by :meth:`Df.Harness.Grounding.ScopeDeferralEvaluator.ScopeDeferralEvaluator.check_runner()`
	def _fail_gate(self, gate_id: str, detail: str, *, admission_failed: bool=False, status: str | None=None, extra: dict | None=None, cause: BaseException | None=None) -> None:
		eff_detail = PlanDeliverableSpecification.annotate_detail(self.response, detail, self.embedded_artifacts) if self.embedded_artifacts else detail
		if not (GateEnforcementPolicy.can_defer_answer_gate(gate_id) and None is not self.__active_lite_lease()):
			self.__record_and_raise_gate_failure(gate_id, eff_detail, admission_failed=admission_failed, status=status, extra=extra, cause=cause)
		else:
			bucket = self.__lite_deferred.setdefault(gate_id, [])
			if eff_detail not in bucket:
				bucket.append(eff_detail)
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_prepare_and_sync_authorized_workflow()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_record_blocked_report_entry()`
	# @used-by :meth:`AnswerPreparer.__authorize_and_sync_workflow()`
	# @used-by :meth:`AnswerPreparer.__post_finalize_workflow()`
	def _record_journal_entry(self) -> None:
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		self.__persist_lite_diagnostics()
		record_fn = self.__ops.get('record') or (lambda r_p, n, t, resp, d, **kw: dfh_record(r_p, n, t, resp, d, ops=self.__ops, **kw))
		try:
			self.value['prepared'], self.admission_check = record_fn(self.root, self.native, self.turn, self.response, self.value['journal'], existing=None if self.allow_reprepare else dfh_recorded(self.value), allow_reprepare=self.allow_reprepare)
		except (OSError, ValueError) as exc:
			self._fail_gate('journal_admission', str(exc), admission_failed=True, cause=exc)
		self.value.pop('admission_failure', None)
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_prepare_once()`
	# @used-by :func:`test_answer_prepare_receipt._prepare_turn()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_01_answer_check_prepare_and_grounding_parity_on_doc4_surface_grants()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_02_link6_waiver_honored_uniformly_across_links_and_source_grounding()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_03_blocked_report_doc4_parity_and_lazy_answer_checks_gate()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_04_answer_preparer_builds_composite_preserves_raw_body_sha_and_writes_artifacts_header()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_07_arch1_inside_embedded_plan_and_preparer_doc4_block()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_09_lite_mode_cross_gate_non_waivable_parity_prevents_stop_gate_self_lock()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
	# @used-by :meth:`test_turn_completion.AnswerPreparationRunnerTests.test_gate_id_auto_clearing_and_resolve_journal_dir()`
	def run(self) -> dict[str, Any]:
		delivered = self.__verify_delivered_fast_path()
		if None is not delivered:
			r = delivered
		else:
			# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
			self.__resolve_reprepare_and_conflict()
			# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
			self.__check_blocked_report_input()
			self.__check_causal_probability()
			self.__check_scatter_banner()
			self.__check_turn_hygiene()
			self.__audit_workflow_scope()
			self.__check_source_grounding()
			self.__authorize_and_sync_workflow()
			try:
				dfh_unchanged(self.root, self.native, self.turn, ops=self.__ops)
			except (OSError, ValueError, sqlite3.Error) as exc:
				self._fail_gate('turn_unchanged', str(exc), status='preparation_unverified', cause=exc)
			r = self.__finalize_prepared_state()
		return r