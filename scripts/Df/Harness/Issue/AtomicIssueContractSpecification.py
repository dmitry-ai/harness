# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import json
import re
# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
class AtomicIssueContractSpecification:
	ALLOWED_SCOPE_KINDS = frozenset({'executable_code', 'normative_rule', 'test_refactor', 'xref_or_comment_sync'})
	MIN_INVARIANT_CHARS = 15
	__ATX_RE = re.compile(r'^ {0,3}#{1,6}[ \t]+')
	__BACKTICK_RE = re.compile(r'`([^`\r\n]+)`')
	__BULLET_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+(.+?)\s*$')
	__DECOMP_SCOPE_RE = re.compile(r'(?im)^\s*(?:[-*+]\s+)?(?:\*\*|__)?scope\s+kind(?:\*\*|__)?\s*:\s*(?:\*\*|__|`)?parent_epic(?:\*\*|__|`)?(?:\s|$)')
	__DECOMP_STATUS_RE = re.compile(r'(?im)^\s*(?:[-*+]\s+)?(?:\*\*|__)?status(?:\*\*|__)?\s*:\s*(?:\*\*|__|`)?decomposition_required(?:\*\*|__|`)?(?:\s|$)')
	__FENCE_OPEN_RE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
	# 2026-12-28
	# "Allow Emergency Mode metadata key in AtomicIssueContractSpecification":
	# https://github.com/dmitry-ai/harness/issues/1175
	# 2026-12-30
	# "Allow Freestyle Mode metadata key in AtomicIssueContractSpecification":
	# https://github.com/dmitry-ai/harness/issues/1308
	__HARNESS_META_KEYS = frozenset({'Agent', 'Artifacts', 'Aspect Policy', 'Clarifications', 'Emergency Mode', 'Freestyle Mode', 'Issue', 'Issues', 'Journal', 'Lite Override', 'Project', 'Time', 'Trace'})
	__INVARIANT_RE = re.compile(r'^\s*(?:[-*+]\s+)?(?:\*\*|__)?acceptance\s+invariant(?:\*\*|__)?\s*:\s*(.*)$', re.I)
	__LEADING_META_RE = re.compile(r'^```json[ \t]*\r?\n([\s\S]*?)\r?\n```[ \t]*(?:\r?\n\r?\n|\r?\n|$)')
	__LINK_PATH_RE = re.compile(r'\[[^\]\r\n]+\]\(<?https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/blob/[^/\s#)]+/([^#\s)>]+)(?:#[^)\s>]*)?>?\)', re.I)
	__SCOPE_KIND_RE = re.compile(r'^\s*(?:[-*+]\s+)?(?:\*\*|__)?scope\s+kind(?:\*\*|__)?\s*:\s*(.+?)\s*$', re.I)
	__TARGET_SLICE_RE = re.compile(r'^\s*(?:[-*+]\s+)?(?:\*\*|__)?target\s+slice(?:\*\*|__)?\s*:\s*(.+?)\s*$', re.I)
	__WAIVE_ASPECTS = ('exec5.issue_atomic_scope', 'gate.arch_audit')
	__WAIVE_SURFACES = ('any', 'code_file', 'markdown_file')
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.__has_fenced_decomposition()`
	@classmethod
	def __extract_json_fences(cls, text: str) -> list[str]:
		blocks, buf, marker, width, is_json = ([], [], '', 0, False)
		for _, raw, fenced in dfh_mask_fenced_lines(text):
			if not fenced:
				continue
			if not marker:
				m = cls.__FENCE_OPEN_RE.match(raw)
				if None is not m:
					marker, width, is_json = (m.group(1)[0], len(m.group(1)), 'json' == m.group(2).strip().lower())
			elif re.match(rf'^ {{0,3}}{re.escape(marker)}{{{width},}}[ \t]*$', raw):
				if is_json:
					blocks.append('\n'.join(buf))
				buf, marker, width, is_json = ([], '', 0, False)
			elif is_json:
				buf.append(raw)
		return blocks
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.parse_leaf_passport()`
	@classmethod
	def __extract_targets(cls, raw_val: str) -> list[str]:
		raws = [*cls.__LINK_PATH_RE.findall(raw_val), *cls.__BACKTICK_RE.findall(raw_val)]
		if not raws:
			raws = [part.strip() for part in re.split(r'[,;]', raw_val) if part.strip()]
		out: list[str] = []
		for tok in raws:
			rel = cls.__norm_rel(tok)
			if rel and rel not in out:
				out.append(rel)
		return out
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.is_decomposition_required_text()`
	@classmethod
	def __has_fenced_decomposition(cls, text: str) -> bool:
		r = False
		for body in cls.__extract_json_fences(text):
			try:
				obj = json.loads(body)
			except ValueError:
				obj = None
			if isinstance(obj, dict) and cls.__is_decomp_mapping(obj):
				r = True
				break
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.__has_fenced_decomposition()`
	# @used-by :meth:`AtomicIssueContractSpecification.is_decomposition_required_record()`
	@staticmethod
	def __is_decomp_mapping(obj: Mapping[str, Any]) -> bool:
		mode = str(obj.get('mode') or obj.get('Mode') or obj.get('status') or obj.get('Status') or '').strip().lower()
		sk = str(obj.get('scope_kind') or obj.get('Scope Kind') or '').strip().lower()
		return 'decomposition_required' == mode or 'parent_epic' == sk
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	@classmethod
	def __is_exempt_parent(cls, clean: str, is_parent: bool) -> bool:
		if not is_parent:
			r = False
		elif cls.is_decomposition_required_text(clean):
			r = True
		else:
			from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
			r = TriageIssuePolicy.is_design_draft_text(clean) or TriageIssuePolicy.is_triage_only_text(clean)
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.__extract_targets()`
	# @used-by :meth:`AtomicIssueContractSpecification.__prod_unit_count()`
	@staticmethod
	def __norm_rel(raw: str) -> str:
		return str(raw or '').strip().strip('`*_').replace('\\', '/').lstrip('./')
	# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
	# @used-by :meth:`AtomicIssueContractSpecification.is_scope_waived()`
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	@classmethod
	def __policy_waives(cls, pol: Any) -> bool:
		return None is not pol and (pol.is_unrestricted() or any((pol.grants_aspect(aid, surf) for aid in cls.__WAIVE_ASPECTS for surf in cls.__WAIVE_SURFACES)))
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.__validate_target_slice()`
	@classmethod
	def __prod_unit_count(cls, targets: Sequence[str], repo: Path | str | None) -> int:
		prod = [p for raw in targets if (p := cls.__norm_rel(raw)) and 'production' == CodeClassifier(p).classify()]
		if not prod:
			r = 0
		elif None is not repo and Path(repo).is_dir():
			r = WorktreeAuditPolicy.logical_unit_count(Path(repo), prod)
		else:
			r = len(set(prod))
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.parse_leaf_passport()`
	@classmethod
	def __scan_invariant_bullets(cls, lines: Sequence[str], start: int) -> int:
		cnt = 0
		for raw in lines[start:]:
			s = raw.strip()
			if not s or cls.__ATX_RE.match(raw) or cls.__SCOPE_KIND_RE.match(raw) or cls.__TARGET_SLICE_RE.match(raw) or cls.__INVARIANT_RE.match(raw):
				break
			if None is not cls.__BULLET_RE.match(raw):
				cnt += 1
		return cnt
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	@classmethod
	def __validate_invariant(cls, invs: Sequence[str], bullets: int) -> list[dict[str, str]]:
		r: list[dict[str, str]] = []
		if not invs:
			r.append({'code': 'MISSING_ATOMIC_ISSUE_PASSPORT', 'message': 'Leaf issue must declare a single Acceptance Invariant line.'})
		elif 1 < len(invs) or 1 < bullets:
			r.append({'code': 'INVALID_ATOMIC_ISSUE_PASSPORT', 'message': 'Leaf issue must declare a single Acceptance Invariant rather than multiple invariants.'})
		elif cls.MIN_INVARIANT_CHARS > len(invs[0].strip()):
			r.append({'code': 'INVALID_ATOMIC_ISSUE_PASSPORT', 'message': f'Acceptance Invariant must contain at least {cls.MIN_INVARIANT_CHARS} characters.'})
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	@classmethod
	def __validate_scope_kind(cls, kinds: Sequence[str]) -> list[dict[str, str]]:
		r: list[dict[str, str]] = []
		if not kinds:
			r.append({'code': 'MISSING_ATOMIC_ISSUE_PASSPORT', 'message': 'Leaf issue must declare Scope Kind (executable_code|normative_rule|test_refactor|xref_or_comment_sync).'})
		elif 1 < len(kinds) or kinds[0] not in cls.ALLOWED_SCOPE_KINDS:
			r.append({'code': 'INVALID_ATOMIC_ISSUE_PASSPORT', 'message': f"Scope Kind must be a single allowed value ({', '.join(sorted(cls.ALLOWED_SCOPE_KINDS))})."})
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	@classmethod
	def __validate_target_slice(cls, targets: Sequence[str], repo: Path | str | None) -> list[dict[str, str]]:
		r: list[dict[str, str]] = []
		limit = WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES
		if not targets:
			r.append({'code': 'MISSING_ATOMIC_ISSUE_PASSPORT', 'message': 'Leaf issue must declare Target Slice with at least one target file path.'})
		elif limit < (cnt := cls.__prod_unit_count(targets, repo)):
			r.append({'code': 'INVALID_ATOMIC_ISSUE_PASSPORT', 'message': f'Target Slice declares {cnt}/{limit} logical production units, exceeding WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES.'})
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.is_decomposition_required_record()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__is_architectural_parent()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__is_governed_workspace()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.check_not_planned_overlap()`
	@classmethod
	def is_decomposition_required_record(cls, record: Mapping[str, Any] | None) -> bool:
		if not isinstance(record, Mapping):
			r = False
		else:
			iss = record.get('issue') if isinstance(record.get('issue'), Mapping) else record
			r = cls.__is_decomp_mapping(record) or cls.__is_decomp_mapping(iss) or cls.is_decomposition_required_text(str(iss.get('body') or ''))
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.__is_exempt_parent()`
	# @used-by :meth:`AtomicIssueContractSpecification.is_decomposition_required_record()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck.Exec5IssueAtomicScopeCheck.evaluate()`
	# @used-by tests/61–80/76.py::T76::t4
	@classmethod
	def is_decomposition_required_text(cls, text: str | None) -> bool:
		clean = cls.strip_leading_metadata(text)
		low = clean.lower()
		if 'decomposition_required' not in low and 'parent_epic' not in low:
			r = False
		else:
			unmasked = '\n'.join((raw for _, raw, fenced in dfh_mask_fenced_lines(clean) if not fenced))
			r = bool(cls.__DECOMP_STATUS_RE.search(unmasked) or cls.__DECOMP_SCOPE_RE.search(unmasked)) or cls.__has_fenced_decomposition(clean)
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__verify_direct_parent_commit()`
	@classmethod
	def is_scope_waived(cls, root: Path | str | None, repo: Path | str | None=None, conversation_id: str | None=None) -> bool:
		bases = [Path(b) for b in (root, repo) if None is not b and str(b).strip()]
		r = False
		for base in dict.fromkeys(bases):
			# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
			if cls.__policy_waives(StageAdapter.resolve_live_policy(base, conversation_id=conversation_id)):
				r = True
				break
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__is_non_architectural_child()`
	@classmethod
	def parse_leaf_passport(cls, body: str | None) -> dict[str, Any]:
		clean = cls.strip_leading_metadata(body)
		lines = [raw for _, raw, fenced in dfh_mask_fenced_lines(clean) if not fenced]
		kinds, targets, invs, bullets = ([], [], [], 0)
		for idx, raw in enumerate(lines):
			if None is not (mk := cls.__SCOPE_KIND_RE.match(raw)):
				kinds.append(mk.group(1).strip().strip('`*_').lower())
			elif None is not (mt := cls.__TARGET_SLICE_RE.match(raw)):
				targets.extend((t for t in cls.__extract_targets(mt.group(1)) if t not in targets))
			elif None is not (mi := cls.__INVARIANT_RE.match(raw)):
				invs.append(mi.group(1).strip().strip('`*_'))
				bullets += cls.__scan_invariant_bullets(lines, idx + 1)
		return {'invariant_bullets': bullets, 'invariants': invs, 'scope_kinds': kinds, 'targets': targets}
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`AtomicIssueContractSpecification.is_decomposition_required_text()`
	# @used-by :meth:`AtomicIssueContractSpecification.parse_leaf_passport()`
	# @used-by :meth:`AtomicIssueContractSpecification.validate_leaf_passport()`
	# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.build_prompt()`
	# @used-by tests/61–80/76.py::T76::t1
	# @used-by tests/61–80/76.py::T76::t7
	# @used-by tests/61–80/76.py::T76::t8
	@classmethod
	def strip_leading_metadata(cls, body: str | None) -> str:
		raw = body or ''
		m = cls.__LEADING_META_RE.match(raw) if raw.startswith('```json') else None
		r = raw
		if None is not m:
			try:
				obj = json.loads(m.group(1))
			except ValueError:
				obj = None
			if isinstance(obj, dict) and obj and set(obj).issubset(cls.__HARNESS_META_KEYS) and any((k in obj for k in ('Agent', 'Issue', 'Journal', 'Project', 'Time', 'Trace'))):
				r = raw[m.end():].lstrip('\r\n')
		return r
	# 2026-12-27 "Implement AtomicIssueContractSpecification and decomposition_required parent commit lock": https://github.com/dmitry-ai/harness/issues/1050
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck.Exec5IssueAtomicScopeCheck.evaluate()`
	# @used-by tests/61–80/76.py::T76::t1
	# @used-by tests/61–80/76.py::T76::t2
	# @used-by tests/61–80/76.py::T76::t3
	# @used-by tests/61–80/76.py::T76::t4
	# @used-by tests/81–100/82.py::T82::t2
	@classmethod
	def validate_leaf_passport(cls, body: str | None, ctx: Mapping[str, Any] | None=None) -> list[dict[str, str]]:
		c = ctx if isinstance(ctx, Mapping) else {}
		clean = cls.strip_leading_metadata(body)
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		waived = cls.__policy_waives(c['policy']) if None is not c.get('policy') else cls.is_scope_waived(c.get('project_root'), c.get('repo'), c.get('conversation_id'))
		if cls.__is_exempt_parent(clean, bool(c.get('is_parent'))) or waived:
			r: list[dict[str, str]] = []
		else:
			parsed = cls.parse_leaf_passport(clean)
			r = cls.__validate_scope_kind(parsed['scope_kinds']) + cls.__validate_target_slice(parsed['targets'], c.get('repo')) + cls.__validate_invariant(parsed['invariants'], parsed['invariant_bullets'])
		return r