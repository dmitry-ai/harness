# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
from __future__ import annotations
from typing import Any
from Df.Harness.Grounding.HeadingNode import HeadingNode
import re
_ARABIC_BARE_RE = re.compile(r'^(\d+(?:\.\d+)*)\.?$')
_ARABIC_TITLED_RE = re.compile(r'^(\d+(?:\.\d+)*)(?:\.\s+|\s+(?!\.))(\S.*)$')
_PART1_BODY_RE = re.compile(r'(?i)^(?:\u0447\u0442\u043e\s+\u0441\u0434\u0435\u043b\u0430\u043d\u043e|\u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u043e|\u0440\u0435\u0437\u0443\u043b\u044c\u0442\u0430\u0442\w*|completed\s+work|work\s+completed|done|what\s+was\s+done)\b')
_PART2_BODY_RE = re.compile(r'(?i)^(?:\u043d\u043e\u0432\u044b\u0435\s+\u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b|\u043e\u0431\u043d\u0430\u0440\u0443\u0436\u0435\u043d\u043d\u044b\u0435\s+\u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b|\u0432\u044b\u044f\u0432\u043b\u0435\u043d\u043d\u044b\u0435\s+\u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b|newly\s+discovered\s+problems|new\s+problems|discovered\s+problems)\b')
_ROMAN_BARE_RE = re.compile(r'^([^\s./]+)(?:/([^\s./]+))?\.?$')
_ROMAN_CHAR_VALS = {'C': 100, 'D': 500, 'I': 1, 'L': 50, 'M': 1000, 'V': 5, 'X': 10}
_ROMAN_TITLED_RE = re.compile(r'^([^\s./]+)(?:/([^\s./]+))?\.\s+(\S.*)$')
_ROMAN_VALS = (('M', 1000), ('CM', 900), ('D', 500), ('CD', 400), ('C', 100), ('XC', 90), ('L', 50), ('XL', 40), ('X', 10), ('IX', 9), ('V', 5), ('IV', 4), ('I', 1))
_UNI_ROMAN_MAP = {'\u2160': 'I', '\u2161': 'II', '\u2162': 'III', '\u2163': 'IV', '\u2164': 'V', '\u2165': 'VI', '\u2166': 'VII', '\u2167': 'VIII', '\u2168': 'IX', '\u2169': 'X', '\u216a': 'XI', '\u216b': 'XII', '\u216c': 'L', '\u216d': 'C', '\u216e': 'D', '\u216f': 'M'}
class HeadingNumberingSpecification:
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck.Doc4HeadingNumberingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingEvaluator.HeadingNumberingEvaluator.evaluate()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_02_roman_part_grammar_and_annex_state_machine()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_03_arabic_decimal_grammar_and_non_match_boundaries()`
	def __init__(self, roots: list[HeadingNode]) -> None:
		self.__roots = list(roots or ())
	# @used-by :meth:`HeadingNumberingSpecification.__check_h1_step()`
	@staticmethod
	def __check_arabic_h1_step(node: HeadingNode, tok: dict[str, Any], state: dict[str, Any], errs: list[str]) -> bool:
		nums = tok['nums']
		exp = state['prev_arabic'] + 1
		if 1 != len(nums):
			errs.append(f'DOC-4 / HEADING_PARENT_PREFIX_MISMATCH (line {node.line_no}): Level-1 heading "# {node.title}" must use a single integer ({exp})')
			r = False
		elif nums[0] != exp:
			errs.append(f'DOC-4 / HEADING_SEQUENCE_GAP (line {node.line_no}): Expected level-1 heading "# {exp}", found "# {node.title}"')
			r = False
		else:
			state['prev_arabic'] = nums[0]
			r = True
		return r
	# @used-by :meth:`HeadingNumberingSpecification.__validate_child_node()`
	@classmethod
	def __check_child_sequence(cls, child: HeadingNode, family: str, tok: dict[str, Any], expected_last: int | None, errs: list[str]) -> int | None:
		last = tok['nums'][-1]
		allowed = (0, 1) if 2 == child.level else (1,)
		bad = (None is expected_last and last not in allowed) or (None is not expected_last and last != expected_last)
		if bad:
			hashes = '#' * child.level
			errs.append(f'DOC-4 / HEADING_SEQUENCE_GAP (line {child.line_no}): Heading "{hashes} {child.title}" breaks continuous sibling numbering')
			r = expected_last
		else:
			cls.__validate_children(child, family, tok['nums'], errs)
			r = last + 1
		return r
	# @used-by :meth:`HeadingNumberingSpecification.__validate_h1_roots()`
	@classmethod
	def __check_h1_step(cls, node: HeadingNode, tok: dict[str, Any], state: dict[str, Any], errs: list[str]) -> bool:
		ok = False
		if None is state['family']:
			state['family'], state['script'] = (tok['family'], tok.get('script'))
		if tok['family'] != state['family'] or ('roman' == tok['family'] and tok.get('script') != state['script']):
			errs.append(f'DOC-4 / HEADING_FAMILY_MISMATCH (line {node.line_no}): Heading "# {node.title}" mixes numbering family or Roman script with earlier level-1 headings')
		elif 'roman' == tok['family']:
			ok = cls.__check_roman_step(node, tok, state, errs)
		else:
			ok = cls.__check_arabic_h1_step(node, tok, state, errs)
		return ok
	# @used-by :meth:`HeadingNumberingSpecification.__check_h1_step()`
	@staticmethod
	def __check_roman_step(node: HeadingNode, tok: dict[str, Any], state: dict[str, Any], errs: list[str]) -> bool:
		rv, annex = (tok['roman_value'], tok['annex'])
		prev_r, prev_a = (state['prev_roman'], state['prev_annex'])
		is_next_base = 0 == annex and rv == prev_r + 1
		is_next_annex = 0 < annex and 0 < prev_r and rv == prev_r and annex == prev_a + 1
		if not (is_next_base or is_next_annex):
			errs.append(f'DOC-4 / HEADING_SEQUENCE_GAP (line {node.line_no}): Level-1 Roman heading "# {node.title}" breaks continuous Roman/annex sequence after part {prev_r}')
			r = False
		else:
			state['prev_roman'], state['prev_annex'] = (rv, annex)
			r = True
		return r
	# @used-by :meth:`HeadingNumberingSpecification.__parse_roman()`
	@staticmethod
	def __decode_annex(raw: str) -> int | None:
		r: int | None = None
		if 1 == len(raw):
			cp = ord(raw)
			if 65 <= cp <= 90:
				r = cp - 64
			elif 0x1D434 <= cp <= 0x1D44D:
				r = cp - 0x1D434 + 1
			elif 0x1D670 <= cp <= 0x1D689:
				r = cp - 0x1D670 + 1
		return r
	# @used-by :meth:`HeadingNumberingSpecification.__decode_roman()`
	@staticmethod
	def __decode_math_mono(raw: str) -> str | None:
		chars = [chr(ord(c) - 0x1D670 + 65) for c in raw if 0x1D670 <= ord(c) <= 0x1D689]
		return ''.join(chars) if len(chars) == len(raw) else None
	# @used-by :meth:`HeadingNumberingSpecification.__parse_roman()`
	@classmethod
	def __decode_roman(cls, raw: str) -> tuple[int, str, str] | None:
		r: tuple[int, str, str] | None = None
		if raw and all((c in _ROMAN_CHAR_VALS for c in raw)):
			script, ascii_rom = ('ascii', raw)
		elif raw and all((c in _UNI_ROMAN_MAP for c in raw)):
			script, ascii_rom = ('unicode_roman', ''.join((_UNI_ROMAN_MAP[c] for c in raw)))
		else:
			mono = cls.__decode_math_mono(raw) if raw else None
			script, ascii_rom = ('math_monospace', mono) if None is not mono else ('', '')
		if ascii_rom:
			val = cls.__roman_to_int(ascii_rom)
			if None is not val:
				r = (val, script, ascii_rom)
		return r
	# @used-by :meth:`HeadingNumberingSpecification.__roman_to_int()`
	@staticmethod
	def __int_to_roman(num: int) -> str:
		out: list[str] = []
		rem = num
		for sym, val in _ROMAN_VALS:
			while rem >= val:
				out.append(sym)
				rem -= val
		return ''.join(out)
	# @used-by :meth:`HeadingNumberingSpecification.parse_heading_token()`
	@staticmethod
	def __parse_arabic(title: str) -> dict[str, Any] | None:
		m = _ARABIC_BARE_RE.match(title) or _ARABIC_TITLED_RE.match(title)
		r: dict[str, Any] | None = None
		if None is not m:
			raw_id = m.group(1)
			segs = raw_id.split('.')
			if all((1 == len(s) or (not s.startswith('0')) for s in segs)):
				nums = tuple((int(s) for s in segs))
				rest = m.group(2).strip() if 2 <= (m.lastindex or 0) else ''
				r = {'family': 'arabic', 'raw_id': raw_id, 'canonical_id': raw_id, 'nums': nums, 'roman_value': 0, 'annex': 0, 'script': None, 'rest': rest}
		return r
	# @used-by :meth:`HeadingNumberingSpecification.parse_heading_token()`
	@classmethod
	def __parse_roman(cls, title: str) -> dict[str, Any] | None:
		m = _ROMAN_BARE_RE.match(title) or _ROMAN_TITLED_RE.match(title)
		r: dict[str, Any] | None = None
		if None is not m:
			dec = cls.__decode_roman(m.group(1))
			if None is not dec:
				raw_annex = m.group(2)
				annex = 0 if None is raw_annex else cls.__decode_annex(raw_annex)
				if None is not annex:
					rest = m.group(3).strip() if 3 <= (m.lastindex or 0) else ''
					cid = f'{dec[2]}/{chr(64 + annex)}' if annex else dec[2]
					r = {'family': 'roman', 'raw_id': m.group(1) if not raw_annex else f'{m.group(1)}/{raw_annex}', 'canonical_id': cid, 'nums': (), 'roman_value': dec[0], 'annex': annex, 'script': dec[1], 'rest': rest}
		return r
	# @used-by :meth:`HeadingNumberingSpecification.__decode_roman()`
	@classmethod
	def __roman_to_int(cls, ascii_rom: str) -> int | None:
		r: int | None = None
		if ascii_rom and all((c in _ROMAN_CHAR_VALS for c in ascii_rom)):
			total, prev = (0, 0)
			for ch in reversed(ascii_rom):
				val = _ROMAN_CHAR_VALS[ch]
				total = total - val if val < prev else total + val
				prev = max(prev, val)
			if 1 <= total <= 3999 and cls.__int_to_roman(total) == ascii_rom:
				r = total
		return r
	# @used-by :meth:`HeadingNumberingSpecification.__validate_children()`
	@classmethod
	def __validate_child_node(cls, child: HeadingNode, parent: HeadingNode, family: str, parent_nums: tuple[int, ...], expected_last: int | None, errs: list[str]) -> int | None:
		nxt = expected_last
		hashes = '#' * child.level
		tok = None if child.level != parent.level + 1 else cls.parse_heading_token(child.title)
		exp_depth = child.level - 1 if 'roman' == family else child.level
		if child.level != parent.level + 1:
			errs.append(f'DOC-4 / HEADING_LEVEL_SKIP (line {child.line_no}): Heading "{hashes} {child.title}" skips level under H{parent.level}')
		elif None is tok:
			errs.append(f'DOC-4 / HEADING_ID_MISSING (line {child.line_no}): Heading "{hashes} {child.title}" lacks a hierarchical section identifier')
		elif 'arabic' != tok['family']:
			errs.append(f'DOC-4 / HEADING_FAMILY_MISMATCH (line {child.line_no}): Nested heading "{hashes} {child.title}" must use numeric hierarchical identifiers')
		elif len(tok['nums']) != exp_depth or tok['nums'][:-1] != parent_nums:
			errs.append(f'DOC-4 / HEADING_PARENT_PREFIX_MISMATCH (line {child.line_no}): Heading "{hashes} {child.title}" does not extend parent section prefix')
		else:
			nxt = cls.__check_child_sequence(child, family, tok, expected_last, errs)
		return nxt
	# @used-by :meth:`HeadingNumberingSpecification.__check_child_sequence()`
	# @used-by :meth:`HeadingNumberingSpecification.__validate_h1_roots()`
	@classmethod
	def __validate_children(cls, parent: HeadingNode, family: str, parent_nums: tuple[int, ...], errs: list[str]) -> None:
		expected_last: int | None = None
		for child in parent.children:
			expected_last = cls.__validate_child_node(child, parent, family, parent_nums, expected_last, errs)
	# @used-by :meth:`HeadingNumberingSpecification.validate()`
	@classmethod
	def __validate_h1_roots(cls, roots: list[HeadingNode], errs: list[str]) -> None:
		state: dict[str, Any] = {'family': None, 'script': None, 'prev_roman': 0, 'prev_annex': 0, 'prev_arabic': 0}
		for node in roots:
			if 1 != node.level:
				hashes = '#' * node.level
				errs.append(f'DOC-4 / HEADING_ROOT_LEVEL (line {node.line_no}): Top-level heading "{hashes} {node.title}" must start at level 1 (#)')
				continue
			tok = cls.parse_heading_token(node.title)
			if None is tok:
				errs.append(f'DOC-4 / HEADING_ID_MISSING (line {node.line_no}): Top-level heading "# {node.title}" lacks a hierarchical section identifier')
			elif cls.__check_h1_step(node, tok, state, errs):
				cls.__validate_children(node, tok['family'], () if 'roman' == tok['family'] else tok['nums'], errs)
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__active_proposal_text()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__next_origin()`
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.__strip_lines()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__problem_root_ids()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__check_top_h1()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.has_mixed_sections()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__extract_mixed_blocks()`
	@classmethod
	def classify_part_heading(cls, title: str) -> int | None:
		tok = cls.parse_heading_token(title)
		r: int | None = None
		if None is not tok:
			is_p1 = ('roman' == tok['family'] and 1 == tok['roman_value'] and 0 == tok['annex']) or ('arabic' == tok['family'] and (1,) == tok['nums'])
			is_p2 = ('roman' == tok['family'] and 2 == tok['roman_value'] and 0 == tok['annex']) or ('arabic' == tok['family'] and (2,) == tok['nums'])
			if is_p1 and _PART1_BODY_RE.match(tok['rest']):
				r = 1
			elif is_p2 and _PART2_BODY_RE.match(tok['rest']):
				r = 2
		return r
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingEvaluator.HeadingNumberingEvaluator.evaluate()`
	def evaluate(self) -> dict[str, Any]:
		errs = self.validate()
		return {'verified': not errs, 'violations': errs}
	# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_has_forbidden_stage_heading()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.review3_issues()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__validate_response()`
	# @used-by :meth:`Df.Harness.Workflow.AnswerRecorder.AnswerRecorder.__check_red_flags()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_05_arch_grounding_cli_review_workflow_consumer_roundtrip()`
	@classmethod
	def has_heading_title(cls, text: str, title_pat: str | re.Pattern[str], *, max_level: int=6) -> bool:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		pat = re.compile(title_pat, re.I) if isinstance(title_pat, str) else title_pat
		nodes = HeadingTreeParser.iter_all(HeadingTreeParser(text or '').parse())
		return any((n.level <= max_level and bool(pat.match(cls.strip_heading_prefix(n.title)[1])) for n in nodes))
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__is_proposal_heading()`
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.is_solution_or_plan_heading()`
	# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__detect_topology()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__has_doc5_meta_child()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__classify_slot()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__collect_problem_slots()`
	# @used-by :meth:`Df.Harness.Grounding.MixedTurnProblemSchema.MixedTurnProblemSchema.__index_problem_node()`
	# @used-by :meth:`Df.Harness.Grounding.StandaloneProblemSchema.StandaloneProblemSchema.__extract_nested_block()`
	# @used-by :meth:`Df.Harness.Grounding.StandaloneProblemSchema.StandaloneProblemSchema.__match_nested_section()`
	# @used-by :meth:`HeadingNumberingSpecification.__validate_child_node()`
	# @used-by :meth:`HeadingNumberingSpecification.__validate_h1_roots()`
	# @used-by :meth:`HeadingNumberingSpecification.classify_part_heading()`
	# @used-by :meth:`HeadingNumberingSpecification.strip_heading_prefix()`
	@classmethod
	def parse_heading_token(cls, title: str) -> dict[str, Any] | None:
		cleaned = (title or '').strip()
		return cls.__parse_arabic(cleaned) or cls.__parse_roman(cleaned) if cleaned else None
	# @used-by :func:`Df.Harness.lib.grounding_md._aux_heading_kind()`
	# @used-by :func:`Df.Harness.lib.grounding_md._classify_explicit_heading()`
	# @used-by :meth:`Df.Harness.Arch.ParadigmInvariantSpecification.ParadigmInvariantSpecification.__extract_section()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__is_m_heading()`
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.__extract_m_sections()`
	# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__shift_heading_line()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.classify_companion_track()`
	# @used-by :meth:`Df.Harness.Grounding.ScatterBannerAuditor.ScatterBannerAuditor.__parse_standalone()`
	# @used-by :meth:`HeadingNumberingSpecification.has_heading_title()`
	@classmethod
	def strip_heading_prefix(cls, title: str) -> tuple[str | None, str]:
		cleaned = (title or '').strip()
		tok = cls.parse_heading_token(cleaned)
		return (tok['canonical_id'], tok['rest']) if None is not tok else (None, cleaned)
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck.Doc4HeadingNumberingCheck.evaluate()`
	# @used-by :meth:`HeadingNumberingSpecification.evaluate()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_02_roman_part_grammar_and_annex_state_machine()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_03_arabic_decimal_grammar_and_non_match_boundaries()`
	def validate(self) -> list[str]:
		errs: list[str] = []
		if self.__roots:
			self.__validate_h1_roots(self.__roots, errs)
		return errs
