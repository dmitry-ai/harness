# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
from __future__ import annotations
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
import re
from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
from agent_tools.tdd.classifier import classify_code_path
class DesignProxyEvaluator:
	__ISSUE_URL_RE = re.compile(r'https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)\b', re.I)
	__PATH_SUFFIXES = ('.go', '.java', '.js', '.json', '.php', '.py', '.rs', '.ts')
	__SHARED_UTIL_ROOTS = ('Df.Core', 'Df.Harness.lib', 'agent_tools')
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	@staticmethod
	def __active_turn_issue_urls(roots: Sequence[Path], repo: Path | None, conversation_id: str | None) -> list[str]:
		cid = str(conversation_id or '').strip().lower()
		out: list[str] = []
		if cid:
			cand_cids = [cid]
			DesignProxyEvaluator.__extend_parent_cids(cand_cids, roots, cid)
			for rt in roots:
				DesignProxyEvaluator.__collect_turn_urls_in_root(rt, cand_cids, out)
		return out
	# @used-by :meth:`DesignProxyEvaluator.__design_mismatch_reason()`
	@staticmethod
	def __allowed_imports_for_pkg(pkg: Mapping[str, Any], repo: Path | None) -> set[str]:
		raw_allowed = pkg.get('allowed_cross_imports') or ()
		if raw_allowed:
			r = {str(x).strip() for x in raw_allowed if str(x).strip()}
		else:
			declared = [str(p) for p in (pkg.get('declared_participants') or ()) if str(p).strip()]
			py_paths = [p for p in declared if p.endswith('.py')]
			if py_paths and None is not repo and repo.is_dir():
				existing = [p for p in py_paths if (repo / p).is_file()]
				# 2026-12-07 "Use lightweight derive_allowed_cross_imports in DesignProxyEvaluator fallback": https://github.com/dmitry-ai/harness/issues/580
				r = set(ImpactManifestBuilder.derive_allowed_cross_imports(repo, existing, declared, str(pkg.get('spec_text') or '')))
			else:
				r = set()
		return r
	# @used-by :meth:`DesignProxyEvaluator.__active_turn_issue_urls()`
	@staticmethod
	def __collect_turn_urls_in_root(root: Path, cand_cids: Sequence[str], out: list[str]) -> None:
		tdir = root / '\ua616/data/turns'
		if tdir.is_dir():
			for tf in sorted(tdir.glob('*.json')):
				if '-' in tf.stem:
					continue
				DesignProxyEvaluator.__scan_turn_file(tf, cand_cids, out)
	# @used-by :meth:`DesignProxyEvaluator.verify_code_entries()`
	@staticmethod
	def __design_mismatch_reason(design_entry: Mapping[str, Any], roots: Sequence[Path], code_entries: Sequence[Mapping[str, Any]], repo: Path | None, *, require_symbol_on_unscoped: bool=True) -> str | None:
		pkg = DesignProxyEvaluator.__load_package(design_entry, roots)
		r: str | None = None
		if None is not pkg:
			declared = [str(p).strip() for p in (pkg.get('declared_participants') or ()) if str(p).strip()]
			allowed = DesignProxyEvaluator.__allowed_imports_for_pkg(pkg, repo)
			r = DesignProxyEvaluator.__entries_mismatch(code_entries, declared, allowed, require_symbol_on_unscoped=require_symbol_on_unscoped)
		return r
	# @used-by :meth:`DesignProxyEvaluator.__unauthorized_edges()`
	@staticmethod
	def __edge_allowed(edge: str, allowed: set[str]) -> bool:
		return edge.startswith('.') or edge in allowed or any((edge == u or edge.startswith(f'{u}.') for u in DesignProxyEvaluator.__SHARED_UTIL_ROOTS if u in allowed)) or any((a.startswith(f'{edge}.') for a in allowed))
	# @used-by :meth:`DesignProxyEvaluator.__design_mismatch_reason()`
	@staticmethod
	def __entries_mismatch(code_entries: Sequence[Mapping[str, Any]], declared: list[str], allowed: set[str], *, require_symbol_on_unscoped: bool=True) -> str | None:
		path_toks = [tok for tok in declared if DesignProxyEvaluator.__is_path_token(tok)]
		sym_toks = [tok for tok in declared if not DesignProxyEvaluator.__is_path_token(tok)]
		eff_syms = sym_toks if path_toks or require_symbol_on_unscoped else []
		r: str | None = None
		for ce in code_entries:
			err = DesignProxyEvaluator.__single_entry_mismatch(ce, path_toks, eff_syms, allowed)
			if None is not err:
				r = err
				break
		return r
	# @used-by :meth:`DesignProxyEvaluator.__active_turn_issue_urls()`
	@staticmethod
	def __extend_parent_cids(cand_cids: list[str], roots: Sequence[Path], cid: str) -> None:
		try:
			from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
			p_cid = TurnScopeResolver.resolve_primary_cid('', cid)
			if p_cid and p_cid.lower() not in cand_cids:
				cand_cids.append(p_cid.lower())
		except Exception:
			pass
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`DesignProxyEvaluator.response_unit_satisfied_by_design()`
	@staticmethod
	def __has_blocking_issue_finding(index: Mapping[str, Any], issue_url: str) -> bool:
		norm = issue_url.strip().lower()
		precs = index.get('accepted_adr_precedents')
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		return any((isinstance(f, Mapping) and 'open' == f.get('status') and f.get('severity') in ('critical', 'significant') and str(f.get('issue_url') or '').strip().lower() == norm and (not (precs and AdrPrecedentStore.is_covered_by_precedent(index, f))) for f in (index.get('open_findings') or ())))
	# @used-by :meth:`DesignProxyEvaluator.__entries_mismatch()`
	# @used-by :meth:`DesignProxyEvaluator.__unit_matches_design_entry()`
	@staticmethod
	def __is_path_token(tok: str) -> bool:
		return '/' in tok or tok.endswith(DesignProxyEvaluator.__PATH_SUFFIXES)
	# @used-by :meth:`DesignProxyEvaluator.__design_mismatch_reason()`
	# @used-by :meth:`DesignProxyEvaluator.__unit_matches_design_entry()`
	@staticmethod
	def __load_package(entry: Mapping[str, Any], roots: Sequence[Path]) -> dict[str, Any] | None:
		pkg_rel = str(entry.get('package') or '').strip()
		r: dict[str, Any] | None = None
		for rt in roots if pkg_rel else ():
			cand = (rt / pkg_rel).resolve()
			if cand.is_file():
				try:
					parsed = json.loads(cand.read_text(encoding='utf-8'))
					r = parsed if isinstance(parsed, dict) else None
				except (OSError, ValueError):
					r = None
				break
		return r
	# @used-by :meth:`DesignProxyEvaluator.__single_entry_mismatch()`
	# @used-by :meth:`DesignProxyEvaluator.__unit_matches_design_entry()`
	@staticmethod
	def __path_covered(rel: str, path_toks: Sequence[str]) -> bool:
		norm = rel.strip().replace('\\', '/').lstrip('./')
		return any((norm == tok or norm.endswith('/' + tok) or tok.endswith('/' + norm) for tok in path_toks))
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`DesignProxyEvaluator.__scan_turn_file()`
	@staticmethod
	def __extract_active_gh_urls(raw_gh: Any) -> list[str]:
		items = raw_gh.values() if isinstance(raw_gh, dict) else raw_gh if isinstance(raw_gh, list) else ()
		urls: list[str] = []
		for item in items:
			if isinstance(item, dict):
				raw_u = str(item.get('url') or item.get('html_url') or '').strip()
				if raw_u and str(item.get('mode') or '').strip().lower() not in ('triage_only', 'design_draft'):
					urls.append(raw_u)
			elif isinstance(item, str) and item.strip():
				urls.append(item.strip())
		return urls
	# @used-by :meth:`DesignProxyEvaluator.__collect_turn_urls_in_root()`
	@staticmethod
	def __scan_turn_file(tf: Path, cand_cids: Sequence[str], out: list[str]) -> None:
		try:
			data = json.loads(tf.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			data = None
		if isinstance(data, dict) and 'open' == data.get('status') and str(data.get('conversation_id') or '').strip().lower() in cand_cids:
			for raw_u in DesignProxyEvaluator.__extract_active_gh_urls(data.get('github_issues')):
				if raw_u not in out:
					out.append(raw_u)
	# @used-by :meth:`DesignProxyEvaluator.__select_designs()`
	# @used-by :meth:`DesignProxyEvaluator.response_unit_satisfied_by_design()`
	@staticmethod
	def __scoped_urls(raw_urls: Sequence[str], roots: Sequence[Path], repo: Path | None) -> set[str]:
		out: set[str] = set()
		for u in raw_urls:
			norm = u.strip().lower()
			if norm:
				out.add(norm)
				out.add(DesignProxyEvaluator.resolve_parent_issue_url(u, roots, repo).lower())
		return out
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	# @used-by :meth:`DesignProxyEvaluator.verify_code_entries()`
	@staticmethod
	def __select_designs(index: Mapping[str, Any], roots: Sequence[Path], repo: Path | None, diff_urls: Sequence[str], turn_urls: Sequence[str]) -> list[dict[str, Any]]:
		designs = [v for v in (index.get('approved_subjects') or {}).values() if isinstance(v, dict) and ('design' == v.get('kind') or ('code_diff' == v.get('kind') and True is v.get('unified_design')))]
		if diff_urls:
			scoped = DesignProxyEvaluator.__scoped_urls(diff_urls, roots, repo)
			r = [d for d in designs if str(d.get('issue_url') or '').strip().lower() in scoped]
		elif turn_urls:
			scoped = DesignProxyEvaluator.__scoped_urls(turn_urls, roots, repo)
			r = [d for d in designs if str(d.get('issue_url') or '').strip().lower() in scoped]
		elif None is not repo and (Path(repo).resolve() / '.git').is_file():
			r = []
		else:
			r = designs
		return r
	# @used-by :meth:`DesignProxyEvaluator.__entries_mismatch()`
	@staticmethod
	def __single_entry_mismatch(ce: Mapping[str, Any], path_toks: list[str], sym_toks: list[str], allowed: set[str]) -> str | None:
		rel = str(ce.get('rel') or '')
		syms = set(ce.get('symbols') or ())
		bad_edges = DesignProxyEvaluator.__unauthorized_edges(ce, allowed)
		if bad_edges:
			r: str | None = f"ARCH-AUDIT-GATE: Undeclared cross-module import edge(s) in {rel}: {', '.join(bad_edges)} not in approved design allowed_cross_imports."
		elif path_toks and (not DesignProxyEvaluator.__path_covered(rel, path_toks)):
			r = f"ARCH-AUDIT-GATE: Pattern-washing detected — file {rel} is outside approved design Participants ({', '.join(path_toks[:6])})."
		elif sym_toks and (not any((DesignProxyEvaluator.__symbol_matches(tok, syms) for tok in sym_toks))):
			r = f"ARCH-AUDIT-GATE: Pattern-washing detected — declared Participants missing from {rel}: {', '.join(sym_toks[:8])}."
		else:
			r = None
		return r
	# @used-by :meth:`DesignProxyEvaluator.__single_entry_mismatch()`
	@staticmethod
	def __symbol_matches(tok: str, syms: set[str]) -> bool:
		return tok in syms or ('.' in tok and tok.rsplit('.', 1)[-1] in syms)
	# @used-by :meth:`DesignProxyEvaluator.__single_entry_mismatch()`
	@staticmethod
	def __unauthorized_edges(ce: Mapping[str, Any], allowed: set[str]) -> list[str]:
		if not allowed:
			r: list[str] = []
		else:
			new_edges = set(ce.get('new_cross_imports') or ()) - set(ce.get('head_cross_imports') or ())
			r = sorted((e for e in new_edges if not DesignProxyEvaluator.__edge_allowed(e, allowed)))
		return r
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__build_staged_entry()`
	@staticmethod
	def extract_added_issue_urls(base_text: str | None, new_text: str | None) -> list[str]:
		found: list[str] = []
		if 'github.com/' in (new_text or ''):
			base_counts = Counter((ln.strip() for ln in (base_text or '').splitlines())) if None is not base_text else Counter()
			for raw_ln in (new_text or '').splitlines():
				ln = raw_ln.strip()
				if 0 < base_counts[ln]:
					base_counts[ln] -= 1
					continue
				for slug, num in DesignProxyEvaluator.__ISSUE_URL_RE.findall(ln):
					url = f'https://github.com/{slug}/issues/{num}'
					if url not in found:
						found.append(url)
		return found
	# @used-by :meth:`DesignProxyEvaluator.__scoped_urls()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__is_unified_design()`
	@staticmethod
	def resolve_parent_issue_url(issue_url: str, roots: Sequence[Path], repo: Path | None) -> str:
		m = DesignProxyEvaluator.__ISSUE_URL_RE.search(str(issue_url or ''))
		r = str(issue_url or '').strip()
		if None is not m:
			from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
			slug, cur_num = (m.group(1), int(m.group(2)))
			cand_repos = [repo] if None is not repo else []
			for _ in range(2):
				nxt = DesignProxyEvaluator.__lookup_parent_num(roots, slug, cur_num, cand_repos, EvidenceWorkspace)
				if None is nxt or nxt == cur_num:
					break
				cur_num = nxt
			r = f'https://github.com/{slug}/issues/{cur_num}'
		return r
	# @used-by :meth:`DesignProxyEvaluator.resolve_parent_issue_url()`
	@staticmethod
	def __lookup_parent_num(roots: Sequence[Path], slug: str, num: int, cand_repos: list[Path], ew_cls: Any) -> int | None:
		r: int | None = None
		for rt in roots:
			ev_files = ew_cls.evidence_issue_files(rt, slug, f'issue-{num}.json', candidate_repos=cand_repos)
			if not ev_files:
				continue
			try:
				data = json.loads(ev_files[0].read_text(encoding='utf-8'))
				pnum = data.get('parent_number') if isinstance(data, dict) else None
				if isinstance(pnum, int) and (not isinstance(pnum, bool)):
					r = pnum
					break
			except (OSError, ValueError):
				pass
		return r
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__all_units_satisfied()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
	# @used-by :meth:`test_genealogy_and_response_proxy_scoping.GenealogyAndResponseProxyScopingTests.test_04_design_proxy_filters_test_paths_via_canonical_code_classifier()`
	@staticmethod
	def response_unit_satisfied_by_design(unit_detail: Mapping[str, Any], index: Mapping[str, Any], parent_id: str | None, roots: Sequence[Path], *, workspace_root: Path | None=None) -> bool:
		urls = list(unit_detail.get('issue_urls') or ())
		r = False
		if 'new_problems' != unit_detail.get('section_origin') and (not unit_detail.get('has_proposal_markers')) and urls:
			scoped = DesignProxyEvaluator.__scoped_urls(urls, roots, workspace_root)
			u_text = str(unit_detail.get('text') or '')
			# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
			u_paths = [p for p in SymbolContractVerifier.extract_code_paths(u_text) if 'production' == classify_code_path(Path(p))]
			u_pats = set(SpecValidator().validate(u_text, require_full_fields=False).get('patterns') or ())
			# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
			for entry in reversed(list((index.get('approved_subjects') or {}).values())):
				if not isinstance(entry, Mapping) or ('design' != entry.get('kind') and (not ('code_diff' == entry.get('kind') and True is entry.get('unified_design')))):
					continue
				iss = str(entry.get('issue_url') or '').strip()
				if iss.lower() not in scoped or DesignProxyEvaluator.__has_blocking_issue_finding(index, iss):
					continue
				if DesignProxyEvaluator.__unit_matches_design_entry(entry, roots, u_paths, u_pats):
					r = True
					break
		return r
	# @used-by :meth:`DesignProxyEvaluator.response_unit_satisfied_by_design()`
	@staticmethod
	def __unit_matches_design_entry(entry: Mapping[str, Any], roots: Sequence[Path], u_paths: Sequence[str], u_pats: set[str]) -> bool:
		pkg = DesignProxyEvaluator.__load_package(entry, roots)
		if None is pkg:
			r = False
		else:
			declared = [str(p).strip() for p in (pkg.get('declared_participants') or ()) if str(p).strip()]
			d_paths = [p for p in declared if DesignProxyEvaluator.__is_path_token(p)]
			d_pats = set(entry.get('patterns') or ()) | set((pkg.get('spec_validation') or {}).get('patterns') or ())
			paths_ok = (not u_paths) or (bool(d_paths) and all((DesignProxyEvaluator.__path_covered(p, d_paths) for p in u_paths)))
			pats_ok = (not u_pats) or u_pats.issubset(d_pats)
			r = paths_ok and pats_ok
		return r
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__check_uncached_staged()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
	@staticmethod
	def verify_code_entries(code_entries: Sequence[Mapping[str, Any]], index: Mapping[str, Any], roots: Sequence[Path], *, repo: Path | None, diff_urls: Sequence[str]=(), turn_urls: Sequence[str]=(), allow_code_diff_fallback: bool=False, require_symbol_on_unscoped: bool=True) -> list[str]:
		designs = DesignProxyEvaluator.__select_designs(index, roots, repo, diff_urls, turn_urls)
		if not designs:
			has_cd = allow_code_diff_fallback and (not diff_urls) and (not turn_urls) and any((isinstance(v, Mapping) and 'code_diff' == v.get('kind') for v in (index.get('approved_subjects') or {}).values()))
			files_s = ', '.join((str(e.get('rel') or '') for e in code_entries[:6]))
			r: list[str] = [] if has_cd else [f'ARCH-AUDIT-GATE: Staged architectural diff ({files_s}) lacks a matching approved arch-auditor receipt; run arch-prepare, invoke arch-auditor, and record with arch-record-review.']
		else:
			first_err: str | None = None
			matched = False
			for entry in reversed(designs):
				err = DesignProxyEvaluator.__design_mismatch_reason(entry, roots, code_entries, repo, require_symbol_on_unscoped=require_symbol_on_unscoped or bool(diff_urls or turn_urls))
				if None is err:
					matched = True
					break
				if None is first_err:
					first_err = err
			r = [] if matched else ([first_err] if None is not first_err else [])
		return r
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`DesignProxyEvaluator.verify_pre_tool_write()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_with_design_or_worktree()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
	@staticmethod
	def evaluate_pre_tool_write(rel: str, old_text: str | None, new_text: str, trig: Mapping[str, Any], index: Mapping[str, Any], roots: Sequence[Path], *, repo: Path | None, conversation_id: str | None) -> tuple[str, str | None]:
		from agent_tools.tdd.enforcement import _git_head_text
		head_txt = _git_head_text(repo, rel) if 'github.com/' in new_text and None is not repo else None
		diff_urls = DesignProxyEvaluator.extract_added_issue_urls(head_txt if None is not head_txt else old_text, new_text) if 'github.com/' in new_text else []
		turn_urls = [] if diff_urls else DesignProxyEvaluator.__active_turn_issue_urls(roots, repo, conversation_id)
		new_sym = TriggerClassifier.extract_symbols(new_text, rel_path=rel)
		old_sym = TriggerClassifier.extract_symbols(old_text, rel_path=rel) if old_text else {'cross_imports': set()}
		entry = {'rel': rel, 'symbols': new_sym['classes'] | new_sym['functions'], 'head_cross_imports': old_sym['cross_imports'], 'new_cross_imports': new_sym['cross_imports']}
		designs = DesignProxyEvaluator.__select_designs(index, roots, repo, diff_urls, turn_urls)
		errs = DesignProxyEvaluator.verify_code_entries([entry], index, roots, repo=repo, diff_urls=diff_urls, turn_urls=turn_urls, allow_code_diff_fallback=True, require_symbol_on_unscoped=False)
		if not errs:
			r: tuple[str, str | None] = ('matched', None)
		elif designs:
			r = ('design_mismatch', errs[0])
		else:
			r = ('no_governing_design', errs[0])
		return r
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
	@staticmethod
	def verify_pre_tool_write(rel: str, old_text: str | None, new_text: str, trig: Mapping[str, Any], index: Mapping[str, Any], roots: Sequence[Path], *, repo: Path | None, conversation_id: str | None) -> str | None:
		return DesignProxyEvaluator.evaluate_pre_tool_write(rel, old_text, new_text, trig, index, roots, repo=repo, conversation_id=conversation_id)[1]