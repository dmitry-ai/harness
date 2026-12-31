# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
import re
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Arch.SubtaskSliceSpecification import SubtaskSliceSpecification
from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.shell import dfh_parse_issue_url
# 2026-12-28
# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
# https://github.com/dmitry-ai/harness/issues/1168
class ChildCreatePolicySpecification:
	__GENERIC_FILENAMES = frozenset({'__init__.py', '__main__.py', 'conftest.py', 'index.js', 'index.ts', 'main.py', 'setup.py'})
	__NON_ARCH_SCOPE_KINDS = frozenset({'normative_rule', 'test_refactor', 'xref_or_comment_sync'})
	# 2026-12-31
	# "Allow self-repair child attachment under open approved parent epics":
	# https://github.com/dmitry-ai/harness/issues/1598
	__SELF_REPAIR_RE = re.compile(r'(?im)^\s*(?:[-*+]\s+)?(?:\*\*|__)?(?:self-repair\s*:\s*`?true`?|scope\s+kind\s*:\s*`?self_repair`?)[ \t\r]*$')
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__enforce_child_policy()`
	@classmethod
	def __approved_design_entry(cls, merged_idx: Mapping[str, Any], parent_url: str) -> Mapping[str, Any] | None:
		low = parent_url.strip().lower()
		return next((v for v in (merged_idx.get('approved_subjects') or {}).values() if isinstance(v, Mapping) and 'design' == v.get('kind') and str(v.get('issue_url') or '').strip().lower() == low), None)
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__enforce_sibling_cap()`
	@staticmethod
	def __approved_design_spec(entry: Mapping[str, Any], roots: Sequence[Path], fallback_body: str) -> str:
		pkg_rel = str(entry.get('package') or '').strip()
		spec = ''
		if pkg_rel:
			for rt in roots:
				p = Path(pkg_rel) if Path(pkg_rel).is_absolute() else rt / pkg_rel
				if p.is_file() and (not dfh_is_linked(p)):
					try:
						obj = json.loads(p.read_text(encoding='utf-8'))
						if isinstance(obj, Mapping) and str(obj.get('spec_text') or '').strip():
							spec = str(obj['spec_text'])
							break
					except (OSError, ValueError):
						continue
		return spec if spec else fallback_body
	# 2026-12-31
	# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
	# https://github.com/dmitry-ai/harness/issues/1525
	# @used-by :meth:`ChildCreatePolicySpecification.__unfulfilled_hits()`
	@classmethod
	def __completed_sibling_texts(cls, ctx: Mapping[str, Any], parent_num: int) -> list[tuple[int, str]]:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		ws = EvidenceWorkspace()
		sibs = ws.find_tracked_child_issues(ctx['repo'], parent_num, project_root=ctx['eff_proj'], code_repo=ctx['code_repo'])
		bad = ('duplicate', 'not_planned')
		return [(int(s['number']), cls.__sibling_issue_text(ws, ctx, int(s['number']))) for s in sibs if 'closed' == s.get('state') and str(s.get('state_reason') or '').strip().lower() not in bad]
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.verify_and_persist_parent()`
	@classmethod
	def __enforce_child_policy(cls, parent: Mapping[str, Any], req: Mapping[str, Any]) -> None:
		repo, pnum = (str(req['repo']), int(req['parent_number']))
		roots_info = cls.__resolve_roots(req)
		if cls.__should_enforce(parent, req, roots_info):
			eff_root, code_repo, roots = roots_info
			merged_idx, idx_roots = cls.__load_merged_index(eff_root, code_repo, repo)
			parent_url = f'https://github.com/{repo}/issues/{pnum}'
			entry = cls.__approved_design_entry(merged_idx, parent_url)
			if None is entry:
				raise ValueError(f'EXEC-5 / ARCH-2 PARENT_DESIGN_FIRST: Parent issue #{pnum} in {repo} lacks an APPROVED design receipt in arch-reviews/index.json; run arch-prepare --kind design and arch-record-review before creating or linking architectural child subtasks.')
			cls.__enforce_sibling_cap(parent, entry, req, (*idx_roots, *roots))
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__enforce_child_policy()`
	@classmethod
	def __enforce_sibling_cap(cls, parent: Mapping[str, Any], entry: Mapping[str, Any], req: Mapping[str, Any], roots: Sequence[Path]) -> None:
		repo, pnum, self_num = (str(req['repo']), int(req['parent_number']), req.get('self_number'))
		raw_sibs = req['workspace'].find_tracked_child_issues(repo, pnum, project_root=req.get('project_root'), code_repo=req.get('repo_root'))
		open_sibs = [s for s in raw_sibs if 'closed' != str(s.get('state') or '').strip().lower() and (None is self_num or int(self_num) != s.get('number'))]
		# 2026-12-31
		# "Allow self-repair child attachment under open approved parent epics":
		# https://github.com/dmitry-ai/harness/issues/1598
		if open_sibs and (not cls.__SELF_REPAIR_RE.search(str(req.get('child_body') or ''))):
			spec_txt = cls.__approved_design_spec(entry, roots, str(parent.get('body') or ''))
			hydrated = [{**s, 'body': str((cls.__load_cached_parent_issue({**req, 'parent_number': int(s['number'])}) or {}).get('body') or '')} if not s.get('body') and s.get('number') else s for s in open_sibs]
			if not SubtaskSliceSpecification.allows_parallel_siblings(spec_txt, hydrated, req.get('child_body')):
				nums = ', '.join((f"#{s['number']}" for s in open_sibs[:5] if s.get('number')))
				raise ValueError(f'EXEC-5 / SEQUENTIAL_SIBLING_CAP: Parent issue #{pnum} in {repo} already has open child subtask(s) ({nums}); close them first or declare disjoint [parallel] slices in the approved parent design.')
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__should_enforce()`
	@staticmethod
	def __is_architectural_parent(parent: Mapping[str, Any], repo: str, eff_root: Path | None) -> bool:
		pbody = str(parent.get('body') or '')
		if AtomicIssueContractSpecification.is_decomposition_required_record(parent) or TriageIssuePolicy.has_architecture_section(pbody):
			r = True
		else:
			r = bool(TriggerClassifier().classify_markdown(pbody, is_issue=True, is_parent_issue=True, repo=repo, workspace_root=eff_root).get('triggered'))
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__should_enforce()`
	@staticmethod
	def __is_governed_workspace(parent: Mapping[str, Any], eff_root: Path | None, code_repo: Path | None) -> bool:
		pbody = str(parent.get('body') or '')
		if AtomicIssueContractSpecification.is_decomposition_required_record(parent) or TriageIssuePolicy.has_architecture_section(pbody):
			r = True
		elif None is eff_root and None is code_repo:
			r = False
		else:
			anchor = eff_root if None is not eff_root else code_repo
			assert None is not anchor
			has_local = any(((rt / 'rules/12-architecture.md').is_file() or ReviewIndexRepository.index_path(rt).is_file() for rt in (eff_root, code_repo) if None is not rt))
			r = (not RepoOwnerResolver.is_in_tempdir(anchor)) or has_local
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__should_enforce()`
	@classmethod
	def __is_non_architectural_child(cls, child_body: str | None) -> bool:
		body = str(child_body or '').strip()
		if not body:
			r = False
		else:
			parsed = AtomicIssueContractSpecification.parse_leaf_passport(body)
			kinds = [str(k).strip().lower() for k in (parsed.get('scope_kinds') or ()) if str(k).strip()]
			targets = (*((parsed.get('targets') or ())), *SymbolContractVerifier.extract_code_paths(body))
			has_prod = any(('production' == CodeClassifier(str(t)).classify() for t in targets if t))
			r = bool(kinds) and all((k in cls.__NON_ARCH_SCOPE_KINDS for k in kinds)) and (not has_prod)
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__enforce_sibling_cap()`
	# @used-by :meth:`ChildCreatePolicySpecification.verify_and_persist_parent()`
	@staticmethod
	def __load_cached_parent_issue(req: Mapping[str, Any]) -> dict[str, Any] | None:
		ws, repo, pnum = (req['workspace'], str(req['repo']), int(req['parent_number']))
		r, safe_repo = (None, repo.replace('/', '__'))
		for gh_root, _ in ws.resolve_issue_targets(req.get('source_files') or [], repo, project_root=req.get('project_root')):
			cand = gh_root / safe_repo / f'issue-{pnum}.json'
			if cand.is_file():
				try:
					loaded = json.loads(cand.read_text(encoding='utf-8'))
					if isinstance(loaded, dict) and (loaded.get('html_url') or loaded.get('url')):
						r = loaded.get('issue') if isinstance(loaded.get('issue'), dict) else loaded
						break
				except (OSError, ValueError):
					continue
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__enforce_child_policy()`
	@staticmethod
	def __load_merged_index(eff_root: Path | None, code_repo: Path | None, repo: str) -> tuple[dict[str, Any], list[Path]]:
		cands: list[Path] = []
		if None is not eff_root and RepoOwnerResolver.is_in_tempdir(eff_root):
			cands.extend(RepoOwnerResolver.index_paths_for_root(eff_root))
			if None is not code_repo and code_repo != eff_root:
				cands.extend(RepoOwnerResolver.index_paths_for_root(code_repo))
		elif None is not eff_root:
			try:
				store = ReviewStorageRouter.resolve_storage_root(eff_root, code_repo, kind='design', issue_url=f'https://github.com/{repo}/issues/0')
				cands.extend(Enforcement.arch_index_paths(store, eff_root))
			except (OSError, ValueError):
				cands.extend(Enforcement.arch_index_paths(eff_root, code_repo))
		unlinked = list(dict.fromkeys((p for p in cands if not dfh_is_linked(p))))
		return Enforcement.load_merged_index(unlinked) if unlinked else ({}, [])
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.check_not_planned_overlap()`
	@classmethod
	def __match_slot_entry(cls, ctx: Mapping[str, Any], p_key: str, entries: Any) -> dict[str, Any] | None:
		from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
		eff_proj, repo, code_repo, text = (ctx['eff_proj'], ctx['repo'], ctx['code_repo'], ctx['text'])
		r: dict[str, Any] | None = None
		parsed = dfh_parse_issue_url(p_key)
		if None is not parsed and parsed[0].lower() == repo.lower() and ParentRequirementSpecification.parent_is_open_and_ready(([eff_proj], code_repo, ()), repo, parsed[1]):
			# 2026-12-31
			# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
			# https://github.com/dmitry-ai/harness/issues/1525
			hit = cls.__unfulfilled_hits(ctx, parsed[1], entries or ())
			if hit:
				r = {'ok': False, 'action': 'create', 'stage': 'pre_flight_parent_required', 'repo': repo, 'parent_url': p_key, 'required_parent': parsed[1], 'matched_modules': hit, 'error': f"EXEC-5 ISSUE-FIRST-GATE: New issue references module(s) ({', '.join(hit[:5])}) covered by active not_planned replacement slot under {p_key}; pass --parent {parsed[1]}."}
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__uncovered_entry_hits()`
	# @used-by :meth:`ChildCreatePolicySpecification.__unfulfilled_hits()`
	@classmethod
	def __matched_modules(cls, modules: Sequence[str], text: str) -> list[str]:
		text_low = text.replace('\\', '/').lower()
		hits: set[str] = set()
		for raw_mod in modules:
			mod = str(raw_mod or '').replace('\\', '/').strip()
			mod_low = mod.lower()
			name_low = Path(mod_low).name if mod_low else ''
			if mod_low and (mod_low in text_low or (name_low not in cls.__GENERIC_FILENAMES and None is not re.search(rf'(?<![a-z0-9_./-]){re.escape(name_low)}(?![a-z0-9_])', text_low))):
				hits.add(mod)
		return sorted(hits)
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__enforce_child_policy()`
	@staticmethod
	def __resolve_roots(req: Mapping[str, Any]) -> tuple[Path | None, Path | None, tuple[Path, ...]]:
		raw_proj, raw_repo = (req.get('project_root'), req.get('repo_root'))
		eff_root = Path(str(raw_proj)).resolve() if raw_proj else None
		code_repo = Path(str(raw_repo)).resolve() if raw_repo else None
		if None is eff_root and None is not code_repo:
			eff_root = code_repo
		roots = tuple(dict.fromkeys((p for p in (eff_root, code_repo) if None is not p)))
		return (eff_root, code_repo, roots)
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.check_not_planned_overlap()`
	@staticmethod
	def __select_unlinked_store(eff_root: Path, code_repo: Path | None, repo: str) -> tuple[Path | None, str | None]:
		r: tuple[Path | None, str | None] = (None, None)
		try:
			cand = eff_root if RepoOwnerResolver.is_in_tempdir(eff_root) else ReviewStorageRouter.resolve_storage_root(eff_root, code_repo, kind='code_diff', issue_url=f'https://github.com/{repo}/issues/0')
			for rt in (cand, eff_root) if cand != eff_root else (cand,):
				idx_p = ReviewIndexRepository.index_path(rt)
				if dfh_is_linked(rt) or dfh_is_linked(idx_p):
					r = (None, 'linked_path_refused')
					break
				if idx_p.is_file():
					r = (rt, None)
					break
		except (OSError, ValueError):
			r = (None, 'linked_path_refused')
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`ChildCreatePolicySpecification.__enforce_child_policy()`
	@classmethod
	def __should_enforce(cls, parent: Mapping[str, Any], req: Mapping[str, Any], roots_info: tuple[Path | None, Path | None, tuple[Path, ...]]) -> bool:
		eff_root, code_repo, roots = roots_info
		if not cls.__is_governed_workspace(parent, eff_root, code_repo) or SubtaskSliceSpecification.is_waived(code_repo, roots, req.get('conversation_id')):
			r = False
		else:
			r = cls.__is_architectural_parent(parent, str(req['repo']), eff_root) and (not cls.__is_non_architectural_child(req.get('child_body')))
		return r
	# 2026-12-31
	# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
	# https://github.com/dmitry-ai/harness/issues/1525
	# @used-by :meth:`ChildCreatePolicySpecification.__completed_sibling_texts()`
	@staticmethod
	def __sibling_issue_text(ws: Any, ctx: Mapping[str, Any], num: int) -> str:
		repo, code_repo, safe = (ctx['repo'], ctx['code_repo'], ctx['repo'].replace('/', '__'))
		targets = list(ws.resolve_issue_targets([], repo, project_root=ctx['eff_proj'], code_repo=code_repo))
		extra = ws.issue_target_for_path(Path(code_repo).resolve().parent) if None is not code_repo else None
		if None is not extra and (extra[0].resolve(), extra[1].resolve()) not in targets:
			targets.append((extra[0].resolve(), extra[1].resolve()))
		r = ''
		for gh_root, _ in targets:
			cand = gh_root / safe / f'issue-{num}.json'
			if cand.is_file():
				try:
					raw = json.loads(cand.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					raw = None
				iss = raw.get('issue') if isinstance(raw, dict) and isinstance(raw.get('issue'), dict) else raw
				if isinstance(iss, dict):
					r = f"{iss.get('title') or ''}\n{iss.get('body') or ''}".strip()
					break
		return r
	# 2026-12-31
	# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
	# https://github.com/dmitry-ai/harness/issues/1525
	# @used-by :meth:`ChildCreatePolicySpecification.__unfulfilled_hits()`
	@classmethod
	def __uncovered_entry_hits(cls, ent: Mapping[str, Any], hit: Sequence[str], done: Sequence[tuple[int, str]]) -> set[str]:
		ref = dfh_parse_issue_url(str(ent.get('issue_url') or ''))
		arch_num = ref[1] if None is not ref else 0
		covered = {m for n, txt in done if n > arch_num for m in cls.__matched_modules(hit, txt)}
		return {m for m in hit if m not in covered}
	# 2026-12-31
	# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
	# https://github.com/dmitry-ai/harness/issues/1525
	# @used-by :meth:`ChildCreatePolicySpecification.__match_slot_entry()`
	@classmethod
	def __unfulfilled_hits(cls, ctx: Mapping[str, Any], parent_num: int, entries: Sequence[Any]) -> list[str]:
		overlaps = [(ent, cls.__matched_modules([str(m) for m in (ent.get('modules') or ())], ctx['text'])) for ent in entries if isinstance(ent, Mapping)]
		active = [(ent, hit) for ent, hit in overlaps if hit]
		rem: set[str] = set()
		if active:
			done = cls.__completed_sibling_texts(ctx, parent_num)
			for ent, hit in active:
				rem.update(cls.__uncovered_entry_hits(ent, hit, done))
		return sorted(rem)
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.check_create_preflight()`
	# @used-by tests/101–120/114.py::T114::t6
	# @used-by tests/101–120/114.py::T114::t7
	# @used-by tests/101–120/114.py::T114::t8
	@classmethod
	def check_not_planned_overlap(cls, repo: str, text: str, raw_proj: str | Path | None, code_repo: Path | None) -> dict[str, Any] | None:
		# 2026-12-31
		# "Exempt parent epics and fulfilled slots in check_not_planned_overlap":
		# https://github.com/dmitry-ai/harness/issues/1525
		if AtomicIssueContractSpecification.is_decomposition_required_record({'body': text}):
			r: dict[str, Any] | None = None
		else:
			eff_root = Path(str(raw_proj)).resolve() if raw_proj else (Path(code_repo).resolve() if None is not code_repo else None)
			store_root, link_err = cls.__select_unlinked_store(eff_root, code_repo, repo) if None is not eff_root else (None, None)
			if None is not link_err:
				r = {'ok': False, 'action': 'create', 'stage': 'pre_flight_parent_required', 'repo': repo, 'reason': link_err, 'error': f'EXEC-5 ISSUE-FIRST-GATE: Refusing linked project, repo, or arch-reviews path while validating parent requirement in {repo}.'}
			elif None is store_root:
				r = None
			else:
				slots = ReviewIndexRepository.load(store_root).get('not_planned_replacements') or {}
				ctx = {'code_repo': code_repo, 'eff_proj': eff_root, 'repo': repo, 'text': text}
				r = next((pay for p_key, entries in sorted(slots.items()) if None is not (pay := cls.__match_slot_entry(ctx, str(p_key), entries))), None)
		return r
	# 2026-12-28
	# "Enforce Parent-Design-First and Sequential Sibling Cap in ChildCreatePolicySpecification":
	# https://github.com/dmitry-ai/harness/issues/1168
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__verify_parent()`
	# @used-by tests/101–120/114.py::T114::t9
	@classmethod
	def verify_and_persist_parent(cls, req: Mapping[str, Any]) -> dict[str, Any]:
		repo, pnum, self_num = (str(req['repo']), int(req['parent_number']), req.get('self_number'))
		if None is not self_num and pnum == int(self_num):
			raise ValueError(f'Issue #{self_num} cannot reference itself as --parent')
		ws, src_files, proj_root = (req['workspace'], req.get('source_files') or [], req.get('project_root'))
		existing = cls.__load_cached_parent_issue(req)
		if None is existing:
			fetched = req['api_fn'](f'repos/{repo}/issues/{pnum}', method='GET')
			if not isinstance(fetched, dict) or 'pull_request' in fetched:
				raise ValueError(f'Parent target #{pnum} in {repo} is not a valid GitHub issue')
			ws.persist_issue_evidence(src_files, repo, fetched, kind='issue', action=None, project_root=proj_root, conversation_id=req.get('conversation_id'))
			existing = fetched
		if req.get('require_open') and 'closed' == str((existing or {}).get('state') or '').strip().lower():
			raise ValueError(f'EXEC-5 ISSUE-FIRST-GATE: Parent issue #{pnum} in {repo} is closed; open a new parent problem issue before creating new subtasks')
		TriageIssuePolicy.assert_design_ready(existing, repo=repo, number=pnum, require_design_ready=bool(req.get('require_design_ready')))
		if req.get('require_design_ready'):
			cls.__enforce_child_policy(existing, req)
		return existing
