# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.shell import dfh_parse_issue_url
import json
import re
# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
class SubtaskSliceSpecification:
	__ATX_RE = re.compile(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*$')
	__BACKTICK_RE = re.compile(r'`([^`\r\n]+)`')
	__BIND_RE = re.compile(r'(?im)^\s*(?:[-*+]\s+)?(?:\*\*|__)?slice(?:\*\*|__)?\s*:\s*`?([A-Za-z0-9_.-]+)`?(?:\s|$)')
	__CODE_EXTS = ('.cs', '.go', '.java', '.js', '.mjs', '.php', '.ps1', '.py', '.rs', '.sh', '.ts')
	__ISSUE_REF_RE = re.compile(r'(?:(?<![A-Za-z0-9_/])#(\d+)\b|https://github\.com/[^/\s]+/[^/\s]+/issues/(\d+)\b)')
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	__LABEL_RE = re.compile(r'^(?:\*\*|__)?`?([A-Za-z][A-Za-z0-9_.-]*)`?(?:\*\*|__)?(?:\s*(?:\[\s*parallel\s*\]|\(\s*parallel\s*\)))?\s*[:\u2014\u2013-]', re.I)
	__LINK_PATH_RE = re.compile(r'\[[^\]\r\n]+\]\(<?https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/blob/[^/\s#)]+/([^#\s)>]+)(?:#[^)\s>]*)?>?\)', re.I)
	# 2026-12-29
	# "Merge nested Markdown bullets in SubtaskSliceSpecification slice extraction":
	# https://github.com/dmitry-ai/harness/issues/1260
	__LIST_ITEM_RE = re.compile(r'^([ \t]*)(?:[-*+]|\d+[.)])\s+(.+?)\s*$')
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	__PARALLEL_RE = re.compile(r'(?i)(?:\[\s*parallel\s*\]|\(\s*parallel\s*\))')
	__SLICE_HEAD_RE = re.compile(r'(?i)^(?:\d+(?:\.\d+)*\.?\s+)?(?:subtask|parallel)\s+slices\b')
	__WAIVE_ASPECTS = ('exec5.issue_atomic_scope', 'gate.arch_audit')
	__WAIVE_SURFACES = ('any', 'code_file', 'markdown_file')
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__resolve_bound_slice()`
	@staticmethod
	def __active_child_refs(active_urls: Sequence[str], design_url: str) -> list[tuple[str, int]]:
		norm_des = design_url.strip().lower()
		des_parsed = dfh_parse_issue_url(norm_des) if norm_des else None
		out: list[tuple[str, int]] = []
		for raw in active_urls or ():
			u = str(raw or '').strip()
			parsed = dfh_parse_issue_url(u) if u and u.lower() != norm_des else None
			if None is not parsed and (None is des_parsed or parsed[1] != des_parsed[1]) and parsed not in out:
				out.append(parsed)
		return out
	# 2026-12-29
	# "Merge nested Markdown bullets in SubtaskSliceSpecification slice extraction":
	# https://github.com/dmitry-ai/harness/issues/1260
	# @used-by :meth:`SubtaskSliceSpecification.__extract_slice_lines()`
	@staticmethod
	def __append_slice_item(out: list[str], top_indent: int | None, m_item: re.Match[str]) -> int:
		indent = len(m_item.group(1).expandtabs(4))
		if out and None is not top_indent and indent > top_indent:
			out[-1] = f'{out[-1]} {m_item.group(2)}'
			r = top_indent
		else:
			out.append(m_item.group(2))
			r = indent
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.parse_slices()`
	@classmethod
	def __extract_prod_paths(cls, line: str) -> tuple[str, ...]:
		raws = [*cls.__LINK_PATH_RE.findall(line), *cls.__BACKTICK_RE.findall(line)]
		found: list[str] = []
		for tok in raws:
			rel = cls.__norm_rel(tok)
			if rel and ('/' in rel or rel.lower().endswith(cls.__CODE_EXTS)) and 'production' == CodeClassifier(rel).classify() and rel not in found:
				found.append(rel)
		return tuple(found)
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.parse_slices()`
	@classmethod
	def __extract_slice_lines(cls, spec_text: str | None) -> list[str]:
		out: list[str] = []
		sec_lvl: int | None = None
		# 2026-12-29
		# "Merge nested Markdown bullets in SubtaskSliceSpecification slice extraction":
		# https://github.com/dmitry-ai/harness/issues/1260
		top_indent: int | None = None
		for _, raw, fenced in dfh_mask_fenced_lines(spec_text or ''):
			if fenced:
				continue
			if None is not (m_hd := cls.__ATX_RE.match(raw)):
				lvl = len(m_hd.group(1))
				if None is not sec_lvl and lvl <= sec_lvl:
					break
				if None is sec_lvl and cls.__SLICE_HEAD_RE.match(m_hd.group(2).strip()):
					sec_lvl = lvl
			elif None is not sec_lvl and None is not (m_item := cls.__LIST_ITEM_RE.match(raw)):
				top_indent = cls.__append_slice_item(out, top_indent, m_item)
		return out
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__resolve_bound_slice()`
	@staticmethod
	def __load_issue_body(slug: str, num: int, roots: Sequence[Path], repo: Path | None) -> str:
		cands = [repo] if None is not repo else []
		r = ''
		for rt in roots:
			for ev_p in EvidenceWorkspace.evidence_issue_files(rt, slug, f'issue-{num}.json', candidate_repos=cands):
				try:
					data = json.loads(ev_p.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					data = None
				if isinstance(data, dict):
					iss = data.get('issue') if isinstance(data.get('issue'), dict) else data
					r = str(iss.get('body') or '')
					break
			if r:
				break
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.check_membership()`
	@classmethod
	def __match_slices(cls, slices: Sequence[Mapping[str, Any]], prod_rels: Sequence[str], ctx: Mapping[str, Any]) -> str | None:
		ov = cls.__oversized_slot_error(slices, ctx.get('repo'))
		if None is not ov:
			r: str | None = ov
		elif None is not (bound := cls.__resolve_bound_slice(slices, ctx)):
			out = [rel for rel in prod_rels if not cls.__path_covered(rel, bound['paths'])]
			r = f"ARCH-AUDIT-GATE (CROSS_SLICE_BUNDLING_DETECTED): Diff file(s) ({', '.join(out[:6])}) lie outside bound subtask slice {bound['id']} ({', '.join(bound['paths'][:6])})." if out else None
		else:
			covered = any((cls.__slot_covers_all(prod_rels, s['paths']) for s in slices))
			r = None if covered else f"ARCH-AUDIT-GATE (CROSS_SLICE_BUNDLING_DETECTED): Diff ({', '.join(prod_rels[:6])}) spans multiple or undeclared parent subtask slices."
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__extract_prod_paths()`
	# @used-by :meth:`SubtaskSliceSpecification.__path_covered()`
	# @used-by :meth:`SubtaskSliceSpecification.__prod_rels()`
	# @used-by :meth:`SubtaskSliceSpecification.slot_unit_count()`
	@staticmethod
	def __norm_rel(raw: str) -> str:
		return str(raw or '').strip().replace('\\', '/').lstrip('./')
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__match_slices()`
	@classmethod
	def __oversized_slot_error(cls, slices: Sequence[Mapping[str, Any]], repo: Path | None) -> str | None:
		r: str | None = None
		limit = WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES
		for sl in slices:
			cnt = cls.slot_unit_count(sl['paths'], repo)
			if limit < cnt:
				r = f"ARCH-AUDIT-GATE (CROSS_SLICE_BUNDLING_DETECTED): Subtask slice {sl['id']} declares {cnt}/{limit} logical production units, exceeding WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES."
				break
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__match_slices()`
	# @used-by :meth:`SubtaskSliceSpecification.__paths_disjoint()`
	# @used-by :meth:`SubtaskSliceSpecification.__slot_covers_all()`
	@classmethod
	def __path_covered(cls, rel: str, slot_paths: Sequence[str]) -> bool:
		norm = cls.__norm_rel(rel)
		return any((norm == tok or norm.endswith('/' + tok) or tok.endswith('/' + norm) for tok in slot_paths))
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.check_membership()`
	@classmethod
	def __prod_rels(cls, changed_rels: Sequence[str]) -> list[str]:
		return sorted({n for raw in (changed_rels or ()) if (n := cls.__norm_rel(raw)) and 'production' == CodeClassifier(n).classify()})
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__match_slices()`
	@classmethod
	def __resolve_bound_slice(cls, slices: Sequence[Mapping[str, Any]], ctx: Mapping[str, Any]) -> Mapping[str, Any] | None:
		refs = cls.__active_child_refs(ctx.get('active_urls') or (), str(ctx.get('design_issue_url') or ''))
		roots = tuple(ctx.get('roots') or ())
		repo = ctx.get('repo')
		by_id = {str(s['id']).casefold(): s for s in slices}
		r: Mapping[str, Any] | None = None
		for slug, num in refs:
			hit = next((s for s in slices if num in s['issue_nums']), None)
			if None is hit and roots:
				bid = cls.extract_child_slice_binding(cls.__load_issue_body(slug, num, roots, repo))
				hit = by_id.get(bid.casefold()) if None is not bid else None
			if None is not hit:
				r = hit
				break
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`SubtaskSliceSpecification.allows_parallel_siblings()`
	@classmethod
	def __paths_disjoint(cls, paths_a: Sequence[str], paths_b: Sequence[str]) -> bool:
		return not any((cls.__path_covered(pa, paths_b) or cls.__path_covered(pb, paths_a) for pa in paths_a for pb in paths_b))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`SubtaskSliceSpecification.allows_parallel_siblings()`
	@classmethod
	def __resolve_sibling_slice(cls, slices: Sequence[Mapping[str, Any]], by_id: Mapping[str, Mapping[str, Any]], sib: Mapping[str, Any]) -> Mapping[str, Any] | None:
		num = sib.get('number')
		hit = next((s for s in slices if isinstance(num, int) and num in s['issue_nums']), None)
		if None is hit:
			bid = cls.extract_child_slice_binding(str(sib.get('body') or ''))
			hit = by_id.get(bid.casefold()) if None is not bid else None
		return hit
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__match_slices()`
	@classmethod
	def __slot_covers_all(cls, prod_rels: Sequence[str], slot_paths: Sequence[str]) -> bool:
		return all((cls.__path_covered(rel, slot_paths) for rel in prod_rels))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__enforce_sibling_cap()`
	# @used-by tests/101–120/114.py::T114::t5
	@classmethod
	def allows_parallel_siblings(cls, spec_text: str | None, open_siblings: Sequence[Mapping[str, Any]], child_body: str | None) -> bool:
		slices = cls.parse_slices(spec_text)
		by_id = {str(s['id']).casefold(): s for s in slices}
		cbid = cls.extract_child_slice_binding(child_body)
		c_sl = by_id.get(cbid.casefold()) if None is not cbid else None
		if 2 > len(slices) or (not open_siblings) or None is c_sl or (not c_sl.get('parallel')):
			r = False
		else:
			sib_sls = [cls.__resolve_sibling_slice(slices, by_id, sib) for sib in open_siblings]
			if any((None is s or (not s.get('parallel')) or s['id'] == c_sl['id'] for s in sib_sls)):
				r = False
			else:
				group = [c_sl, *(s for s in sib_sls if None is not s)]
				r = all((cls.__paths_disjoint(group[i]['paths'], group[j]['paths']) for i in range(len(group)) for j in range(i + 1, len(group))))
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__design_mismatch_reason()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__first_slice_error()`
	# @used-by tests/61–80/75.py::T75::t1
	# @used-by tests/61–80/75.py::T75::t11
	# @used-by tests/61–80/75.py::T75::t2
	# @used-by tests/61–80/75.py::T75::t3
	@classmethod
	def check_membership(cls, spec_text: str | None, changed_rels: Sequence[str], ctx: Mapping[str, Any] | None=None) -> str | None:
		c = ctx if isinstance(ctx, Mapping) else {}
		prod_rels = cls.__prod_rels(changed_rels)
		slices = cls.parse_slices(spec_text) if prod_rels else []
		if (not slices) or cls.is_waived(c.get('repo'), tuple(c.get('roots') or ()), c.get('conversation_id')):
			r: str | None = None
		else:
			r = cls.__match_slices(slices, prod_rels, c)
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__resolve_bound_slice()`
	# @used-by :meth:`SubtaskSliceSpecification.__resolve_sibling_slice()`
	# @used-by :meth:`SubtaskSliceSpecification.allows_parallel_siblings()`
	@classmethod
	def extract_child_slice_binding(cls, body: str | None) -> str | None:
		clean = '\n'.join((raw for _, raw, fenced in dfh_mask_fenced_lines(body or '') if not fenced))
		m = cls.__BIND_RE.search(clean)
		return m.group(1).strip() if None is not m else None
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__should_enforce()`
	# @used-by :meth:`SubtaskSliceSpecification.check_membership()`
	@classmethod
	def is_waived(cls, repo: Path | None, roots: Sequence[Path]=(), conversation_id: str | None=None) -> bool:
		bases = [b for b in (*roots, repo) if None is not b]
		r = False
		for base in dict.fromkeys(bases):
			pol = StageAdapter.resolve_live_policy(base, conversation_id=conversation_id)
			if pol.is_unrestricted() or any((pol.grants_aspect(aid, surf) for aid in cls.__WAIVE_ASPECTS for surf in cls.__WAIVE_SURFACES)):
				r = True
				break
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.allows_parallel_siblings()`
	# @used-by :meth:`SubtaskSliceSpecification.check_membership()`
	# @used-by tests/101–120/114.py::T114::t5
	# @used-by tests/61–80/75.py::T75::t1
	# @used-by tests/61–80/75.py::T75::t11
	@classmethod
	def parse_slices(cls, spec_text: str | None) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		for idx, item in enumerate(cls.__extract_slice_lines(spec_text), 1):
			paths = cls.__extract_prod_paths(item)
			if paths:
				m_lbl = cls.__LABEL_RE.match(item)
				sid = m_lbl.group(1).strip() if None is not m_lbl else f'slot-{idx}'
				nums = frozenset((int(g1 or g2) for g1, g2 in cls.__ISSUE_REF_RE.findall(item)))
				# 2026-12-28
				# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
				# https://github.com/dmitry-ai/harness/issues/1168
				out.append({'id': sid, 'issue_nums': nums, 'parallel': bool(cls.__PARALLEL_RE.search(item)), 'paths': paths})
		return out
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`SubtaskSliceSpecification.__oversized_slot_error()`
	# @used-by tests/61–80/75.py::T75::t1
	@classmethod
	def slot_unit_count(cls, slot_paths: Sequence[str], repo: Path | None=None) -> int:
		norm = [n for raw in (slot_paths or ()) if (n := cls.__norm_rel(raw))]
		if None is not repo and Path(repo).is_dir():
			r = WorktreeAuditPolicy.logical_unit_count(Path(repo), norm)
		else:
			r = len(set(norm))
		return r
