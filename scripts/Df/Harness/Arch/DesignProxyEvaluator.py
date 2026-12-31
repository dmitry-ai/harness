# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
from Df.Harness.Arch.DesignIssueScopeResolver import DesignIssueScopeResolver
from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
from Df.Harness.Arch.SpecValidator import SpecValidator
# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
from Df.Harness.Arch.SubtaskSliceSpecification import SubtaskSliceSpecification
from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
from agent_tools.tdd.classifier import classify_code_path
class DesignProxyEvaluator:
	# 2026-12-30
	# "Allow explicitly declared lowercase procedural script modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1362
	__PATH_SUFFIXES = ('.go', '.java', '.js', '.json', '.mjs', '.php', '.ps1', '.py', '.rs', '.sh', '.ts')
	__SHARED_UTIL_ROOTS = ('Df.Core', 'Df.Harness.lib', 'agent_tools')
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
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`DesignProxyEvaluator.__required_module_tokens()`
	@staticmethod
	def __bound_file_tokens(norm: str, file_bindings: Mapping[str, Sequence[str]], stem: str) -> list[str]:
		return [s for k, vals in file_bindings.items() if DesignProxyEvaluator.__path_covered(norm, (k,)) for s in vals if s != stem]
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	@staticmethod
	def __build_pre_tool_entry(rel: str, old_text: str | None, new_text: str, repo: Path | None=None) -> dict[str, Any]:
		new_sym = TriggerClassifier.extract_symbols(new_text, rel_path=rel)
		old_sym = TriggerClassifier.extract_symbols(old_text, rel_path=rel) if old_text else {'cross_imports': set()}
		# 2026-12-27
		# "Allow declared single-class path modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1113
		# 2026-12-30
		# "Fix AST conflict-marker baseline handling in PreToolUse architecture proxy":
		# https://github.com/dmitry-ai/harness/issues/1409
		return {'rel': rel, 'symbols': new_sym['classes'] | new_sym['functions'], 'top_classes': new_sym.get('top_classes', new_sym['classes']), 'head_cross_imports': old_sym['cross_imports'] | (DesignProxyEvaluator.conflict_head_imports(repo, rel) if None is not repo else set()), 'new_cross_imports': new_sym['cross_imports']}
	# 2026-12-22 "Allow explicitly declared functional lib modules in DesignProxyEvaluator": https://github.com/dmitry-ai/harness/issues/825
	# 2026-12-27
	# "Allow declared procedural modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1077
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`DesignProxyEvaluator.__single_entry_mismatch()`
	@staticmethod
	def __check_declared_functional_lib(rel: str, ce: Mapping[str, Any], ctx: Mapping[str, Any]) -> tuple[bool, str | None]:
		norm = rel.strip().replace('\\', '/').lstrip('./')
		stem, path_toks = (Path(norm).stem, ctx['path_toks'])
		# 2026-12-30
		# "Allow explicitly declared lowercase procedural script modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1362
		is_proc = bool(path_toks) and stem[:1].islower() and (('/lib/' in f'/{norm}' or '/agent_tools/' in f'/{norm}') or (1 < len(path_toks) and any((norm == p.strip().replace('\\', '/').lstrip('./') for p in path_toks))))
		is_cls = 1 < len(path_toks) and stem[:1].isupper()
		if not (is_proc or is_cls):
			r: tuple[bool, str | None] = (False, None)
		else:
			r = (True, DesignProxyEvaluator.__declared_module_error(rel, ce, ctx, is_cls=is_cls))
		return r
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`DesignProxyEvaluator.__check_declared_functional_lib()`
	@staticmethod
	def __declared_module_error(rel: str, ce: Mapping[str, Any], ctx: Mapping[str, Any], *, is_cls: bool) -> str | None:
		stem, syms = (Path(rel.strip().replace('\\', '/')).stem, set(ce.get('symbols') or ()))
		top_cls = set(ce['top_classes']) if 'top_classes' in ce else {s for s in syms if s.lstrip('_')[:1].isupper()}
		sym_toks, req = (ctx['sym_toks'], DesignProxyEvaluator.__required_module_tokens(rel, stem, ctx))
		extra_cls = {s for s in (req if is_cls else sym_toks) if s[:1].isupper() and '.' not in s}
		if DesignProxyEvaluator.__has_invalid_top_classes(top_cls, stem, extra_cls, is_cls=is_cls):
			r: str | None = f"ARCH-AUDIT-GATE: Pattern-washing detected — declared Participants missing from {rel}: {', '.join(sym_toks[:8])}."
		elif req and (not any((DesignProxyEvaluator.__symbol_matches(tok, syms) for tok in req))):
			r = f"ARCH-AUDIT-GATE: Pattern-washing detected — declared Participants missing from {rel}: {', '.join(req[:8])}."
		else:
			r = None
		return r
	# @used-by :meth:`DesignProxyEvaluator.__first_design_error()`
	@staticmethod
	def __design_mismatch_reason(design_entry: Mapping[str, Any], roots: Sequence[Path], code_entries: Sequence[Mapping[str, Any]], repo: Path | None, *, require_symbol_on_unscoped: bool=True) -> str | None:
		pkg = DesignProxyEvaluator.__load_package(design_entry, roots)
		r: str | None = None
		if None is not pkg:
			allowed = DesignProxyEvaluator.__allowed_imports_for_pkg(pkg, repo)
			# 2026-12-27
			# "Allow declared single-class path modules in DesignProxyEvaluator":
			# https://github.com/dmitry-ai/harness/issues/1113
			r = DesignProxyEvaluator.__entries_mismatch(code_entries, pkg, allowed, require_symbol_on_unscoped=require_symbol_on_unscoped)
			# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
			if None is r:
				r = SubtaskSliceSpecification.check_membership(pkg.get('spec_text'), [str(ce.get('rel') or '') for ce in code_entries], {'design_issue_url': design_entry.get('issue_url'), 'repo': repo, 'roots': roots})
		return r
	# @used-by :meth:`DesignProxyEvaluator.__unauthorized_edges()`
	@staticmethod
	def __edge_allowed(edge: str, allowed: set[str]) -> bool:
		return edge.startswith('.') or edge in allowed or any((edge == u or edge.startswith(f'{u}.') for u in DesignProxyEvaluator.__SHARED_UTIL_ROOTS if u in allowed)) or any((a.startswith(f'{edge}.') for a in allowed))
	# @used-by :meth:`DesignProxyEvaluator.__design_mismatch_reason()`
	@staticmethod
	def __entries_mismatch(code_entries: Sequence[Mapping[str, Any]], pkg: Mapping[str, Any], allowed: set[str], *, require_symbol_on_unscoped: bool=True) -> str | None:
		# 2026-12-27
		# "Allow declared single-class path modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1113
		declared = [str(p).strip() for p in (pkg.get('declared_participants') or ()) if str(p).strip()]
		path_toks = [tok for tok in declared if DesignProxyEvaluator.__is_path_token(tok)]
		sym_toks = [tok for tok in declared if not DesignProxyEvaluator.__is_path_token(tok)]
		ctx = {'allowed': allowed, 'file_bindings': SymbolContractVerifier.extract_file_symbol_bindings(pkg.get('spec_text')), 'path_toks': path_toks, 'sym_toks': sym_toks if path_toks or require_symbol_on_unscoped else []}
		r: str | None = None
		for ce in code_entries:
			err = DesignProxyEvaluator.__single_entry_mismatch(ce, ctx)
			if None is not err:
				r = err
				break
		return r
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# @used-by :meth:`DesignProxyEvaluator.verify_code_entries()`
	@staticmethod
	def __first_design_error(designs: Sequence[Mapping[str, Any]], roots: Sequence[Path], code_entries: Sequence[Mapping[str, Any]], repo: Path | None, *, require_symbol_on_unscoped: bool) -> list[str]:
		first_err: str | None = None
		matched = False
		for entry in reversed(designs):
			err = DesignProxyEvaluator.__design_mismatch_reason(entry, roots, code_entries, repo, require_symbol_on_unscoped=require_symbol_on_unscoped)
			if None is err:
				matched = True
				break
			if None is first_err:
				first_err = err
		return [] if matched else ([first_err] if None is not first_err else [])
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`DesignProxyEvaluator.verify_subtask_slice()`
	@staticmethod
	def __first_slice_error(designs: Sequence[Mapping[str, Any]], all_rels: Sequence[str], roots: Sequence[Path], ctx: Mapping[str, Any]) -> list[str]:
		first_err: str | None = None
		matched = False
		for entry in reversed(designs):
			pkg = DesignProxyEvaluator.__load_package(entry, roots)
			err = None if None is pkg else SubtaskSliceSpecification.check_membership(pkg.get('spec_text'), all_rels, {**ctx, 'design_issue_url': entry.get('issue_url')})
			if None is err:
				matched = True
				break
			if None is first_err:
				first_err = err
		return [] if matched else ([first_err] if None is not first_err else [])
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	@staticmethod
	def __pre_tool_slice_result(rel: str, index: Mapping[str, Any], roots: Sequence[Path], ctx: Mapping[str, Any]) -> tuple[str, str | None]:
		repo = ctx.get('repo')
		slice_rels = sorted(WorktreeAuditPolicy.load_tracked_files(Path(repo)) | {rel}) if WorktreeAuditPolicy.is_linked_worktree(repo) else [rel]
		s_errs = DesignProxyEvaluator.verify_subtask_slice(slice_rels, index, roots, ctx)
		return ('design_mismatch', s_errs[0]) if s_errs else ('matched', None)
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	# @used-by :meth:`DesignProxyEvaluator.response_unit_satisfied_by_design()`
	# @used-by tests/21–40/24.py::T24::t4
	@staticmethod
	def __has_blocking_issue_finding(index: Mapping[str, Any], issue_url: str) -> bool:
		norm = issue_url.strip().lower()
		from Df.Harness.Arch.Enforcement import Enforcement
		return any((str(f.get('issue_url') or '').strip().lower() == norm for f in Enforcement.blocking_findings(dict(index))))
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`DesignProxyEvaluator.__declared_module_error()`
	@staticmethod
	def __has_invalid_top_classes(top_cls: set[str], stem: str, allowed_extra: set[str], *, is_cls: bool) -> bool:
		allowed = allowed_extra | ({stem} if is_cls else set())
		return bool(top_cls - allowed) or (is_cls and (not (top_cls & allowed)))
	# 2026-12-14 "Isolate unified worktree design proxy scoping across sibling subtasks": https://github.com/dmitry-ai/harness/issues/738
	# @used-by :meth:`DesignProxyEvaluator.verify_code_entries()`
	@staticmethod
	def __has_matching_code_diff(index: Mapping[str, Any], repo: Path | None) -> bool:
		is_wt = None is not repo and (Path(repo).resolve() / '.git').is_file()
		return (not is_wt) and any((isinstance(v, Mapping) and 'code_diff' == v.get('kind') and DesignProxyEvaluator.__unified_repo_matches(v, repo) for v in (index.get('approved_subjects') or {}).values()))
	# @used-by :meth:`DesignProxyEvaluator.__entries_mismatch()`
	# @used-by :meth:`DesignProxyEvaluator.__unit_matches_design_entry()`
	@staticmethod
	def __is_path_token(tok: str) -> bool:
		# 2026-12-30
		# "Allow explicitly declared lowercase procedural script modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1362
		return '/' in tok or '\\' in tok or tok.endswith(DesignProxyEvaluator.__PATH_SUFFIXES)
	# @used-by :meth:`DesignProxyEvaluator.__design_mismatch_reason()`
	# @used-by :meth:`DesignProxyEvaluator.__first_slice_error()`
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
	# @used-by :meth:`DesignProxyEvaluator.__bound_file_tokens()`
	# @used-by :meth:`DesignProxyEvaluator.__required_module_tokens()`
	# @used-by :meth:`DesignProxyEvaluator.__single_entry_mismatch()`
	# @used-by :meth:`DesignProxyEvaluator.__unit_matches_design_entry()`
	@staticmethod
	def __path_covered(rel: str, path_toks: Sequence[str]) -> bool:
		norm = rel.strip().replace('\\', '/').lstrip('./')
		# 2026-12-30
		# "Allow explicitly declared lowercase procedural script modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1362
		ntoks = (tok.strip().replace('\\', '/').lstrip('./') for tok in path_toks)
		return any((norm == nt or norm.endswith('/' + nt) or nt.endswith('/' + norm) for nt in ntoks))
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`DesignProxyEvaluator.__declared_module_error()`
	@staticmethod
	def __required_module_tokens(rel: str, stem: str, ctx: Mapping[str, Any]) -> list[str]:
		norm = rel.strip().replace('\\', '/').lstrip('./')
		req = DesignProxyEvaluator.__bound_file_tokens(norm, ctx.get('file_bindings') or {}, stem)
		if not any((Path(p).stem == stem and (not DesignProxyEvaluator.__path_covered(norm, (p,))) for p in ctx['path_toks'])):
			req = [*req, *(tok for tok in ctx['sym_toks'] if tok.startswith(f'{stem}.'))]
		return list(dict.fromkeys(req))
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# @used-by unused
	@staticmethod
	def __scan_turn_file(tf: Path, cand_cids: Sequence[str], out: list[str]) -> None:
		DesignIssueScopeResolver.scan_turn_file(tf, cand_cids, out)
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# 2026-12-14 "Isolate unified worktree design proxy scoping across sibling subtasks": https://github.com/dmitry-ai/harness/issues/738
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	# @used-by :meth:`DesignProxyEvaluator.verify_code_entries()`
	# @used-by :meth:`DesignProxyEvaluator.verify_subtask_slice()`
	@staticmethod
	def __select_designs(index: Mapping[str, Any], roots: Sequence[Path], repo: Path | None, diff_urls: Sequence[str], turn_urls: Sequence[str]) -> list[dict[str, Any]]:
		designs = [v for v in (index.get('approved_subjects') or {}).values() if isinstance(v, dict) and ('design' == v.get('kind') or ('code_diff' == v.get('kind') and True is v.get('unified_design'))) and DesignProxyEvaluator.__unified_repo_matches(v, repo)]
		if diff_urls:
			scoped = DesignIssueScopeResolver.scoped_urls(diff_urls, roots, repo)
			r = [d for d in designs if str(d.get('issue_url') or '').strip().lower() in scoped]
		elif turn_urls:
			scoped = DesignIssueScopeResolver.scoped_urls(turn_urls, roots, repo)
			r = [d for d in designs if str(d.get('issue_url') or '').strip().lower() in scoped]
		elif None is not repo and (Path(repo).resolve() / '.git').is_file():
			r = []
		else:
			r = designs
		return r
	# @used-by :meth:`DesignProxyEvaluator.__entries_mismatch()`
	@staticmethod
	def __single_entry_mismatch(ce: Mapping[str, Any], ctx: Mapping[str, Any]) -> str | None:
		rel, syms = (str(ce.get('rel') or ''), set(ce.get('symbols') or ()))
		path_toks, sym_toks = (ctx['path_toks'], ctx['sym_toks'])
		bad_edges = DesignProxyEvaluator.__unauthorized_edges(ce, ctx['allowed'])
		if bad_edges:
			r: str | None = f"ARCH-AUDIT-GATE: Undeclared cross-module import edge(s) in {rel}: {', '.join(bad_edges)} not in approved design allowed_cross_imports."
		elif path_toks and (not DesignProxyEvaluator.__path_covered(rel, path_toks)):
			r = f"ARCH-AUDIT-GATE: Pattern-washing detected — file {rel} is outside approved design Participants ({', '.join(path_toks[:6])})."
		# 2026-12-22 "Allow explicitly declared functional lib modules in DesignProxyEvaluator": https://github.com/dmitry-ai/harness/issues/825
		# 2026-12-27
		# "Allow declared procedural modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1077
		# 2026-12-27
		# "Allow declared single-class path modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1113
		elif sym_toks and (proc := DesignProxyEvaluator.__check_declared_functional_lib(rel, ce, ctx))[0]:
			r = proc[1]
		elif sym_toks and (not any((DesignProxyEvaluator.__symbol_matches(tok, syms) for tok in sym_toks))):
			r = f"ARCH-AUDIT-GATE: Pattern-washing detected — declared Participants missing from {rel}: {', '.join(sym_toks[:8])}."
		else:
			r = None
		return r
	# @used-by :meth:`DesignProxyEvaluator.__declared_module_error()`
	# @used-by :meth:`DesignProxyEvaluator.__single_entry_mismatch()`
	# @used-by tests/101–120/115.py::T115::t5
	@staticmethod
	def __symbol_matches(tok: str, syms: set[str]) -> bool:
		# 2026-12-30
		# "Strip trailing empty parentheses in DesignProxyEvaluator.__symbol_matches":
		# https://github.com/dmitry-ai/harness/issues/1334
		return (n := tok.removesuffix('()')) in syms or ('.' in n and n.rsplit('.', 1)[-1] in syms)
	# @used-by :meth:`DesignProxyEvaluator.__single_entry_mismatch()`
	@staticmethod
	def __unauthorized_edges(ce: Mapping[str, Any], allowed: set[str]) -> list[str]:
		if not allowed:
			r: list[str] = []
		else:
			new_edges = set(ce.get('new_cross_imports') or ()) - set(ce.get('head_cross_imports') or ())
			r = sorted((e for e in new_edges if not DesignProxyEvaluator.__edge_allowed(e, allowed)))
		return r
	# 2026-12-14 "Isolate unified worktree design proxy scoping across sibling subtasks": https://github.com/dmitry-ai/harness/issues/738
	# @used-by :meth:`DesignProxyEvaluator.__has_matching_code_diff()`
	# @used-by :meth:`DesignProxyEvaluator.__select_designs()`
	@staticmethod
	def __unified_repo_matches(entry: Mapping[str, Any], repo: Path | None) -> bool:
		t_repo = str(entry.get('target_repo') or '').strip()
		if 'design' == entry.get('kind') or (not t_repo) or None is repo:
			r = True
		else:
			r = Path(t_repo).resolve().as_posix().rstrip('/').casefold() == Path(repo).resolve().as_posix().rstrip('/').casefold()
		return r
	# 2026-12-30
	# "Fix AST conflict-marker baseline handling in PreToolUse architecture proxy":
	# https://github.com/dmitry-ai/harness/issues/1409
	# @used-by :meth:`DesignProxyEvaluator.__build_pre_tool_entry()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__build_staged_entry()`
	@staticmethod
	def conflict_head_imports(repo: Path, rel: str) -> set[str]:
		from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
		from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
		gdir = ImmutableGitReadCache.resolve_git_dir(repo)
		specs = [f'{ref}:{rel}' for ref in ('CHERRY_PICK_HEAD', 'MERGE_HEAD', 'REBASE_HEAD', 'REVERT_HEAD') if None is not gdir and (gdir / ref).is_file()]
		return {e for txt in (GitBatchBlobReader.read_batch_text(repo, specs) if specs else {}).values() if txt for e in TriggerClassifier.extract_symbols(txt, rel_path=rel)['cross_imports']}
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__build_staged_entry()`
	@staticmethod
	def extract_added_issue_urls(base_text: str | None, new_text: str | None) -> list[str]:
		return DesignIssueScopeResolver.extract_added_issue_urls(base_text, new_text)
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# @used-by :meth:`Df.Harness.Arch.DesignlessCodeDiffCapSpecification.DesignlessCodeDiffCapSpecification.__has_covering_approved_design()`
	# @used-by :meth:`Df.Harness.Arch.FindingScopeSpecification.FindingScopeSpecification.__unified_design_supersedes()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__has_approved_design()`
	@staticmethod
	def resolve_parent_issue_url(issue_url: str, roots: Sequence[Path], repo: Path | None) -> str:
		return DesignIssueScopeResolver.resolve_parent_issue_url(issue_url, roots, repo)
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__unit_covered()`
	@staticmethod
	def response_unit_satisfied_by_design(unit_detail: Mapping[str, Any], index: Mapping[str, Any], parent_id: str | None, roots: Sequence[Path], *, workspace_root: Path | None=None) -> bool:
		urls = list(unit_detail.get('issue_urls') or ())
		r = False
		if 'new_problems' != unit_detail.get('section_origin') and (not unit_detail.get('has_proposal_markers')) and urls:
			scoped = DesignIssueScopeResolver.scoped_urls(urls, roots, workspace_root)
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
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# @used-by :meth:`DesignProxyEvaluator.evaluate_pre_tool_write()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__check_uncached_staged()`
	# @used-by tests/101–120/115.py::T115::t5
	# @used-by tests/101–120/115.py::T115::t6
	# @used-by tests/101–120/115.py::T115::t7
	@staticmethod
	def verify_code_entries(code_entries: Sequence[Mapping[str, Any]], index: Mapping[str, Any], roots: Sequence[Path], *, repo: Path | None, diff_urls: Sequence[str]=(), turn_urls: Sequence[str]=(), allow_code_diff_fallback: bool=False, require_symbol_on_unscoped: bool=True) -> list[str]:
		designs = DesignProxyEvaluator.__select_designs(index, roots, repo, diff_urls, turn_urls)
		if not designs:
			# 2026-12-14 "Isolate unified worktree design proxy scoping across sibling subtasks": https://github.com/dmitry-ai/harness/issues/738
			has_cd = allow_code_diff_fallback and (not diff_urls) and (not turn_urls) and DesignProxyEvaluator.__has_matching_code_diff(index, repo)
			files_s = ', '.join((str(e.get('rel') or '') for e in code_entries[:6]))
			r: list[str] = [] if has_cd else [f'ARCH-AUDIT-GATE: Staged architectural diff ({files_s}) lacks a matching approved arch-auditor receipt; run arch-prepare, invoke arch-auditor, and record with arch-record-review.']
		else:
			r = DesignProxyEvaluator.__first_design_error(designs, roots, code_entries, repo, require_symbol_on_unscoped=require_symbol_on_unscoped or bool(diff_urls or turn_urls))
		return r
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# 2026-12-14 "Isolate unified worktree design proxy scoping across sibling subtasks": https://github.com/dmitry-ai/harness/issues/738
	# @used-by :meth:`DesignProxyEvaluator.verify_pre_tool_write()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_with_design_or_worktree()`
	# @used-by tests/61–80/75.py::T75::t10
	# @used-by tests/61–80/75.py::T75::t12
	# @used-by tests/61–80/75.py::T75::t4
	# @used-by tests/61–80/75.py::T75::t6
	# @used-by tests/61–80/75.py::T75::t7
	# @used-by tests/61–80/75.py::T75::t8
	# @used-by tests/61–80/75.py::T75::t9
	@staticmethod
	def evaluate_pre_tool_write(rel: str, old_text: str | None, new_text: str, trig: Mapping[str, Any], index: Mapping[str, Any], roots: Sequence[Path], *, repo: Path | None, conversation_id: str | None) -> tuple[str, str | None]:
		from agent_tools.tdd.enforcement import _git_head_text
		has_gh = 'github.com/' in new_text
		is_git_repo = None is not repo and (Path(repo) / '.git').exists()
		# 2026-12-30
		# "Fix AST conflict-marker baseline handling in PreToolUse architecture proxy":
		# https://github.com/dmitry-ai/harness/issues/1409
		head_txt = _git_head_text(repo, rel) if is_git_repo else None
		base_txt = head_txt if is_git_repo else old_text
		diff_urls = DesignIssueScopeResolver.extract_added_issue_urls(base_txt, new_text) if has_gh else []
		turn_urls = [] if diff_urls else DesignIssueScopeResolver.active_turn_issue_urls(roots, repo, conversation_id)
		entry = DesignProxyEvaluator.__build_pre_tool_entry(rel, base_txt, new_text, Path(repo) if is_git_repo else None)
		errs = DesignProxyEvaluator.verify_code_entries([entry], index, roots, repo=repo, diff_urls=diff_urls, turn_urls=turn_urls, allow_code_diff_fallback=True, require_symbol_on_unscoped=False)
		if not errs:
			# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
			r: tuple[str, str | None] = DesignProxyEvaluator.__pre_tool_slice_result(rel, index, roots, {'conversation_id': conversation_id, 'diff_urls': diff_urls, 'repo': repo, 'turn_urls': turn_urls})
		else:
			designs = DesignProxyEvaluator.__select_designs(index, roots, repo, diff_urls, turn_urls)
			r = ('design_mismatch' if designs else 'no_governing_design', errs[0])
		return r
	# 2026-12-27 "Enforce parent design subtask slice boundaries in DesignProxyEvaluator and Enforcement": https://github.com/dmitry-ai/harness/issues/1049
	# @used-by :meth:`DesignProxyEvaluator.__pre_tool_slice_result()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__verify_staged_design()`
	# @used-by tests/101–120/115.py::T115::t9
	@staticmethod
	def verify_subtask_slice(all_rels: Sequence[str], index: Mapping[str, Any], roots: Sequence[Path], ctx: Mapping[str, Any] | None=None) -> list[str]:
		c = ctx if isinstance(ctx, Mapping) else {}
		repo, cid = (c.get('repo'), c.get('conversation_id'))
		diff_urls = tuple(c.get('diff_urls') or ())
		turn_urls = tuple(c.get('turn_urls') or ())
		if (not diff_urls) and (not turn_urls) and cid:
			turn_urls = tuple(DesignIssueScopeResolver.active_turn_issue_urls(roots, repo, cid))
		designs = DesignProxyEvaluator.__select_designs(index, roots, repo, diff_urls, turn_urls)
		return DesignProxyEvaluator.__first_slice_error(designs, all_rels, roots, {'active_urls': (*diff_urls, *turn_urls), 'conversation_id': cid, 'repo': repo, 'roots': roots}) if designs else []
	# @used-by unused
	@staticmethod
	def verify_pre_tool_write(rel: str, old_text: str | None, new_text: str, trig: Mapping[str, Any], index: Mapping[str, Any], roots: Sequence[Path], *, repo: Path | None, conversation_id: str | None) -> str | None:
		return DesignProxyEvaluator.evaluate_pre_tool_write(rel, old_text, new_text, trig, index, roots, repo=repo, conversation_id=conversation_id)[1]