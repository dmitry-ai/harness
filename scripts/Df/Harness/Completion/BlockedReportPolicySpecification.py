# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
import re
class BlockedReportPolicySpecification:
	AGAINST_ARG_RE = re.compile(r'(?i)(?:\u0434\u043e\u0432\u043e\u0434\u044b\s+\u043f\u0440\u043e\u0442\u0438\u0432|arguments?\s+against)\b')
	BLOCKER_HINT_RE = re.compile(r'(?i)(?:block(?:er|ed|ing)?|error|fail(?:ed|ure)?|pause[d]?|interrupt(?:ed)?|unavailab\w*|timeout|expired|mismatch|\u0431\u043b\u043e\u043a\u0435\u0440\w*|\u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\w*|\u043e\u0448\u0438\u0431\u043a\w*|\u0441\u0431\u043e[\u0439\u0435\u0432\u044f]\w*|\u043f\u0440\u0435\u0440\u0432\u0430\u043d\w*|\u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\w*)')
	CLIENT_HM_CLAIM_RE = re.compile(r'\b(?:H|M)-(?:SITE|IDENTITY|CONCERN|MISC|CAUSE|METHOD|CLIENT|RF)-[A-Za-z0-9-]*\b', re.I)
	CLIENT_HYP_HEADING_RE = re.compile(r'(?i)^(?:\u0433\u0438\u043f\u043e\u0442\u0435\u0437\u0430|hypothesis|\u0432\u0430\u0440\u0438\u0430\u043d\u0442|\u043c\u0435\u0442\u043e\u0434|method)\s+\d+\b')
	EXPERT_PROB_RE = re.compile(r'(?i)(?:\u044d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\w*\s+(?:\u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\w*|\u0432\u0435\u0440\u043e\u044f\u0442\u043d\w*|\u043e\u0446\u0435\u043d\u043a\w*|\u0443\u0432\u0435\u0440\u0435\u043d\u043d\w*)|expert\s+(?:plausibility|probability|score|confidence))[^\n]{0,80}\b\d{1,3}%')
	FOR_ARG_RE = re.compile(r'(?i)(?:\u0434\u043e\u0432\u043e\u0434\u044b\s+\u0437\u0430|arguments?\s+for)\b')
	HM_CLAIM_RE = re.compile(r'\b(?:H|M)-(?:[A-Za-z0-9]+-)*\d+\b')
	# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
	__ACTIVITY_ACTIONS = frozenset({'adopt_requests', 'complete_stage', 'reply_prepared', 'resume'})
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	__JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
	__STALE_TOLERANCE_SEC = 2.0
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._continuation_blocker_issue()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	def __init__(self, pp: Any) -> None:
		self.__pp = pp
	# @used-by :meth:`BlockedReportPolicySpecification.continuation_issue()`
	def __latest_adopt_epoch(self) -> float | None:
		epochs = [ts for ev in self.__workflow_events() if None is not (ts := self.__event_epoch(ev))]
		return max(epochs) if epochs else None
	# @used-by :meth:`BlockedReportPolicySpecification.__latest_adopt_epoch()`
	def __workflow_events(self) -> list[Any]:
		r: list[Any] = []
		wf_path = getattr(self.__pp, 'workflow_json', None)
		if isinstance(wf_path, Path) and wf_path.is_file():
			try:
				parsed = json.loads(wf_path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				parsed = None
			if isinstance(parsed, dict) and isinstance(parsed.get('events'), list):
				r = parsed['events']
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedReportPolicySpecification.scope_issue()`
	def code_workspace_blocked_issue(self, response: str) -> str | None:
		from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
		if not ProblemIssueSpecification.has_github_repo(self.__pp.root):
			r: str | None = 'FILE-3 / REVIEW-3 blocked-report: --blocked-report applies only to pre-finalize tracked workflow projects or tracked GitHub code workspaces'
		else:
			issue_urls = self.__extract_doc5_issue_urls(response)
			if None is issue_urls:
				r = 'FILE-3 / REVIEW-3 blocked-report: non-workflow code workspaces require a valid hierarchical 4-track DOC-5 blocker report (## 0..## 4)'
			elif not self.__has_local_open_parent_issue(self.__pp, issue_urls):
				r = 'FILE-3 / REVIEW-3 blocked-report: non-workflow code workspaces require at least one open unparented parent GitHub issue saved in local Evidence/GitHub'
			else:
				r = None
		return r
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._continuation_blocker_issue()`
	def continuation_issue(self, *, workflow_exists: bool) -> str | None:
		cont_path = Path(self.__pp.continuation_md)
		if not cont_path.is_file():
			r: str | None = 'FILE-3 / REVIEW-3 blocked-report: save the active blocker and next step in \ua616/data/continuation.md before calling answer-prepare --blocked-report'
		else:
			from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
			try:
				raw = cont_path.read_text(encoding='utf-8', errors='replace')
			except OSError:
				raw = ''
			active = ContinuationBlockerSpecification.active_blocker_text(raw).strip()
			if 20 > len(active) or (not self.BLOCKER_HINT_RE.search(active)):
				r = 'FILE-3 / REVIEW-3 blocked-report: \ua616/data/continuation.md must explicitly document an active (non-archived) blocker before calling answer-prepare --blocked-report'
			else:
				adopt_ep = self.__latest_adopt_epoch() if workflow_exists else None
				r = 'FILE-3 / REVIEW-3 blocked-report: \ua616/data/continuation.md is stale (older than latest workflow event); refresh the active blocker before calling answer-prepare --blocked-report' if None is not adopt_ep and (cont_path.stat().st_mtime + self.__STALE_TOLERANCE_SEC) < adopt_ep else None
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	def forbidden_reason_issue(self, response: str, forbidden_re: re.Pattern[str]) -> str | None:
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
		resp_prose = self.__strip_fenced(response)
		cont_prose = ContinuationBlockerSpecification(self.__pp.root).active_blocker_prose()
		conv_err = BlockedReportScopeSpecification.forbidden_convergence_reason_issue(resp_prose, cont_prose)
		piv_err = BlockedReportScopeSpecification.pivot_escalation_issue(self.__pp.root, resp_prose, cont_prose, response=response)
		if None is not conv_err:
			r: str | None = conv_err
		elif None is not piv_err:
			r = piv_err
		else:
			hit = forbidden_re.search(resp_prose) or forbidden_re.search(cont_prose)
			r = None if None is hit else 'FILE-3 / ARCH-2 blocked-report: --blocked-report is prohibited for CONTEXT_ROTATION_REQUIRED, context compaction, or step/compaction budget limits; resolve autonomously inside the active turn (recover-checkpoint, Red-First test, subtask split, or self subagent delegation)'
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	def local_defect_issue(self, response: str) -> str | None:
		from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
		from Df.Harness.Grounding.LocalHarnessDefectBlockerSpecification import LocalHarnessDefectBlockerSpecification
		return LocalHarnessDefectBlockerSpecification.issue(self.__strip_fenced(response) + '\n' + ContinuationBlockerSpecification(self.__pp.root).active_blocker_prose())
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	def scope_issue(self, response: str, *, workflow_exists: bool, is_finalized: bool, is_doc5: bool) -> str | None:
		if is_finalized:
			r: str | None = 'FILE-3 / REVIEW-3 blocked-report: --blocked-report applies only to pre-finalize tracked workflow projects'
		elif workflow_exists:
			r = self.workflow_scope_issue(is_doc5=is_doc5)
		else:
			r = self.code_workspace_blocked_issue(response)
		return r
	# @used-by :meth:`BlockedReportPolicySpecification.__latest_adopt_epoch()`
	@classmethod
	def __event_epoch(cls, ev: Any) -> float | None:
		r: float | None = None
		if isinstance(ev, dict) and ev.get('action') in cls.__ACTIVITY_ACTIONS:
			from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
			dt = TimestampFormatter.parse_timestamp(ev.get('time') or ev.get('at'))
			r = None if None is dt else dt.timestamp()
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedReportPolicySpecification.code_workspace_blocked_issue()`
	@classmethod
	def __extract_doc5_issue_urls(cls, response: str) -> list[str] | None:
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
			r = [u for b in full_blocks for u in cls.__section_issue_urls(b['sections'][0][1])]
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedReportPolicySpecification.code_workspace_blocked_issue()`
	@staticmethod
	def __has_local_open_parent_issue(pp: Any, issue_urls: list[str]) -> bool:
		from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
		r = False
		for raw_url in issue_urls:
			parsed = ProblemIssueSpecification.parse_issue_url(raw_url)
			if None is not parsed and ProblemIssueSpecification.is_valid_open_parent_issue(pp.root, parsed[0], int(parsed[1]), include_global=False):
				r = True
				break
		return r
	# @used-by :meth:`BlockedReportPolicySpecification.review3_issues()`
	@classmethod
	def __non_problem_slice(cls, response: str) -> str:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		text = response or ''
		roots = HeadingTreeParser(text).parse()
		if not roots:
			r = text
		else:
			prob_ids = cls.__problem_root_ids(roots)
			lines = text.splitlines()
			kept: list[str] = lines[:max(0, roots[0].line_no - 1)]
			for idx, node in enumerate(roots):
				end = roots[idx + 1].line_no - 1 if idx + 1 < len(roots) else len(lines)
				if id(node) not in prob_ids:
					kept.extend(lines[max(0, node.line_no - 1):end])
			r = '\n'.join(kept)
		return r
	# @used-by :meth:`BlockedReportPolicySpecification.__non_problem_slice()`
	@staticmethod
	def __problem_root_ids(roots: list[Any]) -> set[int]:
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
		from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
		if MixedTurnProblemSchema.has_mixed_sections(roots):
			r = {id(n) for n in roots if 1 == n.level and 2 == HeadingNumberingSpecification.classify_part_heading(n.title)}
		else:
			nmap = StandaloneProblemSchema(roots).extract_node_map()['block_by_node']
			r = {id(n) for n in roots if id(n) in nmap and {0, 1, 2, 3, 4} <= set(nmap[id(n)]['sections'])}
		return r
	# 2026-12-28
	# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
	# https://github.com/dmitry-ai/harness/issues/1165
	# @used-by :meth:`BlockedReportPolicySpecification.__extract_doc5_issue_urls()`
	@classmethod
	def __section_issue_urls(cls, body: str) -> list[str]:
		from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls
		m = cls.__JSON_FENCE_RE.search(body or '')
		r: list[str] = []
		if None is not m:
			try:
				obj = json.loads(m.group(1))
			except ValueError:
				obj = None
			r = dfh_extract_metadata_issue_urls(obj if isinstance(obj, dict) else None)
		return r
	# @used-by :meth:`BlockedReportPolicySpecification.forbidden_reason_issue()`
	# @used-by :meth:`BlockedReportPolicySpecification.local_defect_issue()`
	# @used-by :meth:`BlockedReportPolicySpecification.review3_issues()`
	@staticmethod
	def __strip_fenced(text: str) -> str:
		from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
		return '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(text or '') if not fenced))
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_blocked_report_issues()`
	@classmethod
	def review3_issues(cls, response: str, *, is_doc5: bool, has_stage_heading: bool) -> list[str]:
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		issues: list[str] = []
		full_prose = cls.__strip_fenced(response)
		non_prob_raw = cls.__non_problem_slice(response) if is_doc5 else (response or '')
		non_prob_prose = cls.__strip_fenced(non_prob_raw)
		if cls.CLIENT_HM_CLAIM_RE.search(full_prose) or cls.HM_CLAIM_RE.search(non_prob_prose):
			issues.append('REVIEW-3 blocked-report: analytical H-*/M-* claims are prohibited in --blocked-report; complete A.A review authorization instead')
		if has_stage_heading:
			issues.append('REVIEW-3 blocked-report: five-stage analysis sections are prohibited in --blocked-report; complete A.A review authorization instead')
		has_hyp_heading = HeadingNumberingSpecification.has_heading_title(non_prob_raw, cls.CLIENT_HYP_HEADING_RE, max_level=4)
		has_arg_balance = bool(cls.FOR_ARG_RE.search(non_prob_prose)) and bool(cls.AGAINST_ARG_RE.search(non_prob_prose))
		if has_hyp_heading or has_arg_balance or cls.EXPERT_PROB_RE.search(non_prob_prose):
			issues.append('REVIEW-3 blocked-report: unreviewed client hypothesis, argument-balance, or expert probability blocks are prohibited outside # II in --blocked-report; complete A.A review authorization instead')
		return issues
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._attach_blocked_adoption_diag()`
	@staticmethod
	def workflow_adoption_diagnostics(wf_state: dict | None, current_request_ids: set[str]) -> dict[str, list[str]]:
		reqs = (wf_state.get('requests') or ()) if isinstance(wf_state, dict) else ()
		adopted = {str(req.get('id')) for req in reqs if isinstance(req, dict) and req.get('id')}
		orphaned = sorted({str(req['id']) for req in reqs if isinstance(req, dict) and req.get('id') and (not req.get('response_prepared')) and req['id'] not in current_request_ids})
		unadopted = sorted((str(rid) for rid in current_request_ids if rid not in adopted))
		return {'orphaned_unprepared_request_ids': orphaned, 'unadopted_current_request_ids': unadopted}
	# @used-by :meth:`BlockedReportPolicySpecification.scope_issue()`
	@staticmethod
	def workflow_scope_issue(*, is_doc5: bool) -> str | None:
		return None if is_doc5 else 'FILE-3 / REVIEW-3 / DOC-5 blocked-report: pre-finalize tracked workflow projects require a structured DOC-5 blocker report (standalone 4-track ## 0..## 4 or mixed # II. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b)'