# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-27
# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
# https://github.com/dmitry-ai/harness/issues/1093
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Arch.SpecScopeAnchorChecker import SpecScopeAnchorChecker
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
import ast
import hashlib
import json
# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
class SpecScopeShrinkageSpecification:
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__changed_prod_modules()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@staticmethod
	def __as_map(value: Any) -> Mapping[str, Any]:
		return value if isinstance(value, Mapping) else {}
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	@staticmethod
	def __changed_prod_modules(repo: Path, context: Mapping[str, Any], ledger_entry: Mapping[str, Any]) -> list[str]:
		raw_bt = context.get('base_texts')
		base_texts = raw_bt if isinstance(raw_bt, Mapping) else None
		mods = SpecScopeShrinkageSpecification.__as_map(context.get('modules'))
		r1_digs = SpecScopeShrinkageSpecification.__as_map(ledger_entry.get('round1_module_ast_digests'))
		r1_hashes = SpecScopeShrinkageSpecification.__as_map(ledger_entry.get('round1_module_hashes'))
		prods = [p for p in SpecScopeShrinkageSpecification.__norm_py_paths(list(mods)) if not CodeClassifier.is_test_file(p)]
		return [rel for rel in prods if SpecScopeShrinkageSpecification.__is_other_exec_changed(repo, rel, base_texts, (SpecScopeShrinkageSpecification.__as_map(mods.get(rel)).get('sha256'), r1_digs.get(rel), r1_hashes.get(rel)))]
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_spec_shrinkage()`
	@staticmethod
	def __check_section_shrinkage(label: str, r1_items: Sequence[str], cur_items: Sequence[str]) -> str | None:
		r: str | None = None
		if r1_items:
			# 2026-12-27
			# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
			# https://github.com/dmitry-ai/harness/issues/1093
			dropped = SpecScopeAnchorChecker.unretained_items(r1_items, cur_items)
			if len(cur_items) < len(r1_items) or dropped:
				r = f'SPEC_SCOPE_SHRINKAGE: Round 2 {label} shrank from {len(r1_items)} to {len(cur_items)} item(s) (unmatched: {len(dropped)}) without scoped_boundary_ruling or open child issue waiver'
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@staticmethod
	def __check_spec_shrinkage(spec_text: str | None, ledger_entry: Mapping[str, Any]) -> list[str]:
		r1_p = [str(x).strip() for x in (ledger_entry.get('round1_problem_items') or ()) if str(x).strip()]
		r1_a = [str(x).strip() for x in (ledger_entry.get('round1_acceptance_items') or ()) if str(x).strip()]
		errs: list[str] = []
		if r1_p or r1_a:
			cur_p, cur_a = SpecScopeShrinkageSpecification.extract_section_items(spec_text)
			for label, base_it, cur_it in (('Problem', r1_p, cur_p), ('Acceptance Criteria', r1_a, cur_a)):
				if None is not (err := SpecScopeShrinkageSpecification.__check_section_shrinkage(label, base_it, cur_it)):
					errs.append(err)
		return errs
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@staticmethod
	def __check_zero_ast_diff(ledger_entry: Mapping[str, Any], context: Mapping[str, Any]) -> list[str]:
		repo_v = context.get('repo')
		# 2026-12-27
		# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
		# https://github.com/dmitry-ai/harness/issues/1093
		flagged = [p for p in SpecScopeShrinkageSpecification.__norm_py_paths(ledger_entry.get('round1_flagged_modules') or ()) if not CodeClassifier.is_test_file(p)]
		r: list[str] = []
		if flagged and None is not repo_v:
			repo = Path(repo_v).resolve()
			r1_digests = SpecScopeShrinkageSpecification.__as_map(ledger_entry.get('round1_flagged_ast_digests'))
			unchanged = [rel for rel in flagged if SpecScopeShrinkageSpecification.__is_flagged_unchanged(repo, rel, context, r1_digests)]
			if unchanged:
				precs = SpecScopeShrinkageSpecification.__load_adr_precedents(ledger_entry, context)
				changed_prod = SpecScopeShrinkageSpecification.__changed_prod_modules(repo, context, ledger_entry)
				blocked = [rel for rel in unchanged if (not SpecScopeShrinkageSpecification.__is_adr_waived(rel, ledger_entry, precs)) and (not SpecScopeAnchorChecker.has_logged_transfer(rel, flagged, changed_prod, ledger_entry))]
				if blocked:
					r = [f"ZERO_AST_REMEDIATION_DIFF: Round 2 code_diff leaves Round 1 flagged module(s) AST-unchanged ({', '.join(blocked)}) without helper remediation or scope waiver"]
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_scope_waiver()`
	@staticmethod
	def __extract_issue_refs(items: Sequence[Any]) -> list[tuple[str, int]]:
		found: list[tuple[str, int]] = []
		seen: set[tuple[str, int]] = set()
		for item in items:
			# 2026-12-27
			# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
			# https://github.com/dmitry-ai/harness/issues/1093
			for ref in SpecScopeShrinkageSpecification.__scan_issue_urls(SpecScopeAnchorChecker.remediation_text(item)):
				if ref not in seen:
					seen.add(ref)
					found.append(ref)
		return found
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.evaluate_round2()`
	@staticmethod
	def __has_scope_waiver(ledger_entry: Mapping[str, Any], root: Path | None, repo: Path | None=None) -> bool:
		ruling = ledger_entry.get('scoped_boundary_ruling')
		if isinstance(ruling, Mapping) and bool(ruling):
			r = True
		elif None is root:
			r = False
		else:
			cur_ref = SpecScopeShrinkageSpecification.__parse_issue_url(ledger_entry.get('issue_url'))
			refs = SpecScopeShrinkageSpecification.__extract_issue_refs(ledger_entry.get('remediation_log') or ())
			repo_p = Path(repo).resolve() if None is not repo else None
			r = any((SpecScopeShrinkageSpecification.__is_verified_open_child(Path(root), ref, cur_ref, repo_p) for ref in refs))
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	@staticmethod
	def __is_adr_waived(rel: str, ledger_entry: Mapping[str, Any], precs: Mapping[str, Any]) -> bool:
		rel_findings = [f for f in (ledger_entry.get('round1_findings') or ()) if isinstance(f, Mapping) and FindingScopeSpecification.target_matches(f.get('target'), rel)]
		return bool(precs) and bool(rel_findings) and all((AdrPrecedentStore.is_covered_by_precedent({'accepted_adr_precedents': precs}, f) for f in rel_findings))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.stripped_ast_digest()`
	@staticmethod
	def __is_docstring_expr(stmt: ast.stmt) -> bool:
		return isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str)
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	@staticmethod
	def __is_flagged_unchanged(repo: Path, rel: str, context: Mapping[str, Any], r1_digests: Mapping[str, Any]) -> bool:
		raw_bt = context.get('base_texts')
		base_texts = raw_bt if isinstance(raw_bt, Mapping) else None
		cur_src = SpecScopeShrinkageSpecification.__read_file_text(repo, rel)
		cur_dg = SpecScopeShrinkageSpecification.stripped_ast_digest(cur_src)
		if bool(r1_digests.get(rel)) and None is not cur_dg and cur_dg == str(r1_digests[rel]):
			r = True
		elif None is not base_texts and rel in base_texts:
			r = SpecScopeShrinkageSpecification.__matches_base_ast(cur_src, cur_dg, base_texts[rel])
		else:
			r = False
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__changed_prod_modules()`
	@staticmethod
	def __is_other_exec_changed(repo: Path, rel: str, base_texts: Mapping[str, str | None] | None, r1_meta: tuple[Any, Any, Any]) -> bool:
		cur_dg = SpecScopeShrinkageSpecification.stripped_ast_digest(SpecScopeShrinkageSpecification.__read_file_text(repo, rel))
		cur_sha, r1_dg, r1_hash = r1_meta
		if None is cur_dg:
			r = False
		elif None is not base_texts and rel in base_texts and cur_dg == SpecScopeShrinkageSpecification.stripped_ast_digest(base_texts[rel]):
			r = False
		elif r1_dg:
			r = cur_dg != str(r1_dg)
		else:
			r = None is r1_hash or cur_sha != r1_hash
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_scope_waiver()`
	@staticmethod
	def __is_verified_open_child(root: Path, ref: tuple[str, int], cur_ref: tuple[str, int] | None, repo: Path | None=None) -> bool:
		r = False
		if None is not cur_ref and ref[0].lower() == cur_ref[0].lower() and ref[1] != cur_ref[1]:
			p_num = SpecScopeShrinkageSpecification.__open_child_parent(SpecScopeShrinkageSpecification.__read_issue_ev(root, ref[0], ref[1], repo))
			if None is not p_num:
				cur_p = SpecScopeShrinkageSpecification.__positive_int(SpecScopeShrinkageSpecification.__as_map(SpecScopeShrinkageSpecification.__read_issue_ev(root, cur_ref[0], cur_ref[1], repo)).get('parent_number'))
				r = p_num == cur_ref[1] or (None is not cur_p and p_num == cur_p)
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	@staticmethod
	def __load_adr_precedents(ledger_entry: Mapping[str, Any], context: Mapping[str, Any]) -> dict[str, Any]:
		cur_iss = str(ledger_entry.get('issue_url') or '').strip().lower()
		merged: dict[str, Any] = dict(ledger_entry['accepted_adr_precedents']) if isinstance(ledger_entry.get('accepted_adr_precedents'), Mapping) else {}
		if None is not (root_v := context.get('root')) and ReviewIndexRepository.index_path(Path(root_v)).is_file():
			idx_p = ReviewIndexRepository.load(Path(root_v)).get('accepted_adr_precedents')
			if isinstance(idx_p, Mapping):
				merged.update(idx_p)
		return {k: v for k, v in merged.items() if isinstance(v, Mapping) and ((not cur_iss) or (not (rec_iss := str(v.get('issue_url') or '').strip().lower())) or rec_iss == cur_iss)}
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_flagged_unchanged()`
	@staticmethod
	def __matches_base_ast(cur_src: str | None, cur_dg: str | None, base_src: str | None) -> bool:
		return (None is cur_src and None is base_src) or (None is not cur_dg and cur_dg == SpecScopeShrinkageSpecification.stripped_ast_digest(base_src))
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__changed_prod_modules()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_zero_ast_diff()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	@staticmethod
	def __norm_py_paths(items: Sequence[Any]) -> list[str]:
		return sorted({norm for x in items if (norm := str(x or '').strip().replace('\\', '/').lstrip('./')).endswith('.py')})
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	@staticmethod
	def __open_child_parent(iss: Mapping[str, Any] | None) -> int | None:
		ok_open = isinstance(iss, Mapping) and 'open' == str(iss.get('state') or '').strip().lower()
		return SpecScopeShrinkageSpecification.__positive_int(iss.get('parent_number')) if ok_open else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__read_issue_ev()`
	@staticmethod
	def __parse_issue_json(path: Path) -> dict[str, Any] | None:
		try:
			raw = json.loads(path.read_text(encoding='utf-8', errors='replace'))
		except (OSError, ValueError):
			raw = None
		iss = raw.get('issue') if isinstance(raw, dict) and isinstance(raw.get('issue'), dict) else raw
		return iss if isinstance(iss, dict) and any((k in iss for k in ('issue_number', 'number', 'state'))) else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__has_scope_waiver()`
	@staticmethod
	def __parse_issue_url(url: str | None) -> tuple[str, int] | None:
		refs = SpecScopeShrinkageSpecification.__scan_issue_urls(str(url or ''))
		return refs[0] if refs else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__open_child_parent()`
	@staticmethod
	def __positive_int(val: Any) -> int | None:
		return val if int is type(val) and 0 < val else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_flagged_unchanged()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_other_exec_changed()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__read_round1_source()`
	@staticmethod
	def __read_file_text(repo: Path, rel: str) -> str | None:
		fp = repo / rel
		return fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_verified_open_child()`
	@staticmethod
	def __read_issue_ev(root: Path, slug: str, num: int, repo: Path | None=None) -> dict[str, Any] | None:
		safe, fname = (slug.replace('/', '__'), f'issue-{num}.json')
		base = Path(root)
		direct = (base / '_/\ua616/KB/Evidence/GitHub' / safe / fname, base / '\ua616/KB/Evidence/GitHub' / safe / fname)
		r = next((iss for p in direct if p.is_file() and None is not (iss := SpecScopeShrinkageSpecification.__parse_issue_json(p))), None)
		if None is r:
			from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
			cands = (repo,) if None is not repo else ()
			r = next((iss for p in EvidenceWorkspace.evidence_issue_files(base, slug, fname, cands) if None is not (iss := SpecScopeShrinkageSpecification.__parse_issue_json(p))), None)
		return r
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	@staticmethod
	def __read_round1_source(store_root: Path | None, repo: Path | None, pkg: Mapping[str, Any], rel: str) -> str | None:
		src = ModuleBlobStore.read_package_blob_text(store_root, pkg, rel) if None is not store_root else None
		return src if None is not src else (SpecScopeShrinkageSpecification.__read_file_text(repo, rel) if None is not repo else None)
	# 2026-12-27
	# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
	# https://github.com/dmitry-ai/harness/issues/1093
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	@staticmethod
	def __resolve_blob_store_root(pkg: Mapping[str, Any], repo: Path | None, storage_root: Path | None) -> Path | None:
		if None is not storage_root:
			r: Path | None = Path(storage_root).resolve()
		elif (raw_sr := str(pkg.get(ModuleBlobStore.STORAGE_ROOT_KEY) or '').strip()):
			r = Path(raw_sr).resolve()
		elif None is not repo:
			r = ReviewStorageRouter.resolve_storage_root(repo, repo, kind=str(pkg.get('subject_kind') or 'code_diff'), issue_url=pkg.get('issue_url'))
		else:
			r = None
		return r
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__extract_issue_refs()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__parse_issue_url()`
	@staticmethod
	def __scan_issue_urls(text: str) -> list[tuple[str, int]]:
		prefix = 'https://github.com/'
		out: list[tuple[str, int]] = []
		pos = 0
		while -1 != (idx := text.find(prefix, pos)):
			pos = idx + len(prefix)
			tail = text[pos:].split(None, 1)[0].rstrip('.,);:]>"\'')
			parts = tail.split('/')
			if 4 <= len(parts) and 'issues' == parts[2] and parts[3].isdigit():
				out.append((f'{parts[0]}/{parts[1]}', int(parts[3])))
		return out
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.update_cycle_baseline()`
	@staticmethod
	def capture_round1_baseline(pkg: Mapping[str, Any], flagged_modules: Sequence[str], *, storage_root: Path | None=None) -> dict[str, Any]:
		probs, acs = SpecScopeShrinkageSpecification.extract_section_items(pkg.get('spec_text'))
		mod_digs, flag_digs = ({}, {})
		repo = Path(str(pkg['target_repo'])).resolve() if pkg.get('target_repo') else None
		# 2026-12-27
		# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
		# https://github.com/dmitry-ai/harness/issues/1093
		store_root = SpecScopeShrinkageSpecification.__resolve_blob_store_root(pkg, repo, storage_root)
		if None is not store_root or None is not repo:
			flagged_set = set(SpecScopeShrinkageSpecification.__norm_py_paths(flagged_modules))
			for rel in SpecScopeShrinkageSpecification.__norm_py_paths([*SpecScopeShrinkageSpecification.__as_map(pkg.get('module_hashes')), *flagged_set]):
				if None is not (dg := SpecScopeShrinkageSpecification.stripped_ast_digest(SpecScopeShrinkageSpecification.__read_round1_source(store_root, repo, pkg, rel))):
					mod_digs[rel] = dg
					if rel in flagged_set:
						flag_digs[rel] = dg
		return {'round1_acceptance_items': acs, 'round1_flagged_ast_digests': flag_digs, 'round1_module_ast_digests': mod_digs, 'round1_problem_items': probs}
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by tests/61–80/70.py::T70::t11
	# @used-by tests/61–80/70.py::T70::t12
	# @used-by tests/61–80/70.py::T70::t13
	# @used-by tests/61–80/70.py::T70::t14
	# @used-by tests/61–80/70.py::T70::t16
	# @used-by tests/61–80/70.py::T70::t4
	# @used-by tests/61–80/70.py::T70::t5
	# @used-by tests/61–80/70.py::T70::t6
	@staticmethod
	def evaluate_round2(kind: str, spec_text: str | None, ledger_entry: Mapping[str, Any] | None, context: Mapping[str, Any] | None=None) -> list[str]:
		entry = SpecScopeShrinkageSpecification.__as_map(ledger_entry)
		ctx = SpecScopeShrinkageSpecification.__as_map(context)
		errs: list[str] = []
		if 1 <= int(entry.get('total_rounds') or 0) and (not SpecScopeShrinkageSpecification.__has_scope_waiver(entry, ctx.get('root'), ctx.get('repo'))):
			if kind in ('code_diff', 'design') and None is not spec_text:
				errs.extend(SpecScopeShrinkageSpecification.__check_spec_shrinkage(spec_text, entry))
			if 'code_diff' == kind:
				errs.extend(SpecScopeShrinkageSpecification.__check_zero_ast_diff(entry, ctx))
		return errs
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__check_spec_shrinkage()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	# @used-by tests/61–80/70.py::T70::_seed_store_round1
	# @used-by tests/61–80/70.py::T70::t1
	# @used-by tests/61–80/70.py::T70::t13
	# @used-by tests/61–80/70.py::T70::t4
	@staticmethod
	def extract_section_items(markdown: str | None) -> tuple[list[str], list[str]]:
		# 2026-12-27
		# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
		# https://github.com/dmitry-ai/harness/issues/1093
		return SpecScopeAnchorChecker.extract_section_items(markdown)
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_flagged_unchanged()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__is_other_exec_changed()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.__matches_base_ast()`
	# @used-by :meth:`SpecScopeShrinkageSpecification.capture_round1_baseline()`
	# @used-by tests/61–80/70.py::T70::t12
	# @used-by tests/61–80/70.py::T70::t14
	# @used-by tests/61–80/70.py::T70::t15
	# @used-by tests/61–80/70.py::T70::t16
	# @used-by tests/61–80/70.py::T70::t2
	# @used-by tests/61–80/70.py::T70::t3
	@staticmethod
	def stripped_ast_digest(source: str | None) -> str | None:
		r: str | None = None
		if isinstance(source, str):
			try:
				tree = ast.parse(source)
			except SyntaxError:
				tree = None
			if None is not tree:
				for node in ast.walk(tree):
					if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body and SpecScopeShrinkageSpecification.__is_docstring_expr(node.body[0]):
						node.body = node.body[1:]
				r = hashlib.sha256(ast.dump(tree, annotate_fields=True, include_attributes=False).encode('utf-8')).hexdigest()
		return r