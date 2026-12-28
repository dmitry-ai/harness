# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.MarkdownArchProposalSpecification import MarkdownArchProposalSpecification
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Grounding.HeadingNode import HeadingNode
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import hashlib
import json
import re
_ARCH_HEAD_RE = re.compile(r'(?i)^#{1,6}\s+[^\n]*(?:\barchitecture\b|\btarget\s+architecture\b|\bsystem\s+design\b|\b\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440|\b\u0446\u0435\u043b\u0435\u0432\u0430\u044f\s+\u0441\u0445\u0435\u043c\u0430)')
_ATX_HEAD_RE = re.compile(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*$')
_EMPTY_SHA = hashlib.sha256(b'').hexdigest()
# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
_ISSUE_URL_RE = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+\b', re.I)
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
_M_TITLE_RE = TriggerClassifier.M_TITLE_RE
_OPT_TITLE_RE = re.compile(r'(?i)^(?:\*\*|__)?Option\s+[A-Z0-9]+\b')
_PROP_TEXT_RE = re.compile(r'(?i)(?:paradigm\s+matrix|target\s+architecture|proposed\s+architecture|\u0446\u0435\u043b\u0435\u0432\u0430\u044f\s+\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u0430)')
class ResponseUnitDigestSpecification:
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__check_response_proxy()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__is_cached()`
	def __init__(self, response_text: str, *, roots: list[Path] | tuple[Path, ...]=(), workspace_root: Path | None=None) -> None:
		self.__response = response_text or ''
		self.__roots = [Path(rt).resolve() for rt in (roots or ())]
		self.__workspace_root = Path(workspace_root).resolve() if None is not workspace_root else None
		# 2026-12-28
		# "Implement AuditReportReceiptLedger proxy for informational audit reports":
		# https://github.com/dmitry-ai/harness/issues/1159
		self.last_audit_only = False
		self.last_has_proposal = False
	# @used-by :meth:`ResponseUnitDigestSpecification.__record_ancestor_slice()`
	@staticmethod
	def __ancestor_slice_triggers(item: dict[str, Any], *, workspace_root: Path | None=None) -> bool:
		text = str(item.get('text') or '')
		if not text.strip():
			r = False
		else:
			trig = TriggerClassifier.classify_markdown(text, workspace_root=workspace_root)
			hits = len(trig['signals'])
			min_hits = 1 if item.get('strict') else 2
			# 2026-12-28
			# "Implement AuditReportReceiptLedger proxy for informational audit reports":
			# https://github.com/dmitry-ai/harness/issues/1159
			r = bool(trig['triggered']) or bool(SpecValidator.extract_specs(text)) or min_hits <= hits or ResponseUnitDigestSpecification.__has_affirmative_m_line(text, workspace_root=workspace_root)
		return r
	# @used-by :meth:`ResponseUnitDigestSpecification.is_satisfied_by()`
	def __approved_pairs(self, index: dict[str, Any], norm_pid: str, owners: dict[str, str]) -> set[tuple[str, str]]:
		pairs: set[tuple[str, str]] = set()
		for entry in (index.get('approved_subjects') or {}).values():
			if not isinstance(entry, dict) or 'response' != entry.get('kind'):
				continue
			if norm_pid != ResponseUnitDigestSpecification.__subject_owner(entry, owners):
				continue
			raw_units = entry.get('arch_unit_hashes')
			if isinstance(raw_units, list):
				pairs.update(ResponseUnitDigestSpecification.__pairs_from_hashes(raw_units))
			else:
				pkg_resp = self.__load_legacy_response(entry.get('package'), entry.get('response_sha256'))
				if None is not pkg_resp:
					pairs.update(ResponseUnitDigestSpecification.__pairs_from_hashes(ResponseUnitDigestSpecification.extract_units(pkg_resp, workspace_root=self.__workspace_root)['unit_hashes']))
		return pairs
	# @used-by :meth:`ResponseUnitDigestSpecification.extract_units()`
	@staticmethod
	def __build_doc5_context(roots: list[HeadingNode]) -> dict[str, Any]:
		raw = MixedTurnProblemSchema(roots).extract_node_map() if MixedTurnProblemSchema.has_mixed_sections(roots) else StandaloneProblemSchema(roots).extract_node_map()
		ctx_by_id = {nid: ResponseUnitDigestSpecification.__problem_ctx_sha(blk['sections']) for nid, blk in raw['block_by_node'].items()}
		# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
		return {'containers': raw['containers'], 'ctx_by_id': ctx_by_id, 'sol_containers': raw['sol_containers'], 'triage_nodes': raw.get('triage_nodes') or set()}
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`ResponseUnitDigestSpecification.extract_units()`
	@staticmethod
	def __collect_tree(node: HeadingNode, tree_ctx: dict[str, Any], leaf_units: list[dict[str, str]], ancestor_slices: list[dict[str, Any]], *, in_sol: bool=False, in_arch: bool=False, origin: str='root', unit_details: list[dict[str, Any]] | None=None) -> bool:
		cur_origin = ResponseUnitDigestSpecification.__next_origin(node.raw_line.strip(), origin)
		u_text = f'{node.raw_line}\n{node.full_body}'
		if ResponseUnitDigestSpecification.__is_atomic_unit(node, u_text, tree_ctx['containers'], in_sol=in_sol, in_arch=in_arch, workspace_root=tree_ctx.get('workspace_root')):
			ResponseUnitDigestSpecification.__append_unit(leaf_units, unit_details, tree_ctx['ctx_by_id'].get(id(node), _EMPTY_SHA), u_text, heading=node.raw_line.strip(), origin=cur_origin)
			r = True
		else:
			is_m = ResponseUnitDigestSpecification.__is_m_heading(node.raw_line.strip())
			child_sol = False if is_m else (in_sol or (id(node) in tree_ctx['sol_containers']))
			child_arch = in_arch or ((id(node) not in tree_ctx['containers']) and bool(_ARCH_HEAD_RE.match(node.raw_line.strip())))
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			has_cand = any([ResponseUnitDigestSpecification.__collect_tree(ch, tree_ctx, leaf_units, ancestor_slices, in_sol=child_sol, in_arch=child_arch, origin=cur_origin, unit_details=unit_details) for ch in node.children if id(ch) not in tree_ctx.get('triage_nodes', ())])
			if has_cand:
				ResponseUnitDigestSpecification.__record_ancestor_slice(node, tree_ctx, leaf_units, ancestor_slices, origin=cur_origin, unit_details=unit_details)
				r = True
			else:
				r = ResponseUnitDigestSpecification.__matches_unit_pred(u_text, in_sol=in_sol, in_arch=in_arch, is_m=is_m, workspace_root=tree_ctx.get('workspace_root'))
				if r:
					ResponseUnitDigestSpecification.__append_unit(leaf_units, unit_details, tree_ctx['ctx_by_id'].get(id(node), _EMPTY_SHA), u_text, heading=node.raw_line.strip(), origin=cur_origin)
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`ResponseUnitDigestSpecification.__ancestor_slice_triggers()`
	# @used-by :meth:`ResponseUnitDigestSpecification.__matches_unit_pred()`
	# @used-by :meth:`ResponseUnitDigestSpecification.extract_units()`
	@staticmethod
	def __has_affirmative_m_line(text: str, *, workspace_root: Path | None=None) -> bool:
		has_m = any(((not fenced) and bool(TriggerClassifier.M_LINE_RE.match(ln)) for _, ln, fenced in dfh_mask_fenced_lines(text or '')))
		sigs = TriggerClassifier.classify_markdown(text, workspace_root=workspace_root)['signals'] if has_m else []
		return bool(sigs) and MarkdownArchProposalSpecification().is_satisfied_by(TriggerClassifier.normalize_markdown_prose(text, workspace_root), sigs)
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`ResponseUnitDigestSpecification.__append_unit()`
	@staticmethod
	def __has_proposal_markers(u_text: str) -> bool:
		r = False
		for _, ln, fenced in dfh_mask_fenced_lines(u_text or ''):
			if fenced:
				continue
			m = _ATX_HEAD_RE.match(ln)
			if ResponseUnitDigestSpecification.__is_proposal_heading(m.group(2)) if None is not m else bool(TriggerClassifier.M_LINE_RE.match(ln)):
				r = True
				break
		return r
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`ResponseUnitDigestSpecification.__collect_tree()`
	# @used-by :meth:`ResponseUnitDigestSpecification.__is_atomic_unit()`
	@staticmethod
	def __is_m_heading(raw_heading: str) -> bool:
		m = _ATX_HEAD_RE.match(raw_heading or '')
		return None is not m and bool(_M_TITLE_RE.match(HeadingNumberingSpecification.strip_heading_prefix(m.group(2))[1]))
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`ResponseUnitDigestSpecification.__has_proposal_markers()`
	@staticmethod
	def __is_proposal_heading(raw_title: str) -> bool:
		tok = HeadingNumberingSpecification.parse_heading_token(raw_title)
		rest = tok['rest'] if None is not tok else raw_title.strip()
		is_slot = None is not tok and 'arabic' == tok['family'] and len(tok['nums']) in (2, 3) and tok['nums'][-1] in (5, 6)
		return is_slot or bool(_M_TITLE_RE.match(rest) or _OPT_TITLE_RE.match(rest) or _PROP_TEXT_RE.search(raw_title))
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`ResponseUnitDigestSpecification.__collect_tree()`
	# @used-by :meth:`ResponseUnitDigestSpecification.__record_ancestor_slice()`
	# @used-by :meth:`ResponseUnitDigestSpecification.extract_units()`
	@staticmethod
	def __append_unit(leaf_units: list[dict[str, str]], unit_details: list[dict[str, Any]] | None, ctx_sha: str, u_text: str, *, heading: str, origin: str) -> None:
		u = ResponseUnitDigestSpecification.__make_unit(ctx_sha, u_text)
		leaf_units.append(u)
		if None is not unit_details:
			has_prop = 'new_problems' == origin or ResponseUnitDigestSpecification.__has_proposal_markers(u_text) or ('completed_work' != origin and bool(_ARCH_HEAD_RE.match(heading)))
			unit_details.append({**u, 'section_origin': origin, 'heading': heading, 'text': u_text, 'issue_urls': list(dict.fromkeys(_ISSUE_URL_RE.findall(u_text))), 'has_proposal_markers': has_prop})
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`ResponseUnitDigestSpecification.__collect_tree()`
	@staticmethod
	def __next_origin(raw_heading: str, current: str) -> str:
		m = _ATX_HEAD_RE.match(raw_heading or '')
		part = HeadingNumberingSpecification.classify_part_heading(m.group(2)) if None is not m and 1 == len(m.group(1)) else None
		if 1 == part:
			r = 'completed_work'
		elif 2 == part:
			r = 'new_problems'
		else:
			r = current
		return r
	# @used-by :meth:`ResponseUnitDigestSpecification.is_satisfied_by()`
	@staticmethod
	def __exact_match(response_text: str, index: dict[str, Any], norm_pid: str, owners: dict[str, str]) -> bool:
		resp_sha = hashlib.sha256(response_text.encode('utf-8')).hexdigest()
		r = False
		for entry in (index.get('approved_subjects') or {}).values():
			if isinstance(entry, dict) and 'response' == entry.get('kind') and entry.get('response_sha256') == resp_sha:
				owner = ResponseUnitDigestSpecification.__subject_owner(entry, owners)
				if (not norm_pid) or (not owner) or norm_pid == owner:
					r = True
					break
		return r
	# @used-by :meth:`ResponseUnitDigestSpecification.__collect_tree()`
	@staticmethod
	def __is_atomic_unit(node: HeadingNode, u_text: str, containers: set[int], *, in_sol: bool, in_arch: bool, workspace_root: Path | None=None) -> bool:
		raw_s = node.raw_line.strip()
		is_m = ResponseUnitDigestSpecification.__is_m_heading(raw_s)
		has_m_desc = any((ResponseUnitDigestSpecification.__is_m_heading(d.raw_line.strip()) for d in node.iter_descendants()))
		is_arch_atomic = (id(node) not in containers) and bool(_ARCH_HEAD_RE.match(raw_s)) and (not has_m_desc)
		return (is_m or is_arch_atomic) and ResponseUnitDigestSpecification.__matches_unit_pred(u_text, in_sol=in_sol, in_arch=in_arch, is_m=is_m, workspace_root=workspace_root)
	# @used-by :meth:`ResponseUnitDigestSpecification.__matches_unit_pred()`
	# @used-by :meth:`ResponseUnitDigestSpecification.extract_units()`
	@staticmethod
	def __is_candidate(text: str, *, workspace_root: Path | None=None) -> bool:
		return bool(text.strip()) and (bool(TriggerClassifier.classify_markdown(text, workspace_root=workspace_root)['triggered']) or bool(SpecValidator.extract_specs(text)))
	# @used-by :meth:`ResponseUnitDigestSpecification.__approved_pairs()`
	def __load_legacy_response(self, pkg_rel: Any, expected_sha: Any=None) -> str | None:
		rel, exp = (str(pkg_rel or '').strip(), str(expected_sha or '').strip().lower())
		r: str | None = None
		for rt in self.__roots if rel else ():
			cand = (rt / rel).resolve()
			if cand.is_file() and cand.is_relative_to(rt):
				try:
					data = json.loads(cand.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					data = None
				resp = data.get('response_text') if isinstance(data, dict) and isinstance(data.get('response_text'), str) else None
				if None is not resp and ((not exp) or hashlib.sha256(resp.encode('utf-8')).hexdigest() == exp):
					r = resp
					break
		return r
	# @used-by :meth:`ResponseUnitDigestSpecification.__append_unit()`
	@staticmethod
	def __make_unit(ctx_sha: str, u_text: str) -> dict[str, str]:
		return {'arch_unit_sha256': hashlib.sha256(u_text.encode('utf-8')).hexdigest(), 'problem_context_sha256': ctx_sha}
	# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
	# @used-by :meth:`ResponseUnitDigestSpecification.__collect_tree()`
	# @used-by :meth:`ResponseUnitDigestSpecification.__is_atomic_unit()`
	@staticmethod
	def __matches_unit_pred(text: str, *, in_sol: bool, in_arch: bool, is_m: bool=False, workspace_root: Path | None=None) -> bool:
		# 2026-12-28
		# "Implement AuditReportReceiptLedger proxy for informational audit reports":
		# https://github.com/dmitry-ai/harness/issues/1159
		if ResponseUnitDigestSpecification.__is_candidate(text, workspace_root=workspace_root) or ResponseUnitDigestSpecification.__has_affirmative_m_line(text, workspace_root=workspace_root):
			r = True
		elif in_arch or in_sol or is_m:
			sigs = TriggerClassifier.classify_markdown(text, workspace_root=workspace_root)['signals']
			if in_arch:
				r = 1 <= len(sigs)
			elif is_m:
				norm_txt = TriggerClassifier.normalize_markdown_prose(text, workspace_root)
				r = bool(sigs) and MarkdownArchProposalSpecification().is_satisfied_by(norm_txt, sigs)
			else:
				r = 2 <= len(sigs)
		else:
			r = False
		return r
	# @used-by :meth:`ResponseUnitDigestSpecification.__approved_pairs()`
	@staticmethod
	def __pairs_from_hashes(raw_units: list[Any]) -> set[tuple[str, str]]:
		return {(str(u['problem_context_sha256']), str(u['arch_unit_sha256'])) for u in raw_units if isinstance(u, dict) and u.get('problem_context_sha256') and u.get('arch_unit_sha256')}
	# @used-by :meth:`ResponseUnitDigestSpecification.__build_doc5_context()`
	@staticmethod
	def __problem_ctx_sha(sections: dict[int, tuple[str, str]]) -> str:
		parts = [sections[k][1] for k in (1, 2) if k in sections and sections[k][1]]
		return hashlib.sha256('\n\n'.join(parts).encode('utf-8')).hexdigest()
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`ResponseUnitDigestSpecification.__collect_tree()`
	@staticmethod
	def __record_ancestor_slice(node: HeadingNode, tree_ctx: dict[str, Any], leaf_units: list[dict[str, str]], ancestor_slices: list[dict[str, Any]], *, origin: str='root', unit_details: list[dict[str, Any]] | None=None) -> None:
		body_txt = '\n'.join(node.body_lines)
		if body_txt.strip():
			is_arch = bool(_ARCH_HEAD_RE.match(node.raw_line.strip()))
			in_doc5 = id(node) in tree_ctx['containers']
			strict = is_arch or (id(node) in tree_ctx['sol_containers'])
			sl = body_txt if in_doc5 and (not is_arch) else f'{node.raw_line}\n{body_txt}'
			item = {'strict': strict, 'text': sl}
			ancestor_slices.append(item)
			if ResponseUnitDigestSpecification.__ancestor_slice_triggers(item, workspace_root=tree_ctx.get('workspace_root')):
				ResponseUnitDigestSpecification.__append_unit(leaf_units, unit_details, tree_ctx['ctx_by_id'].get(id(node), _EMPTY_SHA), f'ancestor_slice:{sl}', heading=node.raw_line.strip(), origin=origin)
	# @used-by :meth:`ResponseUnitDigestSpecification.__approved_pairs()`
	# @used-by :meth:`ResponseUnitDigestSpecification.__exact_match()`
	@staticmethod
	def __subject_owner(entry: dict[str, Any], owners: dict[str, str]) -> str:
		return str(entry.get('parent_id') or owners.get(str(entry.get('review_id') or '')) or '').strip().lower()
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__build_readonly_units()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__attach_optional_extras()`
	# @used-by :meth:`ResponseUnitDigestSpecification.__approved_pairs()`
	# @used-by :meth:`ResponseUnitDigestSpecification.is_satisfied_by()`
	# @used-by tests/101–120/110.py::T110::t2
	@staticmethod
	def extract_units(response_text: str, *, workspace_root: Path | None=None) -> dict[str, Any]:
		body = HeaderRenderer.strip_leading(response_text or '')
		roots = HeadingTreeParser(body).parse()
		lines = body.splitlines()
		preamble = '\n'.join(lines[:roots[0].line_no - 1]) if roots else body
		tree_ctx = {**ResponseUnitDigestSpecification.__build_doc5_context(roots), 'workspace_root': workspace_root}
		leaf_units: list[dict[str, str]] = []
		unit_details: list[dict[str, Any]] = []
		ancestor_slices: list[dict[str, Any]] = []
		# 2026-12-28
		# "Implement AuditReportReceiptLedger proxy for informational audit reports":
		# https://github.com/dmitry-ai/harness/issues/1159
		if ResponseUnitDigestSpecification.__is_candidate(preamble, workspace_root=workspace_root) or ResponseUnitDigestSpecification.__has_affirmative_m_line(preamble, workspace_root=workspace_root):
			ResponseUnitDigestSpecification.__append_unit(leaf_units, unit_details, _EMPTY_SHA, preamble, heading='', origin='root')
		for root_node in roots:
			ResponseUnitDigestSpecification.__collect_tree(root_node, tree_ctx, leaf_units, ancestor_slices, unit_details=unit_details)
		return {'ancestor_slices': ancestor_slices, 'leaf_units': leaf_units, 'unit_details': unit_details, 'unit_hashes': list(leaf_units)}
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__check_response_proxy()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__is_cached()`
	def is_satisfied_by(self, index: dict[str, Any], parent_id: str | None, *, allow_design_proxy: bool=False) -> bool:
		# 2026-12-28
		# "Implement AuditReportReceiptLedger proxy for informational audit reports":
		# https://github.com/dmitry-ai/harness/issues/1159
		self.last_audit_only, self.last_has_proposal = (False, False)
		norm_pid = str(parent_id or '').strip().lower()
		owners = index.get('review_owners') or RepoReceiptSpecification.review_owners(index)
		if ResponseUnitDigestSpecification.__exact_match(self.__response, index, norm_pid, owners):
			self.last_has_proposal = True
			r = True
		elif not norm_pid:
			r = False
		else:
			extracted = ResponseUnitDigestSpecification.extract_units(self.__response, workspace_root=self.__workspace_root)
			details = extracted['unit_details']
			if not details:
				r = False
			else:
				approved = self.__approved_pairs(index, norm_pid, owners)
				r = self.__all_units_satisfied(details, approved, index, parent_id, allow_design_proxy=allow_design_proxy)
		return r
	# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
	# @used-by :meth:`ResponseUnitDigestSpecification.is_satisfied_by()`
	def __all_units_satisfied(self, details: list[dict[str, Any]], approved: set[tuple[str, str]], index: dict[str, Any], parent_id: str | None, *, allow_design_proxy: bool) -> bool:
		# 2026-12-28
		# "Implement AuditReportReceiptLedger proxy for informational audit reports":
		# https://github.com/dmitry-ai/harness/issues/1159
		approved_d = [d for d in details if (d['problem_context_sha256'], d['arch_unit_sha256']) in approved]
		unsat = [d for d in details if (d['problem_context_sha256'], d['arch_unit_sha256']) not in approved]
		self.last_has_proposal = any((bool(d.get('has_proposal_markers')) for d in approved_d))
		if not unsat:
			r = True
		else:
			kinds = [self.__unit_covered(d, index, parent_id, allow_design_proxy=allow_design_proxy) for d in unsat]
			r = all((None is not k for k in kinds))
			self.last_audit_only = r and (not approved_d) and all(('audit' == k for k in kinds))
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`ResponseUnitDigestSpecification.__all_units_satisfied()`
	def __unit_covered(self, detail: dict[str, Any], index: dict[str, Any], parent_id: str | None, *, allow_design_proxy: bool) -> str | None:
		from Df.Harness.Arch.AuditReportReceiptLedger import AuditReportReceiptLedger
		is_aud = AuditReportReceiptLedger.is_audit_heading(str(detail.get('heading') or ''))
		if is_aud and AuditReportReceiptLedger.covers_unit(detail, index, parent_id, self.__roots):
			r: str | None = 'audit'
		elif allow_design_proxy and ((not is_aud) or bool(SpecValidator.extract_specs(str(detail.get('text') or '')))):
			from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
			r = 'design' if DesignProxyEvaluator.response_unit_satisfied_by_design(detail, index, parent_id, self.__roots, workspace_root=self.__workspace_root) else None
		else:
			r = None
		return r
