# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Grounding.HeadingNode import HeadingNode
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import re
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
_CLOSING_HASH_RE = re.compile(r'[ \t]+#+[ \t]*$')
_HEADING_RE = re.compile(r'^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$')
# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__extract_recommended()`
# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate()`
# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__is_problem_response()`
# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__collect_candidates()`
# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.audit()`
class HeadingTreeParser:
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__active_proposal_text()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.extract_units()`
	# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__detect_topology()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__init__()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__extract_doc5_issue_urls()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__non_problem_slice()`
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.__validate_unfinished_section()`
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.validate_terminal_escalation_response()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__desc_line_set()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__is_problem_response()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingEvaluator.HeadingNumberingEvaluator.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingSpecification.HeadingNumberingSpecification.has_heading_title()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.has_problem_sections()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemTrackAuditor.ProblemTrackAuditor.extract_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__parse_standalone()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__resolve_method_bodies()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.resolve()`
	# @used-by :meth:`Df.Harness.Policy.JournalReferenceAttachmentReader.JournalReferenceAttachmentReader.__extract_section()`
	def __init__(self, text: str) -> None:
		self.__text = text or ''
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingSpecification.HeadingNumberingSpecification.has_heading_title()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__parse_standalone()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.resolve()`
	# @used-by :meth:`Df.Harness.Policy.JournalReferenceAttachmentReader.JournalReferenceAttachmentReader.__extract_section()`
	@staticmethod
	def iter_all(roots: list[HeadingNode]) -> list[HeadingNode]:
		out: list[HeadingNode] = []
		for node in roots:
			out.append(node)
			out.extend(node.iter_descendants())
		return out
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__active_proposal_text()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.extract_units()`
	# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__detect_topology()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__init__()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__extract_doc5_issue_urls()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__non_problem_slice()`
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.__validate_unfinished_section()`
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.validate_terminal_escalation_response()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__desc_line_set()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__is_problem_response()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingEvaluator.HeadingNumberingEvaluator.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingSpecification.HeadingNumberingSpecification.has_heading_title()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.has_problem_sections()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemTrackAuditor.ProblemTrackAuditor.extract_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__parse_standalone()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__resolve_method_bodies()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.resolve()`
	# @used-by :meth:`Df.Harness.Policy.JournalReferenceAttachmentReader.JournalReferenceAttachmentReader.__extract_section()`
	# @used-by tests/21–40/25.py::T25::t3
	def parse(self) -> list[HeadingNode]:
		roots: list[HeadingNode] = []
		stack: list[HeadingNode] = []
		for line_no, raw, fenced in dfh_mask_fenced_lines(self.__text):
			# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
			m = None if fenced else _HEADING_RE.match(raw)
			if None is not m:
				body_title = _CLOSING_HASH_RE.sub('', (m.group(2) or '').strip()).strip()
				if body_title and not re.fullmatch(r'#+', body_title):
					node = HeadingNode(len(m.group(1)), body_title, raw, line_no)
					while stack and stack[-1].level >= node.level:
						stack.pop()
					(stack[-1].children if stack else roots).append(node)
					stack.append(node)
			elif stack:
				stack[-1].body_lines.append(raw)
		return roots
