# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.lib.issue_turn import dfh_active_turn_state_issues, dfh_has_tracked_children, dfh_issue_evidence_files, dfh_issue_parent_num, dfh_issue_trace_meta, dfh_load_issue_record, dfh_resolve_issue_state, dfh_workspace_repo_slugs
from Df.Harness.lib.trace import dfh_cmd_from_call, dfh_row_outputs
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
class Doc5RequirementChecker:
	# 2026-12-02 "Exclude arch-check from Doc5RequirementChecker CLI failure escalation": https://github.com/dmitry-ai/harness/issues/517
	# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	_EXCLUDED_CLI_RE: Any = None
	__EXCLUDED_SUBS = frozenset({'analysis-check', 'arch-check', 'collect', 'collect-browser', 'collect-http', 'git-read', 'issue-first-check', 'perf-profile-tests', 'rules-audit', 'run-tests', 'tdd-check', 'test-watchdog', 'xref-check'})
	__HARNESS_CLIS = frozenset({'df_github_issue.py', 'harness.py', 'upwork_project.py', 'validate_step.py'})
	# @used-by :func:`agent_tools.doc5_context.turn_requires_doc5_problem_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ContextDetector.Doc5ContextDetector.__requires_doc5()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__resolve_checker()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_05_doc5_requirement_checker_excludes_arch_check_only()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_cli_command_and_doc5_requirement_auditors()`
	# @used-by :meth:`test_doc5_arch_check_exclusion.Doc5ArchCheckExclusionTests.test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	def __init__(self, turn_context: dict | None) -> None:
		self.__turn_context = turn_context
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Doc5RequirementChecker.__has_post_failure_parent_issue()`
	@classmethod
	def __collect_created_candidates(cls, turn: dict[str, Any], turn_state: dict[str, Any] | None, root: Path | None, active_cid: str) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		seen_keys: set[tuple[str, int | None]] = set()
		for act in turn.get('issue_actions') or ():
			if isinstance(act, dict) and 'create' == str(act.get('action') or '').strip().lower() and act.get('repo'):
				repo = str(act['repo']).strip()
				num = int(act['number']) if act.get('number') else None
				seen_keys.add((repo.lower(), num))
				out.append({'from_state': False, 'number': num, 'parent_number': act.get('parent_number'), 'repo': repo, 'state': str(act.get('state') or '').strip().lower(), 'step': act.get('step')})
		if isinstance(turn_state, dict):
			cls.__collect_state_candidates(turn, turn_state, root, active_cid, seen_keys, out)
		return out
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Doc5RequirementChecker.__collect_created_candidates()`
	@staticmethod
	def __collect_state_candidates(turn: dict[str, Any], turn_state: dict[str, Any], root: Path | None, active_cid: str, seen_keys: set[tuple[str, int | None]], out: list[dict[str, Any]]) -> None:
		for item in dfh_active_turn_state_issues(turn, turn_state, root=root, active_cid=active_cid):
			acts = {str(a).strip().lower() for a in (item.get('actions') or ()) if a}
			is_create = 'create' == str(item.get('last_action') or '').strip().lower() or 'create' in acts
			if is_create and item.get('repo') and item.get('number'):
				repo, num = (str(item['repo']).strip(), int(item['number']))
				if (repo.lower(), num) not in seen_keys:
					out.append({'from_state': True, 'number': num, 'parent_number': item.get('parent_number'), 'repo': repo, 'state': str(item.get('state') or '').strip().lower(), 'step': None})
	# @used-by :meth:`Doc5RequirementChecker.failure_anchor()`
	# @used-by :meth:`Doc5RequirementChecker.is_required()`
	@classmethod
	def __earliest_cli_failure_step(cls, turn: dict[str, Any], native: dict[str, Any] | None) -> int | None:
		from agent_tools.hook_crash_audit import _load_turn_rows
		rows = _load_turn_rows(native, turn)
		bg_steps: dict[str, int] = {}
		hits: list[int] = []
		for pos, row in enumerate(rows):
			calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)]
			if calls:
				step_idx = row['step_index'] if isinstance(row.get('step_index'), int) else pos
				outs = dfh_row_outputs(rows, pos)
				joined = '\n'.join(outs)
				for idx, call in enumerate(calls):
					cls.__inspect_call_failure(call, outs[idx] if idx < len(outs) else joined, step_idx, bg_steps, hits)
		cls.__record_bg_cli_failures(rows, bg_steps, hits)
		return min(hits) if hits else None
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Doc5RequirementChecker.__state_failure_anchor()`
	@staticmethod
	def __failed_state_records(turn_state: dict[str, Any]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		rc = turn_state.get('readiness_check')
		if isinstance(rc, dict) and False is rc.get('verified'):
			out.append(rc)
		af = turn_state.get('admission_failure')
		if isinstance(af, dict):
			out.append(af)
		return out
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Doc5RequirementChecker.is_required()`
	@classmethod
	def __has_post_failure_parent_issue(cls, turn: dict[str, Any], fail_step: int, local_repos: set[str] | None=None, *, root: Path | None=None, turn_state: dict[str, Any] | None=None, active_cid: str='') -> bool:
		r = False
		for cand in cls.__collect_created_candidates(turn, turn_state, root, active_cid):
			if None is not cand['parent_number']:
				continue
			repo, num = (cand['repo'], cand['number'])
			if local_repos and repo.lower() not in local_repos:
				continue
			if cls.__is_eligible_post_failure_parent(root, repo, num, cand, fail_step, turn, turn_state, active_cid):
				r = True
				break
		return r
	# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :meth:`Doc5RequirementChecker.__earliest_cli_failure_step()`
	@classmethod
	def __inspect_call_failure(cls, call: dict[str, Any], matched: str, step_idx: int, bg_steps: dict[str, int], hits: list[int]) -> None:
		from agent_tools.tdd_gate import parse_command_outcome
		cmd = dfh_cmd_from_call(call)
		if cmd and cls.__is_harness_cli_cmd(cmd) and (None is cls.match_excluded_cli(cmd)):
			out_info = parse_command_outcome(matched)
			if out_info.get('background_task_id'):
				bg_steps[str(out_info['background_task_id'])] = step_idx
			elif cls.is_failed_cli_output(matched):
				hits.append(step_idx)
	# @used-by :meth:`Doc5RequirementChecker.__inspect_call_failure()`
	@classmethod
	def __is_harness_cli_cmd(cls, cmd: str) -> bool:
		r = False
		for inv in CommandParser.parse_all(cmd):
			tgt = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
			if Path(str(tgt or '').replace('\\', '/')).name.lower() in cls.__HARNESS_CLIS:
				r = True
				break
		return r
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Doc5RequirementChecker.__has_post_failure_parent_issue()`
	@classmethod
	def __is_eligible_post_failure_parent(cls, root: Path | None, repo: str, num: int | None, cand: dict[str, Any], fail_step: int, turn: dict[str, Any], turn_state: dict[str, Any] | None, active_cid: str) -> bool:
		iss_obj = dfh_load_issue_record(dfh_issue_evidence_files(root, repo, num))
		issue_cid, trace_step = dfh_issue_trace_meta(iss_obj)
		if cls.__is_foreign_cid(active_cid, issue_cid):
			r = False
		else:
			eff_state = dfh_resolve_issue_state(root, repo, num, iss_obj, cand['state'])
			act_step = cand['step'] if int is type(cand['step']) else trace_step
			step_ok = (act_step >= fail_step) if int is type(act_step) else (not cand['from_state'])
			r = step_ok and 'closed' != eff_state and None is dfh_issue_parent_num(iss_obj, repo, num) and (not dfh_has_tracked_children(root, repo, num, turn, turn_state, active_cid=active_cid))
		return r
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Doc5RequirementChecker.__is_eligible_post_failure_parent()`
	@staticmethod
	def __is_foreign_cid(active_cid: str, issue_cid: str) -> bool:
		return bool(active_cid and issue_cid and issue_cid.lower() != active_cid.lower())
	# @used-by :meth:`Doc5RequirementChecker.__earliest_cli_failure_step()`
	@classmethod
	def __record_bg_cli_failures(cls, rows: list[dict[str, Any]], bg_steps: dict[str, int], hits: list[int]) -> None:
		from agent_tools.tdd_gate import _BG_TASK_FINISHED_RE
		for row in rows:
			if row.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'GENERIC') and row.get('content'):
				m_fin = _BG_TASK_FINISHED_RE.search(str(row.get('content')))
				if None is not m_fin and m_fin.group(1).strip() in bg_steps and cls.is_failed_cli_output(m_fin.group(2)):
					hits.append(bg_steps[m_fin.group(1).strip()])
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Doc5RequirementChecker.failure_anchor()`
	@classmethod
	def __state_failure_anchor(cls, turn_state: dict[str, Any]) -> tuple[int | None, Any]:
		from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
		steps, stamps = ([], [])
		for rec in cls.__failed_state_records(turn_state):
			for key in ('step', 'tool_step'):
				if int is type(rec.get(key)):
					steps.append(rec[key])
			dt = TimestampFormatter.parse_timestamp(rec.get('checked_at'))
			if None is not dt:
				stamps.append(dt)
		return (min(steps) if steps else None, min(stamps) if stamps else None)
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_omitted_created_issues()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_remaining_consumer_helpers_and_trace_tracking()`
	@classmethod
	def failure_anchor(cls, turn: dict[str, Any] | None, native: dict[str, Any] | None, *, turn_state: dict[str, Any] | None=None) -> tuple[int | None, Any]:
		fail_step = cls.__earliest_cli_failure_step(turn, native) if isinstance(turn, dict) and isinstance(native, dict) else None
		fail_ts = None
		if None is fail_step and None is native and isinstance(turn_state, dict):
			fail_step, fail_ts = cls.__state_failure_anchor(turn_state)
		return (fail_step, fail_ts)
	# @used-by :func:`agent_tools.doc5_context._is_failed_cli_output()`
	# @used-by :meth:`Doc5RequirementChecker.__inspect_call_failure()`
	# @used-by :meth:`Doc5RequirementChecker.__record_bg_cli_failures()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_cli_command_and_doc5_requirement_auditors()`
	@staticmethod
	def is_failed_cli_output(text: str) -> bool:
		from agent_tools.cli_output_json import top_level_json_has_failure
		from agent_tools.tdd_gate import parse_command_outcome
		out = parse_command_outcome(text)
		rc = out.get('exit_code')
		if None is not rc:
			r = (0 != rc) or top_level_json_has_failure(text)
		else:
			low = (text or '').lower()
			r = ('fail' == out.get('status')) or top_level_json_has_failure(text) or ('valueerror:' in low) or ('traceback (most recent call last)' in low)
		return r
	# @used-by :func:`agent_tools.doc5_context.turn_requires_doc5_problem_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ContextDetector.Doc5ContextDetector.__requires_doc5()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__resolve_checker()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_05_doc5_requirement_checker_excludes_arch_check_only()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_cli_command_and_doc5_requirement_auditors()`
	# @used-by :meth:`test_doc5_arch_check_exclusion.Doc5ArchCheckExclusionTests.test_arch_check_excluded_while_answer_check_and_prepare_stay_tracked()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_doc5_requirement_checker_answer_check_prepare_failures_and_corpus_invariants()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	def is_required(self) -> bool:
		r = False
		if isinstance(self.__turn_context, dict):
			if self.__turn_context.get('bug_report_signal'):
				r = True
			else:
				turn, native, tstate = (self.__turn_context.get('turn'), self.__turn_context.get('native'), self.__turn_context.get('turn_state'))
				if isinstance(turn, dict) and 'standalone' != turn.get('turn_id'):
					fail_step = self.__earliest_cli_failure_step(turn, native)
					if None is not fail_step:
						raw_rt = self.__turn_context.get('root')
						rt_p = Path(raw_rt).resolve() if None is not raw_rt and str(raw_rt).strip() else None
						active_cid = str((tstate.get('conversation_id') if isinstance(tstate, dict) else '') or (native.get('conversation_id') if isinstance(native, dict) else '') or '').strip()
						r = self.__has_post_failure_parent_issue(turn, fail_step, dfh_workspace_repo_slugs(raw_rt), root=rt_p, turn_state=tstate, active_cid=active_cid)
		return r
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__is_real_cmd_failure()`
	# @used-by :meth:`Doc5RequirementChecker.__inspect_call_failure()`
	# @used-by :mod:`Df.Harness.Grounding.Doc5RequirementChecker`
	@classmethod
	def match_excluded_cli(cls, cmd: str) -> str | None:
		r: str | None = None
		for inv in CommandParser.parse_all(str(cmd or '')):
			hit = CommandParser.classify_harness_tool(inv.raw_segment)
			mod = inv.python_target.lower() if inv.is_python and 'module' == inv.python_target_kind else ''
			if mod in ('pytest', 'unittest') or inv.executable in ('pytest', 'unittest'):
				r = mod or inv.executable
				break
			if None is not hit and hit[1] in cls.__EXCLUDED_SUBS:
				r = hit[1]
				break
			if inv.executable in cls.__EXCLUDED_SUBS:
				r = inv.executable
				break
		return r
Doc5RequirementChecker._EXCLUDED_CLI_RE = SimpleNamespace(search=Doc5RequirementChecker.match_excluded_cli)
