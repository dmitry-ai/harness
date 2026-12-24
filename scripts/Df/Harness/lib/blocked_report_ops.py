# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.hook_addon_ops import dfh_check_runner_addon_observability
from Df.Harness.lib.hook_crash_ops import dfh_check_runner_hook_crashes
from Df.Harness.lib.hook_verif_ops import dfh_check_runner_verification_observability
import json
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
from Df.Harness.Completion.BlockedReportPolicySpecification import BlockedReportPolicySpecification
_BLOCKER_HINT_RE = BlockedReportPolicySpecification.BLOCKER_HINT_RE
_CLIENT_HM_CLAIM_RE = BlockedReportPolicySpecification.CLIENT_HM_CLAIM_RE
_FENCED_RE = re.compile(r'```[\s\S]*?```')
# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
_FORBIDDEN_BLOCKED_REPORT_RE = re.compile(r'(?i)(?:context_rotation_required|compaction_context_rotation|autonomous_context_rotation|compaction_rotation_threshold|turn\s+budget\s+(?:ceiling|gate|limit)|(?:blocked|stopped|paused|halted|triggered|exceeded|reached|hit|due\s+to|because\s+of|reason)\b[^\n]{0,40}\b(?:graceful_checkpoint_required|max_checkpoints|max_tool_steps|max_window_5h\w*)\b|\b(?:graceful_checkpoint_required|max_checkpoints|max_tool_steps|max_window_5h\w*)\b[^\n]{0,40}(?:=|true|exceeded|reached|triggered|blocked|limit|ceiling)|context\s+compaction|\u043a\u043e\u043c\u043f\u0430\u043a\u0446\w*\s+\u043a\u043e\u043d\u0442\u0435\u043a\u0441\u0442\w*|\u0431\u044e\u0434\u0436\u0435\u0442\w*\s+(?:\u0448\u0430\u0433\w*|\u043a\u043e\u043c\u043f\u0430\u043a\u0446\w*)|\u043b\u0438\u043c\u0438\u0442\w*\s+(?:\u0448\u0430\u0433\w*|\u043a\u043e\u043c\u043f\u0430\u043a\u0446\w*|\u043e\u0431\u044a\u0451\u043c\w*|\u043e\u0431\u044a\u0435\u043c\w*))')
_HM_CLAIM_RE = BlockedReportPolicySpecification.HM_CLAIM_RE
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
_JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
_STAGE_HEADING_RE = re.compile(r'(?i)^(?:client\s+identification|client\s+concerns|possible\s+misconceptions|causes\s+of\s+the\s+problem|solution\s+methods|red\s+flags|\u0438\u0434\u0435\u043d\u0442\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u044f\s+\u043a\u043b\u0438\u0435\u043d\u0442\u0430|\u0447\u0442\u043e\s+\u0432\u043e\u043b\u043d\u0443\u0435\u0442|\u0432\u043e\u0437\u043c\u043e\u0436\u043d\u044b\u0435\s+\u0437\u0430\u0431\u043b\u0443\u0436\u0434\u0435\u043d\u0438\u044f|\u043f\u0440\u0438\u0447\u0438\u043d\u044b\s+\u043f\u0440\u043e\u0431\u043b\u0435\u043c\w*|\u043c\u0435\u0442\u043e\u0434\u044b\s+\u0440\u0435\u0448\u0435\u043d\u0438\u044f)\b')
# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
# @used-by :func:`dfh_audit_runner_workflow_scope()`
def _attach_blocked_adoption_diag(runner: Any) -> None:
	if runner.workflow_path.exists():
		runner.value['blocked_workflow_adoption_diagnostics'] = BlockedReportPolicySpecification.workflow_adoption_diagnostics(runner.wf_state, runner.wf_identifiers)
# @used-by :func:`_standard_workflow_errors()`
def _authorize_workflow_errors(root_p: Path, pp: Any, wf_state: dict, wf_ids: set, wf_cov: set, is_fin: bool, substantive_hm: bool, requests_list: list, response: str, *, conversation_id: str | None=None) -> list[str]:
	errs: list[str] = []
	if wf_cov and wf_cov != wf_ids:
		errs.append('Adopt all exact current requests before preparing a tracked analysis response')
	elif _needs_upwork_adoption(pp, wf_cov, requests_list, is_fin, substantive_hm):
		errs.append('REVIEW-3 / REVIEW-4: Adopt current requests (adopt-requests) and complete review authorization before preparing a substantive response in a tracked Upwork project')
	elif wf_cov and (not is_fin or substantive_hm):
		from agent_tools.review import authorize
		try:
			authorize(root_p, wf_state, response=response, request_ids=wf_ids)
		except (OSError, ValueError) as exc:
			errs.append(str(exc))
		errs.extend(dfh_pending_workflow_alignment_issues(wf_state, conversation_id, wf_ids))
	return errs
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
# @used-by :func:`dfh_blocked_report_issues()`
def _blocked_report_scope_issue(pp: Any, response: str, *, workflow_exists: bool, is_finalized: bool, is_doc5: bool) -> str | None:
	if is_finalized:
		r: str | None = 'FILE-3 / REVIEW-3 blocked-report: --blocked-report applies only to pre-finalize tracked workflow projects'
	elif workflow_exists:
		r = BlockedReportPolicySpecification.workflow_scope_issue(is_doc5=is_doc5)
	else:
		r = _code_workspace_blocked_issue(pp, response)
	return r
# @used-by :func:`dfh_evaluate_check_workflow_errors()`
def _check_text_workflow_gate(root_p: Path, pp: Any, value_obj: dict, journal_directory: Any, requests_list: list, response: str, dir_fn) -> list[str]:
	errs: list[str] = []
	if (pp.data_dir / 'client-text/index.json').is_file():
		from agent_tools.text_workflow import gate_requests
		try:
			gate_requests([root_p, dir_fn(root_p, value_obj.get('journal') or journal_directory)], [req['text'] for req in requests_list], response, capture=False)
		except (OSError, ValueError) as exc:
			errs.append(str(exc))
	return errs
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# @used-by :func:`_blocked_report_scope_issue()`
def _code_workspace_blocked_issue(pp: Any, response: str) -> str | None:
	from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
	if not ProblemIssueSpecification.has_github_repo(pp.root):
		r: str | None = 'FILE-3 / REVIEW-3 blocked-report: --blocked-report applies only to pre-finalize tracked workflow projects or tracked GitHub code workspaces'
	else:
		issue_urls = _extract_doc5_issue_urls(response)
		if None is issue_urls:
			r = 'FILE-3 / REVIEW-3 blocked-report: non-workflow code workspaces require a valid hierarchical 4-track DOC-5 blocker report (## 0..## 4)'
		elif not _has_local_open_parent_issue(pp, issue_urls):
			r = 'FILE-3 / REVIEW-3 blocked-report: non-workflow code workspaces require at least one open unparented parent GitHub issue saved in local Evidence/GitHub'
		else:
			r = None
	return r
# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
# @used-by :func:`dfh_blocked_report_issues()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
def _continuation_blocker_issue(cont_path: Path, *, pp: Any=None, workflow_exists: bool=False) -> str | None:
	from types import SimpleNamespace
	eff_pp = pp if None is not pp else SimpleNamespace(continuation_md=cont_path, root=cont_path.parents[2] if 3 <= len(cont_path.parents) else cont_path.parent, workflow_json=None)
	return BlockedReportPolicySpecification(eff_pp).continuation_issue(workflow_exists=workflow_exists)
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
# @used-by :func:`_code_workspace_blocked_issue()`
# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
def _extract_doc5_issue_urls(response: str) -> list[str] | None:
	from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
	from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
	from Df.Harness.Grounding.ProblemTrackAuditor import ProblemTrackAuditor
	from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
	ext = StandaloneProblemSchema(HeadingTreeParser(response or '').parse()).extract()
	blocks = ext['blocks']
	full_blocks = [b for b in blocks if not CommandHygieneAuditSpecification.is_companion_shorthand(b)]
	if ext['errors'] or 4 > len(blocks) or any(({0, 1, 2, 3, 4} - set(b['sections']) for b in full_blocks)) or ProblemTrackAuditor(blocks).audit():
		r: list[str] | None = None
	else:
		# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
		r = [u for b in full_blocks for u in _section_issue_urls(b['sections'][0][1])]
	return r
# @used-by :func:`dfh_evaluate_runner_code_hygiene()`
def _fail_hygiene_gates(runner: Any, if_chk: dict, lc_chk: dict, tdd_chk: dict) -> None:
	if not if_chk['verified']:
		runner._fail_gate('issue_first', '; '.join(if_chk['violations']))
	if not lc_chk['verified']:
		runner._fail_gate('code_lifecycle', 'EXEC-5 violation in active turn (code/issue lifecycle incomplete): ' + '; '.join(lc_chk['violations']))
	if not tdd_chk['verified']:
		runner._fail_gate('tdd', '; '.join(tdd_chk['violations']))
# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
# @used-by :func:`dfh_blocked_report_issues()`
def _forbidden_blocked_report_reason_issue(pp: Any, response: str) -> str | None:
	# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
	from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
	from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
	from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
	resp_prose = '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(response or '') if not fenced))
	cont_prose = ContinuationBlockerSpecification(pp.root).active_blocker_prose()
	conv_err = BlockedReportScopeSpecification.forbidden_convergence_reason_issue(resp_prose, cont_prose)
	# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
	piv_err = BlockedReportScopeSpecification.pivot_escalation_issue(pp.root, resp_prose, cont_prose, response=response)
	if None is not conv_err:
		r: str | None = conv_err
	elif None is not piv_err:
		r = piv_err
	else:
		hit = _FORBIDDEN_BLOCKED_REPORT_RE.search(resp_prose) or _FORBIDDEN_BLOCKED_REPORT_RE.search(cont_prose)
		r = None if None is hit else 'FILE-3 / ARCH-2 blocked-report: --blocked-report is prohibited for CONTEXT_ROTATION_REQUIRED, context compaction, or step/compaction budget limits; resolve autonomously inside the active turn (recover-checkpoint, Red-First test, subtask split, or self subagent delegation)'
	return r
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# @used-by :func:`_code_workspace_blocked_issue()`
def _has_local_open_parent_issue(pp: Any, issue_urls: list[str]) -> bool:
	from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
	r = False
	for raw_url in issue_urls:
		parsed = ProblemIssueSpecification.parse_issue_url(raw_url)
		if None is not parsed and ProblemIssueSpecification.is_valid_open_parent_issue(pp.root, parsed[0], int(parsed[1]), include_global=False):
			r = True
			break
	return r
# @used-by :func:`_standard_workflow_errors()`
# @used-by :func:`dfh_audit_runner_workflow_scope()`
def _has_substantive_hm(kb_scan: dict, turn_obj: dict, value_obj: dict, response: str, del_chk: dict, is_fin: bool, root_p: Path, is_deliv_fn) -> bool:
	has_kb_mut = kb_scan['has_normative'] or bool(turn_obj.get('issue_actions')) or bool(value_obj.get('github_issues'))
	touches_deliv = any((is_deliv_fn(tf, root_p) for tf in (turn_obj.get('touched_files') or ())))
	has_hm = bool(_HM_CLAIM_RE.search(response))
	if is_fin:
		r = bool(kb_scan['has_analysis'] or (has_hm and 0 == del_chk.get('aa_subagent_step_count', 0)))
	else:
		r = bool(has_hm or has_kb_mut or touches_deliv)
	return r
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# @used-by :func:`dfh_blocked_report_issues()`
# @used-by :meth:`test_df_harness_s11_wave2d_completion_cov.DfHarnessS11Wave2dCompletionCovTests.test_blocked_report_and_workflow_sync_ops()`
# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
def _is_doc5_blocker_analysis(response: str) -> bool:
	from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
	from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
	from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
	txt = response or ''
	has_key = '"Issue"' in txt or '"Source Project"' in txt
	if not has_key:
		r = False
	else:
		roots = HeadingTreeParser(txt).parse()
		if MixedTurnProblemSchema.has_mixed_sections(roots):
			r = True
		else:
			blocks = StandaloneProblemSchema(roots).extract()['blocks']
			r = any((0 in b['sections'] and {1, 2, 3, 4} <= set(b['sections']) for b in blocks))
	return r
# 2026-12-10 "Reject blocked reports that blame a local Harness defect": https://github.com/dmitry-ai/harness/issues/672
# @used-by :func:`dfh_blocked_report_issues()`
def _local_defect_blocker_issue(pp: Any, response: str) -> str | None:
	from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
	from Df.Harness.Grounding.LocalHarnessDefectBlockerSpecification import LocalHarnessDefectBlockerSpecification
	from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
	resp_prose = '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(response or '') if not fenced))
	return LocalHarnessDefectBlockerSpecification.issue(resp_prose + '\n' + ContinuationBlockerSpecification(pp.root).active_blocker_prose())
# @used-by :func:`_authorize_workflow_errors()`
# @used-by :func:`dfh_audit_runner_workflow_scope()`
def _needs_upwork_adoption(pp: Any, wf_cov: set, requests_list: list, is_fin: bool, substantive_hm: bool) -> bool:
	is_client_text = any((re.search('(?:^|\\s)/df-(?:article|proposal)\\b', req.get('text', '')) for req in requests_list))
	return (not wf_cov) and pp.project_json.is_file() and (not is_client_text) and (not is_fin or substantive_hm)
# @used-by :func:`dfh_pending_workflow_alignment_issues()`
# @used-by :func:`dfh_sync_authorized_workflow_requests()`
def _pending_workflow_ids(wf_state: dict, conversation_id: str | None, wf_identifiers: set) -> set:
	reqs = wf_state.get('requests') or []
	return {req['id'] for req in reqs if not req.get('response_prepared') and (req.get('native_conversation_id') in (None, conversation_id) or req['id'] in wf_identifiers)}
# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
# @used-by :func:`dfh_evaluate_runner_code_hygiene()`
# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_03_completion_check_answer_and_runner_audits_enforce_headings()`
def _run_runner_audits(runner: Any) -> None:
	from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
	from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
	from agent_tools.arch.evaluator import check_runner_architecture
	dfh_check_runner_hook_crashes(runner)
	dfh_check_runner_addon_observability(runner)
	dfh_check_runner_verification_observability(runner)
	ProblemReportEvaluator.check_runner(runner)
	HeadingNumberingEvaluator.check_runner(runner)
	check_runner_architecture(runner)
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip()`
def _section_issue_url(body: str) -> str | None:
	m = _JSON_FENCE_RE.search(body or '')
	r: str | None = None
	if None is not m:
		try:
			obj = json.loads(m.group(1))
		except ValueError:
			obj = None
		if isinstance(obj, dict) and isinstance(obj.get('Issue'), str):
			r = obj['Issue'].strip() or None
	return r
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
# @used-by :func:`_extract_doc5_issue_urls()`
# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip()`
def _section_issue_urls(body: str) -> list[str]:
	from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls
	m = _JSON_FENCE_RE.search(body or '')
	r: list[str] = []
	if None is not m:
		try:
			obj = json.loads(m.group(1))
		except ValueError:
			obj = None
		r = dfh_extract_metadata_issue_urls(obj if isinstance(obj, dict) else None)
	return r
# @used-by :func:`dfh_evaluate_check_workflow_errors()`
def _standard_workflow_errors(root_p: Path, pp: Any, response: str, requests_list: list, turn_obj: dict, value_obj: dict, del_chk: dict, *, factual_kb_fn, is_deliv_fn) -> list[str]:
	from agent_tools.workflow import load
	wf_state = load(root_p)
	wf_ids = {req['id'] for req in requests_list}
	wf_cov = {req['id'] for req in wf_state.get('requests') or []} & wf_ids
	is_fin = 'complete' == wf_state.get('stages', {}).get('finalize', {}).get('status')
	kb_scan = factual_kb_fn(root_p, turn_obj)
	wf_errs = [f'KB-2 / DOC-1 violation in factual research note: {e}' for e in kb_scan['issues']]
	substantive_hm = _has_substantive_hm(kb_scan, turn_obj, value_obj, response, del_chk, is_fin, root_p, is_deliv_fn)
	wf_errs.extend(_authorize_workflow_errors(root_p, pp, wf_state, wf_ids, wf_cov, is_fin, substantive_hm, requests_list, response, conversation_id=value_obj.get('conversation_id')))
	return wf_errs
# @used-by :func:`dfh_sync_authorized_workflow_requests()`
def _update_reprepared_workflow(runner: Any, now_fn) -> None:
	from agent_tools.workflow import update
	# @used-by :func:`_update_reprepared_workflow()`
	def _mutate(state: dict) -> None:
		for req in state.get('requests', []):
			if req['id'] in runner.wf_identifiers:
				req['response_prepared'] = {'sha256': runner.sha, 'prepared_at': now_fn()}
	update(runner.root, {'action': 'reprepare_before_delivery', 'request_ids': sorted(runner.wf_identifiers)}, _mutate)
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__audit_workflow_scope()`
def dfh_audit_runner_workflow_scope(runner: Any, *, factual_kb_fn, is_deliv_fn) -> None:
	if runner.blocked_report:
		# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
		# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
		_attach_blocked_adoption_diag(runner)
		# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
		issues = dfh_blocked_report_issues(runner.pp, runner.response, workflow_exists=runner.workflow_path.exists(), is_finalized=runner.is_finalized, response_path=getattr(runner, 'response_path', None), turn=getattr(runner, 'turn', None), turn_state=getattr(runner, 'value', None))
		if issues:
			runner._fail_gate('blocked_report', '; '.join(issues))
	elif runner.workflow_path.exists():
		kb_scan = factual_kb_fn(runner.root, runner.turn)
		if kb_scan['issues']:
			runner._fail_gate('factual_kb_note', 'KB-2 / DOC-1 violation in factual research note: ' + '; '.join(kb_scan['issues']))
		runner.has_substantive_hm = _has_substantive_hm(kb_scan, runner.turn, runner.value, runner.response, runner.value['delegation_check'], runner.is_finalized, runner.root, is_deliv_fn)
		if runner.wf_covered and runner.wf_covered != runner.wf_identifiers:
			raise ValueError('Adopt all exact current requests before preparing a tracked analysis response')
		if _needs_upwork_adoption(runner.pp, runner.wf_covered, runner.turn['requests'], runner.is_finalized, runner.has_substantive_hm):
			runner._fail_gate('workflow_adoption', 'REVIEW-3 / REVIEW-4: Adopt current requests (adopt-requests) and complete review authorization before preparing a substantive response in a tracked Upwork project')
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
# @used-by :func:`dfh_audit_runner_workflow_scope()`
# @used-by :func:`dfh_evaluate_check_workflow_errors()`
# @used-by :meth:`Df.Harness.Analysis.SchemaHelp.SchemaHelp.__blocked_report()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportAuditor.BlockedReportAuditor.run()`
# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_06_controlled_pivot_escalation_policy_and_sibling_closure_integration()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_01_forbidden_convergence_lock_excuses_rejected_in_response_and_continuation()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_02_unblocked_independent_open_turn_issues_rejected_while_blocked_family_and_closed_allowed()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_04_real_issue_first_readcache_worktree_liveness_and_external_request_urls()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_05_repo_local_evidence_global_isolation_and_uncommitted_files_msg()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_01_workflow_blocked_report_rejects_plain_non_doc5_response_like_step5()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_02_continuation_freshness_rejects_stale_prior_turn_and_archived_only_continuation()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_03_review3_structural_guard_blocks_renamed_hypotheses_and_probs_in_part1_while_allowing_part2()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_05_schema_help_blocked_report_example_roundtrips_with_doc5_requirement()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_07_complete_stage_and_reply_prepared_invalidate_stale_continuation()`
# @used-by :meth:`test_df_harness_s11_wave2d_completion_cov.DfHarnessS11Wave2dCompletionCovTests.test_blocked_report_and_workflow_sync_ops()`
# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_02_file6_refusal_banner_aspect_is_hard_invariant_and_wired_in_blocked_report()`
# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_04_blocked_report_topic_matches_owner_and_roundtrips()`
# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_04_adversarial_silent_blocked_report_client_prose_and_tier0_arch()`
def dfh_blocked_report_issues(pp: Any, response: str, *, workflow_exists: bool, is_finalized: bool, response_path: Path | str | None=None, turn: Any=None, turn_state: Any=None) -> list[str]:
	from Df.Harness.Completion.BlockedReportInputSpecification import BlockedReportInputSpecification
	# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
	from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
	# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
	# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
	is_doc5 = _is_doc5_blocker_analysis(response or '')
	policy = BlockedReportPolicySpecification(pp)
	scope_err = _blocked_report_scope_issue(pp, response, workflow_exists=workflow_exists, is_finalized=is_finalized, is_doc5=is_doc5)
	cont_err = _continuation_blocker_issue(pp.continuation_md, pp=pp, workflow_exists=workflow_exists)
	# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
	forbid_err = _forbidden_blocked_report_reason_issue(pp, response)
	# 2026-12-10 "Reject blocked reports that blame a local Harness defect": https://github.com/dmitry-ai/harness/issues/672
	local_err = _local_defect_blocker_issue(pp, response)
	# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
	input_err = BlockedReportInputSpecification(pp).issue(response_path)
	unblocked_err = BlockedReportScopeSpecification.unblocked_turn_issue_error(pp.root, response or '', turn, turn_state)
	issues = [err for err in (scope_err, cont_err, forbid_err, local_err, input_err, unblocked_err) if None is not err]
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	issues.extend(RefusalBannerSpecification.evaluate_blocked_report(pp.root, response or '', turn, turn_state) + policy.review3_issues(response or '', is_doc5=is_doc5, has_stage_heading=dfh_has_forbidden_stage_heading(response or '')))
	return issues
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
# @used-by :func:`dfh_blocked_report_issues()`
# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_05_arch_grounding_cli_review_workflow_consumer_roundtrip()`
def dfh_has_forbidden_stage_heading(response: str) -> bool:
	from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
	return HeadingNumberingSpecification.has_heading_title(response or '', _STAGE_HEADING_RE, max_level=3)
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
# @used-by :meth:`test_df_harness_s11_wave2d_completion_cov.DfHarnessS11Wave2dCompletionCovTests.test_blocked_report_and_workflow_sync_ops()`
def dfh_evaluate_check_workflow_errors(root_p: Path, pp: Any, role: str, response: str, requests_list: list, turn_obj: dict, value_obj: dict, del_chk: dict, *, blocked_report: bool, journal_directory: Any, factual_kb_fn, is_deliv_fn, dir_fn, response_path: Any=None) -> list[str]:
	wf_errs: list[str] = []
	if 'primary' != role:
		if blocked_report:
			from Df.Harness.Completion.BlockedReportInputSpecification import BlockedReportInputSpecification
			wf_errs.extend(filter(None, (BlockedReportInputSpecification(pp).issue(response_path),)))
	else:
		if blocked_report:
			wf_exists = pp.workflow_json.is_file()
			from agent_tools.workflow import load
			is_fin = 'complete' == load(root_p).get('stages', {}).get('finalize', {}).get('status') if wf_exists else False
			# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
			wf_errs.extend(dfh_blocked_report_issues(pp, response, workflow_exists=wf_exists, is_finalized=is_fin, response_path=response_path, turn=turn_obj, turn_state=value_obj))
		elif pp.workflow_json.is_file():
			wf_errs.extend(_standard_workflow_errors(root_p, pp, response, requests_list, turn_obj, value_obj, del_chk, factual_kb_fn=factual_kb_fn, is_deliv_fn=is_deliv_fn))
		if not blocked_report:
			wf_errs.extend(_check_text_workflow_gate(root_p, pp, value_obj, journal_directory, requests_list, response, dir_fn))
	return wf_errs
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_turn_hygiene()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_03_scoped_hygiene_partition_blocks_non_deferrable_main_and_landed_violations_with_check_prepare_parity()`
def dfh_evaluate_runner_code_hygiene(runner: Any, *, issue_first_fn, lifecycle_fn, tdd_fn) -> None:
	from Df.Harness.lib.completion_checks import dfh_call_turn_status
	from agent_tools.scope_deferral import check_runner_scope_deferral
	_run_runner_audits(runner)
	cid = runner.native.get('conversation_id') if isinstance(runner.native, dict) else runner.value.get('conversation_id')
	if_chk = dfh_call_turn_status(issue_first_fn, runner.root, runner.turn, conversation_id=cid, turn_key=runner.value.get('key'))
	lc_chk = lifecycle_fn(runner.root, runner.turn, runner.value, response=runner.response)
	tdd_chk = dfh_call_turn_status(tdd_fn, runner.root, runner.turn, conversation_id=cid, turn_key=runner.value.get('key'))
	runner.value['issue_first_check'] = if_chk
	runner.value['code_lifecycle_check'] = lc_chk
	runner.value['tdd_check'] = tdd_chk
	check_runner_scope_deferral(runner, lc_chk)
	if runner.blocked_report:
		# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		blk, dfd = BlockedReportScopeSpecification.partition_hygiene_violations(runner.root, runner.response, if_chk, lc_chk, tdd_chk)
		runner.value['blocked_hygiene_diagnostics'] = {k: v for k, v in dfd.items() if v}
		_fail_hygiene_gates(runner, {'verified': not blk['issue_first'], 'violations': blk['issue_first']}, {'verified': not blk['code_lifecycle'], 'violations': blk['code_lifecycle']}, {'verified': not blk['tdd'], 'violations': blk['tdd']})
	else:
		_fail_hygiene_gates(runner, if_chk, lc_chk, tdd_chk)
# @used-by :func:`_authorize_workflow_errors()`
# @used-by :func:`dfh_prepare_and_sync_authorized_workflow()`
# @used-by :meth:`test_df_harness_s11_wave2d_completion_cov.DfHarnessS11Wave2dCompletionCovTests.test_blocked_report_and_workflow_sync_ops()`
def dfh_pending_workflow_alignment_issues(wf_state: dict, conversation_id: str | None, wf_identifiers: set, *, response_sha: str | None=None, allow_reprepare: bool=False) -> list[str]:
	errs: list[str] = []
	reqs = wf_state.get('requests') or []
	pending = _pending_workflow_ids(wf_state, conversation_id, wf_identifiers)
	if pending and pending != wf_identifiers:
		errs.append('Align unanswered tracked requests with the exact current native turn before preparation')
	elif not pending and None is not response_sha and (not allow_reprepare) and any(((req.get('response_prepared') or {}).get('sha256') != response_sha for req in reqs if req['id'] in wf_identifiers)):
		errs.append('Tracked analysis requests already have different prepared response bytes')
	return errs
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__authorize_and_sync_workflow()`
# @used-by :meth:`test_df_harness_s11_wave2d_completion_cov.DfHarnessS11Wave2dCompletionCovTests.test_blocked_report_and_workflow_sync_ops()`
def dfh_prepare_and_sync_authorized_workflow(runner: Any, approval: dict, now_fn) -> None:
	align_errs = dfh_pending_workflow_alignment_issues(runner.wf_state, runner.native['conversation_id'], runner.wf_identifiers, response_sha=runner.sha, allow_reprepare=runner.allow_reprepare)
	if align_errs:
		runner._fail_gate('review_authorize', '; '.join(align_errs))
	runner._record_journal_entry()
	dfh_sync_authorized_workflow_requests(runner, approval, now_fn)
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__authorize_and_sync_workflow()`
# @used-by :meth:`test_df_harness_s11_wave2d_completion_cov.DfHarnessS11Wave2dCompletionCovTests.test_blocked_report_and_workflow_sync_ops()`
def dfh_record_blocked_report_entry(runner: Any) -> None:
	runner._record_journal_entry()
	runner.value['completion_kind'] = 'blocked_report'
	if isinstance(runner.value.get('prepared'), dict):
		runner.value['prepared']['completion_kind'] = 'blocked_report'
# @used-by :func:`dfh_prepare_and_sync_authorized_workflow()`
def dfh_sync_authorized_workflow_requests(runner: Any, approval: dict, now_fn) -> None:
	pending = _pending_workflow_ids(runner.wf_state, runner.native['conversation_id'], runner.wf_identifiers)
	if pending:
		if pending != runner.wf_identifiers:
			raise ValueError('Align unanswered tracked requests with the exact current native turn before preparation')
		from agent_tools.workflow import record_current_answer
		prep = runner.value['prepared']
		record_current_answer(runner.root, runner.response, journal_directory=runner.value['journal'], request_ids=runner.wf_identifiers, preauthorized=approval, recorded_steps=prep['journal_steps'], turn_token=Path(prep['group_file']).stem)
	elif any((req['response_prepared']['sha256'] != runner.sha for req in runner.wf_state['requests'] if req['id'] in runner.wf_identifiers)):
		if not runner.allow_reprepare:
			raise ValueError('Tracked analysis requests already have different prepared response bytes')
		_update_reprepared_workflow(runner, now_fn)