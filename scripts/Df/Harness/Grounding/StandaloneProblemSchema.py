# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
from Df.Harness.Grounding.HeadingNode import HeadingNode
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
import re
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
_NUM_SEC_RE = re.compile(r'^([0-4])\.?(?:\s+(.*))?$')
# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate()`
# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__is_problem_response()`
# @used-by :meth:`Df.Harness.Grounding.ProblemTrackAuditor.ProblemTrackAuditor.extract_blocks()`
# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.audit()`
class StandaloneProblemSchema:
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._extract_doc5_issue_urls()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__doc5_solution_blocks()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__build_doc5_context()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__init__()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__problem_root_ids()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__desc_line_set()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemTrackAuditor.ProblemTrackAuditor.extract_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__resolve_method_bodies()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__extract_standalone_blocks()`
	# @used-by :meth:`StandaloneProblemSchema.has_any_problem_block()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	def __init__(self, roots: list[HeadingNode]) -> None:
		self.__roots = roots
	# @used-by :meth:`StandaloneProblemSchema.__process_h1()`
	@staticmethod
	def __add_flat_section(blocks: list[dict], errs: list[str], method_bodies: list[str], match: re.Match[str], node: HeadingNode, state: dict, node_map: dict | None=None) -> None:
		num = int(match.group(1))
		if not state['flat_reported']:
			errs.append(f'DOC-5 / df-analysis: Flat level-1 subsection heading "# {node.title}" is forbidden; nest sections as ## 0..## 4 inside each level-1 track heading (# <Track>)')
			state['flat_reported'] = True
		if not blocks or 0 == num or num in blocks[-1]['sections'] or state['pending']:
			blocks.append({'header': state['pending'], 'sections': {}, 'is_flat': True, 'sec1_node': None})
			state['pending'] = ''
		body = node.full_body
		blocks[-1]['sections'][num] = ((match.group(2) or '').strip(), body)
		if 1 == num:
			blocks[-1]['sec1_node'] = node
		if 4 == num:
			method_bodies.append(body)
		# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
		if None is not node_map:
			StandaloneProblemSchema.__record_node_map(node_map, node, blocks[-1], is_container=4 == num, is_sol=4 == num)
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`StandaloneProblemSchema.__process_h1()`
	@classmethod
	def __extract_nested_block(cls, node: HeadingNode, node_map: dict | None=None) -> dict | None:
		parent_tok = HeadingNumberingSpecification.parse_heading_token(node.title)
		sections: dict[int, tuple[str, str]] = {}
		sol_nodes: list[HeadingNode] = []
		sec1_node: HeadingNode | None = None
		for child in node.children:
			if 2 != child.level:
				continue
			hit = cls.__match_nested_section(parent_tok, child.title)
			if None is not hit:
				num, title = hit
				sections[num] = (title, child.full_body)
				if 1 == num:
					sec1_node = child
				if 4 == num:
					sol_nodes.append(child)
		blk = {'header': node.title, 'sections': sections, 'is_nested': True, 'sec1_node': sec1_node} if sections else None
		# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
		if None is not blk and None is not node_map:
			StandaloneProblemSchema.__record_node_map(node_map, node, blk, is_container=True, is_sol=False, sol_nodes=sol_nodes)
		return blk
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`StandaloneProblemSchema.__extract_nested_block()`
	@staticmethod
	def __match_nested_section(parent_tok: dict | None, child_title: str) -> tuple[int, str] | None:
		ctok = HeadingNumberingSpecification.parse_heading_token(child_title)
		r: tuple[int, str] | None = None
		if None is not ctok and 'arabic' == ctok['family']:
			nums = ctok['nums']
			if 1 == len(nums) and 0 <= nums[0] <= 4:
				r = (nums[0], ctok['rest'])
			elif 2 == len(nums) and 0 <= nums[1] <= 4 and None is not parent_tok and 'arabic' == parent_tok['family'] and (nums[0],) == parent_tok['nums']:
				r = (nums[1], ctok['rest'])
		return r
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :meth:`StandaloneProblemSchema.extract()`
	# @used-by :meth:`StandaloneProblemSchema.extract_node_map()`
	@classmethod
	def __process_h1(cls, node: HeadingNode, blocks: list[dict], errs: list[str], method_bodies: list[str], state: dict, node_map: dict | None=None) -> None:
		comp = CommandHygieneAuditSpecification.extract_companion_block(node)
		if None is not comp:
			blocks.append(comp)
			state['pending'] = ''
		else:
			nested = cls.__extract_nested_block(node, node_map=node_map)
			if None is not nested:
				blocks.append(nested)
				if 4 in nested['sections']:
					method_bodies.append(nested['sections'][4][1])
				state['pending'] = ''
			else:
				m_num = _NUM_SEC_RE.match(node.title)
				if None is not m_num:
					cls.__add_flat_section(blocks, errs, method_bodies, m_num, node, state, node_map=node_map)
				else:
					state['pending'] = node.title
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# @used-by :meth:`StandaloneProblemSchema.__add_flat_section()`
	# @used-by :meth:`StandaloneProblemSchema.__extract_nested_block()`
	@staticmethod
	def __record_node_map(node_map: dict, node: HeadingNode, blk: dict, *, is_container: bool, is_sol: bool, sol_nodes: list[HeadingNode] | tuple[HeadingNode, ...]=()) -> None:
		node_map['block_by_node'][id(node)] = blk
		for desc in node.iter_descendants():
			node_map['block_by_node'][id(desc)] = blk
		if is_container:
			node_map['containers'].add(id(node))
		if is_sol:
			node_map['sol_containers'].add(id(node))
		for snode in sol_nodes:
			node_map['containers'].add(id(snode))
			node_map['sol_containers'].add(id(snode))
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._extract_doc5_issue_urls()`
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._is_doc5_blocker_analysis()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__doc5_solution_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__init__()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__desc_line_set()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemTrackAuditor.ProblemTrackAuditor.extract_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__resolve_method_bodies()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	def extract(self) -> dict:
		blocks: list[dict] = []
		errs: list[str] = []
		method_bodies: list[str] = []
		state = {'pending': '', 'flat_reported': False}
		for node in self.__roots:
			if 1 == node.level:
				self.__process_h1(node, blocks, errs, method_bodies, state)
		# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
		desc_nodes = [b['sec1_node'] for b in blocks if None is not b.get('sec1_node') and (0 in b['sections'] or 3 <= len({1, 2, 3, 4} & set(b['sections'])))]
		return {'blocks': blocks, 'desc_nodes': desc_nodes, 'errors': errs, 'method_bodies': method_bodies}
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__build_doc5_context()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__problem_root_ids()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__extract_standalone_blocks()`
	def extract_node_map(self) -> dict:
		node_map = {'block_by_node': {}, 'containers': set(), 'sol_containers': set()}
		blocks: list[dict] = []
		state = {'pending': '', 'flat_reported': False}
		for node in self.__roots:
			if 1 == node.level:
				self.__process_h1(node, blocks, [], [], state, node_map=node_map)
		return node_map
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__doc5_solution_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__is_problem_response()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.has_problem_sections()`
	@classmethod
	def has_any_problem_block(cls, roots: list[HeadingNode]) -> bool:
		return any((0 in blk['sections'] for blk in cls(roots).extract()['blocks']))
