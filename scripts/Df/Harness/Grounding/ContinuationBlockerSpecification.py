# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
from __future__ import annotations
from pathlib import Path
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.path_resolve import dfh_project_paths
import re
class ContinuationBlockerSpecification:
	__BLOCKER_HINT_RE = re.compile(r'(?i)(?:block(?:er|ed|ing)?|error|fail(?:ed|ure)?|pause[d]?|interrupt(?:ed)?|unavailab\w*|timeout|expired|mismatch|\u0431\u043b\u043e\u043a\u0435\u0440\w*|\u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\w*|\u043e\u0448\u0438\u0431\u043a\w*|\u0441\u0431\u043e[\u0439\u0435\u0432\u044f]\w*|\u043f\u0440\u0435\u0440\u0432\u0430\u043d\w*|\u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\w*)')
	__HEADING_RE = re.compile(r'^\s{0,3}(#{1,6})\s+(.+?)\s*$')
	__ISSUE_URL_RE = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+', re.I)
	__NON_BLOCKER_SEC_RE = re.compile(r'(?i)(?:\b(?:completed?|done|closed?|landed|resolved?|archiv(?:e|ed|ing)?|histor(?:y|ical)|next(?:-|\s+)(?:steps?|conversation|actions?)|resume\s+plan|ready(?:-|\s+)to(?:-|\s+)freeze|preserved)\b|\b(?:\u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\w*|\u0437\u0430\u0432\u0435\u0440\u0448[\u0435\u0451]\u043d\w*|\u0437\u0430\u043a\u0440\u044b\u0442\w*|\u0430\u0440\u0445\u0438\u0432\w*|\u0438\u0441\u0442\u043e\u0440\u0438\w*|\u0441\u043b\u0435\u0434\u0443\u044e\u0449\w*\s+\u0448\u0430\u0433\w*|\u043f\u043b\u0430\u043d\s+\u043f\u0440\u043e\u0434\u043e\u043b\u0436\u0435\u043d\w*))')
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._forbidden_blocked_report_reason_issue()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._local_defect_blocker_issue()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__documented_blocked_family()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__continuation_blocker_urls()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_admits_documented_prior_conversation_blocker_issue_e2e()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
	def __init__(self, root: Path | str | None) -> None:
		self.__root = Path(root).resolve() if None is not root and str(root).strip() else None
	# @used-by :meth:`ContinuationBlockerSpecification.active_blocker_urls()`
	# @used-by :meth:`ContinuationBlockerSpecification.extract_from_text()`
	@staticmethod
	def __extract_urls(text: str) -> set[str]:
		return {u.strip().rstrip('/').lower() for u in ContinuationBlockerSpecification.__ISSUE_URL_RE.findall(text)}
	# @used-by :meth:`ContinuationBlockerSpecification.active_blocker_text()`
	@staticmethod
	def __heading_admits_urls(lvl: int, title: str, blocker_lvl: int | None, excluded_lvl: int | None) -> bool:
		return None is excluded_lvl and (None is not blocker_lvl or (1 == lvl and bool(ContinuationBlockerSpecification.__BLOCKER_HINT_RE.search(title))))
	# @used-by :meth:`ContinuationBlockerSpecification.active_blocker_text()`
	@staticmethod
	def __update_section(lvl: int, title: str, blocker_lvl: int | None, excluded_lvl: int | None) -> tuple[int | None, int | None]:
		b_lvl = None if None is not blocker_lvl and lvl <= blocker_lvl else blocker_lvl
		e_lvl = None if None is not excluded_lvl and lvl <= excluded_lvl else excluded_lvl
		if ContinuationBlockerSpecification.__NON_BLOCKER_SEC_RE.search(title):
			r: tuple[int | None, int | None] = (None, lvl)
		elif None is not e_lvl:
			r = (None, e_lvl)
		elif 1 == lvl:
			r = (None, None)
		elif ContinuationBlockerSpecification.__BLOCKER_HINT_RE.search(title):
			r = (lvl, None)
		else:
			r = (b_lvl, e_lvl)
		return r
	# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._forbidden_blocked_report_reason_issue()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._local_defect_blocker_issue()`
	# @used-by :meth:`ContinuationBlockerSpecification.active_blocker_urls()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__documented_blocked_family()`
	def active_blocker_prose(self) -> str:
		r = ''
		if None is not self.__root:
			cont_path = dfh_project_paths(self.__root, exact_root=True).continuation_md
			if cont_path.is_file():
				try:
					r = self.active_blocker_text(cont_path.read_text(encoding='utf-8', errors='replace'))
				except OSError:
					r = ''
		return r
	# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
	# @used-by :meth:`ContinuationBlockerSpecification.active_blocker_prose()`
	# @used-by :meth:`ContinuationBlockerSpecification.extract_from_text()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.continuation_issue()`
	@staticmethod
	def active_blocker_text(text: str) -> str:
		lines: list[str] = []
		seen_h1, blocker_lvl, excluded_lvl = (False, None, None)
		for _, line, fenced in dfh_mask_fenced_lines(text or ''):
			if fenced:
				continue
			m = ContinuationBlockerSpecification.__HEADING_RE.match(line)
			if None is not m:
				lvl, title = (len(m.group(1)), m.group(2))
				if 1 == lvl and seen_h1:
					break
				seen_h1 = seen_h1 or 1 == lvl
				blocker_lvl, excluded_lvl = ContinuationBlockerSpecification.__update_section(lvl, title, blocker_lvl, excluded_lvl)
				if ContinuationBlockerSpecification.__heading_admits_urls(lvl, title, blocker_lvl, excluded_lvl):
					lines.append(title)
			elif None is excluded_lvl and (None is not blocker_lvl or ContinuationBlockerSpecification.__BLOCKER_HINT_RE.search(line)):
				lines.append(line)
		return '\n'.join(lines)
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__continuation_blocker_urls()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_admits_documented_prior_conversation_blocker_issue_e2e()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
	def active_blocker_urls(self) -> set[str]:
		return ContinuationBlockerSpecification.__extract_urls(self.active_blocker_prose())
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocker_specification_scopes_latest_h1_and_excludes_archived_russian_and_h1_leak()`
	@staticmethod
	def extract_from_text(text: str) -> set[str]:
		return ContinuationBlockerSpecification.__extract_urls(ContinuationBlockerSpecification.active_blocker_text(text))
