# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
from Df.Harness.Grounding.HeadingNode import HeadingNode
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
import re
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
_SLOT_LABELS = {1: 'Metadata (Метаданные)', 2: 'Description (Описание)', 3: 'Causes (Причины)', 4: 'Culprit (Виновник)', 5: 'Solutions (Способы устранения)', 6: 'Recommended Plan (Рекомендуемый план устранения)'}
_SLOT_PATTERNS = (
	(1, re.compile(r'(?i)(?:\u043c\u0435\u0442\u0430-?\u0434\u0430\u043d\u043d|metadata)')),
	(2, re.compile(r'(?i)(?:\u043e\u043f\u0438\u0441\u0430\u043d|description|\u0441\u0438\u043c\u043f\u0442\u043e\u043c|symptom)')),
	(3, re.compile(r'(?i)(?:\u043f\u0440\u0438\u0447\u0438\u043d|root\s+cause|\bcauses?\b)')),
	(4, re.compile(r'(?i)(?:\u0432\u0438\u043d\u043e\u0432\u043d\u0438\u043a|culprit|\u043f\u0440\u043e\u0438\u0441\u0445\u043e\u0436\u0434\u0435\u043d|provenance)')),
	(6, re.compile(r'(?i)(?:\u043f\u043b\u0430\u043d|\bplan\b)')),
	(5, re.compile(r'(?i)(?:\u0441\u043f\u043e\u0441\u043e\u0431|\u043c\u0435\u0442\u043e\u0434|\u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d|solution|remediation)')),
)
# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate()`
# @used-by :meth:`Df.Harness.Grounding.Doc5ContextDetector.Doc5ContextDetector.detect()`
class MixedTurnProblemSchema:
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__doc5_solution_blocks()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__build_doc5_context()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__extract_mode_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__desc_line_set()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__dispatch_mode()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__resolve_method_bodies()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__extract_mixed_blocks()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	def __init__(self, roots: list[HeadingNode], *, allow_triage_only: bool=False) -> None:
		self.__roots = roots
		self.__allow_triage_only = bool(allow_triage_only)
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :meth:`MixedTurnProblemSchema.extract()`
	def __append_top_companions(self, blocks: list[dict], errs: list[str]) -> None:
		for node in self.__roots:
			if 1 == node.level and None is not CommandHygieneAuditSpecification.classify_companion_track(node.title):
				comp = CommandHygieneAuditSpecification.extract_companion_block(node, is_mixed=True)
				if None is not comp:
					blocks.append(comp)
				else:
					errs.append(f'DOC-5 / df-analysis: Companion section "# {node.title}" must use one-line verified_clean closure when clean or full problem subsections under "# \U0001d678\U0001d678. Новые проблемы"')
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`MixedTurnProblemSchema.__collect_problem_slots()`
	# @used-by :meth:`MixedTurnProblemSchema.__index_problem_node()`
	@staticmethod
	def __classify_slot(title: str, parent_nums: tuple[int, ...] | None=None) -> int | None:
		tok = HeadingNumberingSpecification.parse_heading_token(title)
		r: int | None = None
		if None is not tok and 'arabic' == tok['family']:
			nums = tok['nums']
			if len(nums) in (2, 3) and 1 <= nums[-1] <= 6 and (None is parent_nums or nums[:-1] == parent_nums):
				r = nums[-1]
		if None is r:
			r = next((slot for slot, pat in _SLOT_PATTERNS if pat.search(title)), None)
		return r
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`MixedTurnProblemSchema.__extract_problem()`
	@classmethod
	def __collect_problem_slots(cls, idx: int, pnode: HeadingNode, errs: list[str]) -> tuple[dict[int, tuple[str, str]], HeadingNode | None]:
		ptok = HeadingNumberingSpecification.parse_heading_token(pnode.title)
		pnums = ptok['nums'] if None is not ptok and 'arabic' == ptok['family'] else None
		slots: dict[int, tuple[str, str]] = {}
		desc_node: HeadingNode | None = None
		for sub in pnode.children:
			if 3 != sub.level:
				errs.append(f'[Problem #{idx}] DOC-5 / df-analysis: Subsection "{sub.title}" must use level-3 heading (### {idx}.1..### {idx}.6), found H{sub.level}')
				continue
			slot = cls.__classify_slot(sub.title, parent_nums=pnums)
			if None is not slot and slot not in slots:
				slots[slot] = (sub.title, sub.full_body)
				if 2 == slot:
					desc_node = sub
		return (slots, desc_node)
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :meth:`MixedTurnProblemSchema.__index_problem_node()`
	# @used-by :meth:`MixedTurnProblemSchema.extract()`
	def __extract_problem(self, idx: int, pnode: HeadingNode, errs: list[str], method_bodies: list[str], *, check_fatigue: bool=True) -> dict:
		comp = CommandHygieneAuditSpecification.extract_companion_block(pnode, is_mixed=True, index=idx)
		if None is not comp:
			r = comp
		else:
			slots, desc_node = self.__collect_problem_slots(idx, pnode, errs)
			req_slots, is_triage = self.__required_slots(idx, pnode, slots, errs, check_fatigue=check_fatigue)
			for req in req_slots:
				if req not in slots:
					errs.append(f'[Problem #{idx}] DOC-5 / df-analysis: Mixed-turn problem "{pnode.title}" is missing required subsection ### {idx}.{req}. {_SLOT_LABELS[req]}')
			self.__check_narrative_slots(idx, slots, errs)
			if 5 in slots:
				method_bodies.append(slots[5][1])
			sections = {dst: slots[src] for src, dst in ((1, 0), (2, 1), (3, 2), (5, 4)) if src in slots}
			r = {'index': idx, 'header': pnode.title, 'sections': sections, 'slots': slots, 'desc_node': desc_node, 'is_mixed': True, 'is_triage_only': is_triage}
		return r
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`MixedTurnProblemSchema.__required_slots()`
	@staticmethod
	def __has_solution_descendant(pnode: HeadingNode) -> bool:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		return TriageIssuePolicy.has_solution_or_plan_body(pnode.full_body)
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`MixedTurnProblemSchema.extract_node_map()`
	def __index_problem_node(self, idx: int, pnode: HeadingNode, errs: list[str], state: dict) -> None:
		blk = self.__extract_problem(idx, pnode, errs, [], check_fatigue=False)
		state['containers'].add(id(pnode))
		if blk.get('is_triage_only'):
			state['triage_nodes'].add(id(pnode))
		state['block_by_node'][id(pnode)] = blk
		for desc in pnode.iter_descendants():
			state['block_by_node'][id(desc)] = blk
		ptok = HeadingNumberingSpecification.parse_heading_token(pnode.title)
		pnums = ptok['nums'] if None is not ptok and 'arabic' == ptok['family'] else None
		for sub in pnode.children:
			if 3 == sub.level and 5 == self.__classify_slot(sub.title, parent_nums=pnums):
				state['containers'].add(id(sub))
				state['sol_containers'].add(id(sub))
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`MixedTurnProblemSchema.__required_slots()`
	@staticmethod
	def __is_triage_declared(slots: dict[int, tuple[str, str]]) -> bool:
		r = False
		if 1 in slots and 'triage_only' in slots[1][1].lower():
			from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
			r = TriageIssuePolicy.is_triage_only_text(slots[1][1])
		return r
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`MixedTurnProblemSchema.__extract_problem()`
	def __required_slots(self, idx: int, pnode: HeadingNode, slots: dict[int, tuple[str, str]], errs: list[str], *, check_fatigue: bool=True) -> tuple[range, bool]:
		if not self.__is_triage_declared(slots):
			r = (range(1, 7), False)
		elif check_fatigue and (not self.__allow_triage_only):
			errs.append(f'[Problem #{idx}] DOC-5 / TRIAGE_ONLY_NOT_FATIGUED: Mixed-turn problem "{pnode.title}" declares "Mode": "triage_only", which is permitted only on fatigued or compacted turns (compaction occurred or tool_step_count >= 80)')
			r = (range(1, 7), False)
		elif 5 in slots or 6 in slots or self.__has_solution_descendant(pnode):
			errs.append(f'[Problem #{idx}] DOC-5 / TRIAGE_ONLY_CONFLICT: Mixed-turn problem "{pnode.title}" declares "Mode": "triage_only" but also contains solution, architecture, or plan subsections; remove Mode or omit solution/plan content')
			r = (range(1, 7), False)
		else:
			r = (range(1, 5), True)
		return r
	# @used-by :meth:`MixedTurnProblemSchema.__extract_problem()`
	@staticmethod
	def __check_narrative_slots(idx: int, slots: dict[int, tuple[str, str]], errs: list[str]) -> None:
		if 4 in slots and 15 > len(slots[4][1].strip()):
			errs.append(f'[Problem #{idx}] DOC-5 / df-analysis: Subsection ### {idx}.4 (Culprit) must document culprit provenance, test escape, and Journal integrity')
		if 6 in slots and 15 > len(slots[6][1].strip()):
			errs.append(f'[Problem #{idx}] DOC-5 / df-analysis: Subsection ### {idx}.6 (Recommended Plan) must provide a concrete remediation plan')
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`MixedTurnProblemSchema.extract()`
	# @used-by :meth:`MixedTurnProblemSchema.extract_node_map()`
	def __check_top_h1(self, errs: list[str]) -> list[HeadingNode]:
		part2_nodes: list[HeadingNode] = []
		for node in self.__roots:
			if 1 != node.level:
				continue
			part = HeadingNumberingSpecification.classify_part_heading(node.title)
			if 2 == part:
				part2_nodes.append(node)
			elif 1 != part and None is CommandHygieneAuditSpecification.classify_companion_track(node.title):
				errs.append(f'DOC-5 / df-analysis: Extra top-level H1 heading "# {node.title}" is forbidden in mixed-turn reports; keep only "# \U0001d678. Что сделано" and "# \U0001d678\U0001d678. Новые проблемы" at level 1')
		if 1 < len(part2_nodes):
			errs.append('DOC-5 / df-analysis: Mixed-turn report must contain only one "# \U0001d678\U0001d678. Новые проблемы" top-level section')
		return part2_nodes
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__build_doc5_context()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__extract_mixed_blocks()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	def extract_node_map(self) -> dict:
		state = {'block_by_node': {}, 'containers': set(), 'sol_containers': set(), 'triage_nodes': set()}
		errs: list[str] = []
		p2_nodes = self.__check_top_h1(errs)
		if p2_nodes:
			state['containers'].add(id(p2_nodes[0]))
			for idx, pnode in enumerate((ch for ch in p2_nodes[0].children if 2 == ch.level), 1):
				self.__index_problem_node(idx, pnode, errs, state)
		return state
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__doc5_solution_blocks()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__build_doc5_context()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__problem_root_ids()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__desc_line_set()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ContextDetector.Doc5ContextDetector.detect()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__is_problem_response()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.has_problem_sections()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__extract_blocks()`
	@staticmethod
	def has_mixed_sections(roots: list[HeadingNode]) -> bool:
		return any((1 == n.level and 2 == HeadingNumberingSpecification.classify_part_heading(n.title) for n in roots))
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__doc5_solution_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__extract_mode_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__desc_line_set()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__dispatch_mode()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__resolve_method_bodies()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	def extract(self) -> dict:
		errs: list[str] = []
		blocks: list[dict] = []
		method_bodies: list[str] = []
		p2_nodes = self.__check_top_h1(errs)
		if p2_nodes:
			p_nodes = [ch for ch in p2_nodes[0].children if 2 == ch.level]
			for bad in [ch for ch in p2_nodes[0].children if 2 != ch.level]:
				errs.append(f'DOC-5 / df-analysis: Problem heading "{bad.title}" under "# \U0001d678\U0001d678. Новые проблемы" must be level-2 (## N.), found H{bad.level}')
			if not p_nodes:
				errs.append('DOC-5 / df-analysis: "# \U0001d678\U0001d678. Новые проблемы" must contain at least one level-2 problem block (## 1. ...)')
			for idx, pnode in enumerate(p_nodes, 1):
				blocks.append(self.__extract_problem(idx, pnode, errs, method_bodies))
		# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
		self.__append_top_companions(blocks, errs)
		# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
		desc_nodes = [b['desc_node'] for b in blocks if None is not b.get('desc_node')]
		return {'blocks': blocks, 'desc_nodes': desc_nodes, 'errors': errs, 'method_bodies': method_bodies}
