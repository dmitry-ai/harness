# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import subprocess
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
# 2026-12-28
# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
# https://github.com/dmitry-ai/harness/issues/1171
from Df.Harness.Arch.DesignlessCodeDiffCapSpecification import DesignlessCodeDiffCapSpecification
# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
# 2026-12-29
# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1232
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
# 2026-12-31
# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1463
from Df.Harness.Arch.ReviewContextEnricher import ReviewContextEnricher
# 2026-12-27
# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
# https://github.com/dmitry-ai/harness/issues/1074
from Df.Harness.Arch.PreflightSourceGuards import PreflightSourceGuards
# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
from Df.Harness.Arch.SpecScopeShrinkageSpecification import SpecScopeShrinkageSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.lib.code_size_ops import dfh_build_ast_module_manifest
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
class PrePrepareStaticGate:
	__EMPTY_MANIFEST: dict[str, Any] = {'targets': [], 'direct_consumers': [], 'transitive_consumers': [], 'dependency_order': [], 'cycle_nodes': [], 'unmentioned_direct_consumers': [], 'breaking_symbol_changes': [], 'omitted_breaking_consumers': [], 'allowed_cross_imports': []}
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __effective_targets(kind: str, repo: Path | None, target_rels: Sequence[str], spec_text: str | None) -> list[str]:
		found = {str(x).strip().replace('\\', '/').lstrip('./') for x in target_rels if str(x).strip()}
		if (not found) and 'response' != kind and None is not repo and spec_text:
			repo_p = Path(repo).resolve()
			for rel in SymbolContractVerifier.extract_code_paths(spec_text):
				if rel and (not rel.startswith(('tests/', 'ꘖ/', 'ꙮ/'))) and (repo_p / rel).is_file():
					found.add(rel)
		return sorted(found)
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __filter_code_budgets(kind: str, repo: Path | None, targets: list[str], opts: Mapping[str, Any]) -> list[str]:
		# 2026-12-29
		# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
		# https://github.com/dmitry-ai/harness/issues/1216
		errs: list[str] = []
		if 'code_diff' == kind and (not opts.get('has_syntax')) and None is not repo:
			repo_p = Path(repo).resolve()
			# 2026-12-27
			# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
			# https://github.com/dmitry-ai/harness/issues/1074
			errs.extend(PreflightSourceGuards.evaluate_targets(repo_p, targets, opts))
			# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
			# 2026-12-31
			# "Run Tier-0 StagedGates preflight on target modules in PrePrepareStaticGate":
			# https://github.com/dmitry-ai/harness/issues/1582
			errs.extend((*dfh_evaluate_hot_hook_transitive_budgets(repo_p, targets), *DiffCohesionSpecification.check_preflight(repo_p, targets, opts), *PrePrepareStaticGate.__filter_staged_per_file(repo_p, targets, opts)))
		return errs
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __filter_impact_consumers(repo: Path | None, targets: list[str], spec_text: str | None, has_syntax_err: bool, *, declared_participants: Sequence[str]=()) -> tuple[list[str], dict[str, Any]]:
		if has_syntax_err or None is repo or ((not targets) and (not declared_participants)):
			r: tuple[list[str], dict[str, Any]] = ([], {k: list(v) for k, v in PrePrepareStaticGate.__EMPTY_MANIFEST.items()})
		else:
			manifest = ImpactManifestBuilder(repo).build(targets, spec_text=spec_text, declared_participants=declared_participants)
			omitted = manifest.get('omitted_breaking_consumers') or []
			if omitted:
				syms = ', '.join(sorted({f"{c['file']}:{c['symbol']}" for c in manifest.get('breaking_symbol_changes') or ()}))
				cons = ', '.join(omitted)
				errs = [f'OMITTED_BREAKING_CONSUMER: Breaking export change(s) ({syms}) omit direct production consumer(s) from files/spec: {cons}']
			else:
				errs = []
			r = (errs, manifest)
		return r
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __filter_python_modules(repo: Path | None, targets: list[str], opts: Mapping[str, Any] | None=None) -> tuple[list[str], bool]:
		# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
		# 2026-12-27
		# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
		# https://github.com/dmitry-ai/harness/issues/1074
		# 2026-12-29
		# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
		# https://github.com/dmitry-ai/harness/issues/1216
		return PreflightSourceGuards.evaluate_python_modules(repo, targets, opts)
	# 2026-12-29
	# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1216
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __guard_opts(kind: str, repo: Path | None, base_texts: Mapping[str, str | None] | None, root: Path | None) -> dict[str, Any]:
		pol = PreflightSourceGuards.resolve_policy(repo, root) if 'code_diff' == kind else None
		return {'base_texts': base_texts, 'policy': pol, 'root': root}
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __filter_spec(kind: str, spec_text: str | None, spec_validation: dict[str, Any] | None) -> list[str]:
		errs: list[str] = []
		if 'design' == kind or ('code_diff' == kind and None is not spec_text):
			res = spec_validation if None is not spec_validation else SpecValidator().validate(spec_text or '', require_full_fields=True)
			if (not res.get('valid')) or (not res.get('participants')):
				details = '; '.join((f"{it['code']}: {it['message']}" for it in res.get('issues') or ())) or 'empty declared_participants'
				errs.append(f'SPEC_FIELDS_INCOMPLETE: {details}')
		return errs
	# 2026-12-31
	# "Run Tier-0 StagedGates preflight on target modules in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1582
	# @used-by :meth:`PrePrepareStaticGate.__filter_code_budgets()`
	@staticmethod
	def __filter_staged_per_file(repo_p: Path, targets: list[str], opts: Mapping[str, Any]) -> list[str]:
		r: list[str] = []
		pol = opts.get('policy')
		if targets and (not PreflightSourceGuards.is_aspect_waived(repo_p, opts.get('root'), ('gate.arch_audit',), policy=pol)):
			from Df.Harness.Gate.StagedGates import StagedGates
			errs = StagedGates(repo_p, targets, use_index=False, policy=pol).verify_per_file(policy=pol, baseline_texts=opts.get('base_texts'))
			r = [f'PROD_STATIC_ASPECT_VIOLATION: {e}' for e in errs]
		return r
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PrePrepareStaticGate.__collect_git_candidates()`
	# @used-by :meth:`PrePrepareStaticGate.__manifest_base_texts()`
	@staticmethod
	def __diff_base_ref(repo_p: Path) -> str:
		gdir = ImmutableGitReadCache.resolve_git_dir(repo_p)
		if None is not gdir and (gdir / 'HEAD').is_file():
			h, m = (ImmutableGitReadCache.read_head_oid(repo_p), ImmutableGitReadCache.read_ref_oid(gdir, ImmutableGitReadCache.resolve_common_dir(gdir), 'refs/heads/main'))
		else:
			h, m = (next(iter(PrePrepareStaticGate.__git_lines(repo_p, 'rev-parse', '--verify', '--quiet', 'HEAD')), ''), next(iter(PrePrepareStaticGate.__git_lines(repo_p, 'rev-parse', '--verify', '--quiet', 'main')), ''))
		mb = PrePrepareStaticGate.__git_lines(repo_p, 'merge-base', 'main', 'HEAD') if h != m and bool(m) else []
		return (mb[0].strip() if mb and mb[0].strip() else 'main') if h != m and bool(m) else 'HEAD'
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`PrePrepareStaticGate.__collect_git_candidates()`
	# @used-by :meth:`PrePrepareStaticGate.__diff_base_ref()`
	@staticmethod
	def __git_lines(repo_p: Path, *args: str) -> list[str]:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo_p), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
		return cp.stdout.splitlines() if 0 == cp.returncode else []
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :meth:`PrePrepareStaticGate.__manifest_base_texts()`
	# @used-by :meth:`PrePrepareStaticGate.__scan_dirty_prod()`
	@staticmethod
	def __batch_base_texts(repo_p: Path, base_ref: str, cands: Sequence[str]) -> dict[str, str | None]:
		return GitBatchBlobReader.read_batch_text(repo_p, [f'{base_ref}:{p}' for p in cands]) if cands else {}
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :meth:`PrePrepareStaticGate.__check_comment_only_xref_drift()`
	@staticmethod
	def __has_comment_only_xref_edit(repo_p: Path, base_txt: str | None, norm: str) -> bool:
		r = False
		if None is not base_txt:
			cur_txt = (repo_p / norm).read_text(encoding='utf-8', errors='replace')
			if base_txt != cur_txt and PrePrepareStaticGate.__xref_tag_lines(base_txt) != PrePrepareStaticGate.__xref_tag_lines(cur_txt):
				r = 'comment_only' == CommentDiff(norm, base_txt, cur_txt).classify()
		return r
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`PrePrepareStaticGate.__scan_dirty_prod()`
	@staticmethod
	def __is_prod_candidate(repo_p: Path, norm: str) -> bool:
		skip = CodeClassifier.SKIP_SCAN_DIRS | frozenset({'.agents'})
		in_skip = any((part.lower() in skip for part in Path(norm).parts))
		return bool(norm) and (not in_skip) and (repo_p / norm).is_file() and ('production' == CodeClassifier(norm).classify())
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :meth:`PrePrepareStaticGate.__scan_dirty_prod()`
	@staticmethod
	def __is_semantic_diff(repo_p: Path, base_txt: str | None, norm: str) -> bool:
		if None is base_txt:
			r = True
		else:
			cur_txt = (repo_p / norm).read_text(encoding='utf-8', errors='replace')
			r = base_txt != cur_txt and CommentDiff(norm, base_txt, cur_txt).classify() not in ('comment_only', 'whitespace_only')
		return r
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PrePrepareStaticGate.check()`
	# @used-by :meth:`PrePrepareStaticGate.prepare_artifacts()`
	@staticmethod
	def __manifest_base_texts(kind: str, repo: Path | None, targets: Sequence[str], prefetched: Mapping[str, str | None] | None=None) -> dict[str, str | None] | None:
		# 2026-12-27
		# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
		# https://github.com/dmitry-ai/harness/issues/1074
		ratchet_rels = sorted({norm for t in targets if (norm := str(t).strip().replace('\\', '/').lstrip('./')) and PreflightSourceGuards.is_ratchet_target(norm)}) if 'code_diff' == kind else []
		r: dict[str, str | None] | None = {rel: prefetched[rel] for rel in ratchet_rels} if ratchet_rels and None is not prefetched and all((rel in prefetched for rel in ratchet_rels)) else None
		if ratchet_rels and None is r and None is not repo and (Path(repo).resolve() / '.git').exists():
			repo_p = Path(repo).resolve()
			base_ref = PrePrepareStaticGate.__diff_base_ref(repo_p)
			blobs = PrePrepareStaticGate.__batch_base_texts(repo_p, base_ref, [rel for rel in ratchet_rels if None is prefetched or rel not in prefetched])
			r = {rel: (prefetched[rel] if None is not prefetched and rel in prefetched else blobs.get(f'{base_ref}:{rel}')) for rel in ratchet_rels}
		return r
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`PrePrepareStaticGate.artifact_extras()`
	@staticmethod
	def __design_extras(art: dict[str, Any]) -> dict[str, Any]:
		out: dict[str, Any] = {}
		if art.get('allowed_cross_imports'):
			out['allowed_cross_imports'] = list(art['allowed_cross_imports'])
		if art.get('external_spec_excerpts'):
			out['external_spec_excerpts'] = list(art['external_spec_excerpts'])
		if True is art.get('paradigm_invariants_required'):
			out['paradigm_invariants_required'] = True
			if isinstance(art.get('paradigm_matrix'), dict):
				out['paradigm_matrix'] = art['paradigm_matrix']
		return out
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_package_payload()`
	# @used-by tests/201–220/204.py::T204::t4
	# @used-by tests/201–220/207.py::T207::t4
	# @used-by tests/201–220/207.py::T207::t8
	@staticmethod
	def artifact_extras(kind: str, artifacts: dict[str, Any] | None) -> dict[str, Any]:
		art, out = (artifacts or {}, {})
		if (manifest := art.get('impact_manifest')) and manifest.get('targets'):
			out['impact_manifest'] = manifest
		if (clusters := art.get('audit_clusters')) and 1 < len(clusters):
			out['audit_clusters'] = clusters
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		if 'design' == kind or True is art.get('unified_design'):
			out.update(PrePrepareStaticGate.__design_extras(art))
		if True is art.get('unified_design'):
			out['unified_design'] = True
		if isinstance(ast_man := art.get('ast_manifest'), dict) and ast_man:
			out['ast_manifest'] = ast_man
		# 2026-12-31
		# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
		# https://github.com/dmitry-ai/harness/issues/1463
		return ReviewContextEnricher.merge_artifact_extras(out, art)
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PrePrepareStaticGate.prepare_artifacts()`
	# @used-by :meth:`PrePrepareStaticGate.validate()`
	# @used-by tests/121–140/129.py::T129::t6
	# @used-by tests/201–220/204.py::T204::t11
	# @used-by tests/21–40/31.py::T31::t10
	# @used-by tests/21–40/31.py::T31::t11
	# @used-by tests/21–40/31.py::T31::t2
	# @used-by tests/21–40/31.py::T31::t7
	# @used-by tests/61–80/70.py
	# @used-by tests/61–80/78.py::T78::t3
	# @used-by tests/81–100/89.py::T89::t5
	# @used-by tests/81–100/89.py::T89::t6
	# @used-by tests/81–100/89.py::T89::t9
	@staticmethod
	def check(kind: str, *, spec_text: str | None=None, repo: Path | None=None, target_rels: Sequence[str]=(), spec_validation: dict[str, Any] | None=None, root: Path | None=None, strict_paradigms: bool | None=None, unified_design: bool=False, require_unified_spec: bool=False, pivot_target_sloc_cap: int | None=None, banned_boundary_classes: Sequence[str]=(), base_texts: Mapping[str, str | None] | None=None) -> dict[str, Any]:
		eff_spec = spec_validation if None is not spec_validation else (SpecValidator().validate(spec_text or '', require_full_fields=True) if 'design' == kind or ('code_diff' == kind and None is not spec_text) else None)
		violations = PrePrepareStaticGate.__filter_spec(kind, spec_text, eff_spec)
		# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
		if require_unified_spec and None is spec_text:
			violations.append('MISSING_UNIFIED_DESIGN_SPEC: Structural linked-worktree code_diff requires an architectural specification (pass --spec-file, add ## Architecture to issue-<N>.json, or record an approved design receipt)')
		sel_src = SpecValidator.selected_spec_markdown(spec_text) if spec_text else None
		targets = PrePrepareStaticGate.__effective_targets(kind, repo, target_rels, sel_src)
		# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
		resolved_bases = PrePrepareStaticGate.__manifest_base_texts(kind, repo, targets, base_texts)
		# 2026-12-29
		# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
		# https://github.com/dmitry-ai/harness/issues/1216
		guard_opts = PrePrepareStaticGate.__guard_opts(kind, repo, resolved_bases, root)
		mod_errs, has_syntax = PrePrepareStaticGate.__filter_python_modules(repo, targets, guard_opts)
		violations.extend((*mod_errs, *(SymbolContractVerifier.verify(repo, sel_src, spec_validation=eff_spec, kind=kind, unified_design=unified_design) if not has_syntax else ()), *PrePrepareStaticGate.__filter_code_budgets(kind, repo, targets, {**guard_opts, 'has_syntax': has_syntax})))
		declared = list((eff_spec or {}).get('participants') or ())
		paradigm = ParadigmInvariantSpecification.evaluate(kind, spec_text, target_rels=targets, declared_participants=declared, repo=repo, workspace_root=root, strict=strict_paradigms, unified_design=unified_design)
		violations.extend(paradigm['violations'])
		imp_errs, manifest = PrePrepareStaticGate.__filter_impact_consumers(repo, targets, sel_src, has_syntax, declared_participants=declared)
		violations.extend(imp_errs)
		# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
		ast_man = dfh_build_ast_module_manifest(repo, targets, base_texts=resolved_bases) if not has_syntax else {}
		# 2026-12-29
		# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
		# https://github.com/dmitry-ai/harness/issues/1232
		if 'code_diff' == kind and (not has_syntax) and None is not repo:
			# 2026-12-31
			# "Implement polyglot operational atomicity gate and AspectCatalog registration":
			# https://github.com/dmitry-ai/harness/issues/1470
			violations.extend(ResourceAtomicitySpecification.check_files(repo, targets, base_texts=resolved_bases))
		# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
		violations.extend(PrePrepareStaticGate.__check_pivot_constraints(spec_text, ast_man, pivot_target_sloc_cap, banned_boundary_classes))
		return {'valid': not violations, 'violations': violations, 'impact_manifest': manifest, 'paradigm': paradigm, 'ast_manifest': ast_man}
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __check_pivot_constraints(spec_text: str | None, ast_man: dict[str, Any], pivot_target_sloc_cap: int | None, banned_boundary_classes: Sequence[str]) -> list[str]:
		if None is pivot_target_sloc_cap and (not banned_boundary_classes):
			r: list[str] = []
		else:
			from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
			r = PivotDivergenceSpecification.check_pivot_constraints(spec_text, ast_man, pivot_target_sloc_cap=pivot_target_sloc_cap, banned_boundary_classes=banned_boundary_classes)
		return r
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`PrePrepareStaticGate.__has_comment_only_xref_edit()`
	@staticmethod
	def __xref_tag_lines(text: str) -> tuple[str, ...]:
		return tuple((s for ln in text.splitlines() if (s := ln.strip()).startswith(('# @used-by', '# @uses', '# @see'))))
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :meth:`PrePrepareStaticGate.__eval_code_diff_files()`
	@staticmethod
	def __check_comment_only_xref_drift(repo_p: Path, passed: set[str], prod_cands: Sequence[str], blobs: dict[str, str | None], base_ref: str) -> list[str]:
		cands = [norm for norm in prod_cands if norm.endswith('.py') and norm not in passed and PrePrepareStaticGate.__has_comment_only_xref_edit(repo_p, blobs.get(f'{base_ref}:{norm}'), norm)]
		r: list[str] = []
		if cands:
			from Df.Harness.Xref.Python.Syncer import Syncer
			chk = Syncer.check_repo(repo_p, files=cands)
			if not chk['valid']:
				r = [f"UNDECLARED_XREF_COMMENT_DRIFT: out-of-scope comment-only production file(s) have xref drift: {'; '.join(chk['issues'][:5])}"]
		return r
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PrePrepareStaticGate.__eval_code_diff_files()`
	# @used-by :meth:`PrePrepareStaticGate.dirty_production_files()`
	@staticmethod
	def __scan_dirty_prod(repo_p: Path, extra_rels: Sequence[str]=()) -> tuple[str, list[str], dict[str, str | None], list[str], list[str]]:
		raw, base_ref = PrePrepareStaticGate.__collect_git_candidates(repo_p)
		prod_cands = sorted({norm for item in raw if PrePrepareStaticGate.__is_prod_candidate(repo_p, norm := item.strip().replace('\\', '/').lstrip('./'))})
		# 2026-12-27
		# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
		# https://github.com/dmitry-ai/harness/issues/1074
		blobs = PrePrepareStaticGate.__batch_base_texts(repo_p, base_ref, sorted({*prod_cands, *(rel for rel in extra_rels if PreflightSourceGuards.is_ratchet_target(rel))}))
		dirty = [norm for norm in prod_cands if PrePrepareStaticGate.__is_semantic_diff(repo_p, blobs.get(f'{base_ref}:{norm}'), norm)]
		return (base_ref, prod_cands, blobs, dirty, raw)
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PrePrepareStaticGate.__raise_pre_errors()`
	# @used-by :meth:`PrePrepareStaticGate.check_code_diff_files()`
	@staticmethod
	def __eval_code_diff_files(repo: Path | None, target_rels: Sequence[str], *, strict: bool=False) -> tuple[list[str], dict[str, str | None] | None, tuple[list[str], str] | None]:
		errs, prefetched, git_ctx = ([], None, None)
		if strict and None is not repo and (Path(repo).resolve() / '.git').exists():
			repo_p = Path(repo).resolve()
			passed = {str(x).strip().replace('\\', '/').lstrip('./') for x in target_rels if str(x).strip()}
			base_ref, prod_cands, blobs, dirty, raw = PrePrepareStaticGate.__scan_dirty_prod(repo_p, sorted(passed))
			# 2026-12-27
			# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
			# https://github.com/dmitry-ai/harness/issues/1074
			prefetched, git_ctx = ({rel: blobs.get(f'{base_ref}:{rel}') for rel in passed if PreflightSourceGuards.is_ratchet_target(rel)}, (raw, base_ref))
			if not passed:
				errs.append('EMPTY_CODE_DIFF_MODULES: code_diff package inside Git repository requires at least one existing production module')
			else:
				if (missing := sorted((rel for rel in dirty if rel not in passed))):
					errs.append(f"OMITTED_DIRTY_PRODUCTION_FILE: code_diff omits dirty production file(s): {', '.join(missing)}")
				errs.extend(PrePrepareStaticGate.__check_comment_only_xref_drift(repo_p, passed, prod_cands, blobs, base_ref))
		return (errs, prefetched, git_ctx)
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by tests/1–20/6.py::T6::t10
	@staticmethod
	def check_code_diff_files(repo: Path | None, target_rels: Sequence[str], *, strict: bool=False) -> list[str]:
		# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
		return PrePrepareStaticGate.__eval_code_diff_files(repo, target_rels, strict=strict)[0]
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`PrePrepareStaticGate.__scan_dirty_prod()`
	@staticmethod
	def __collect_git_candidates(repo_p: Path) -> tuple[list[str], str]:
		diff_h = PrePrepareStaticGate.__git_lines(repo_p, 'diff', '--name-only', 'HEAD')
		raw = diff_h if diff_h else PrePrepareStaticGate.__git_lines(repo_p, 'diff', '--cached', '--name-only')
		raw.extend(PrePrepareStaticGate.__git_lines(repo_p, 'ls-files', '--others', '--exclude-standard'))
		# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
		base_ref = PrePrepareStaticGate.__diff_base_ref(repo_p)
		if 'HEAD' != base_ref:
			raw.extend(PrePrepareStaticGate.__git_lines(repo_p, 'diff', '--name-only', 'main...HEAD'))
		return (raw, base_ref)
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__changed_code_diff_files()`
	# @used-by tests/1–20/6.py::T6::t10
	@staticmethod
	def dirty_production_files(repo: Path | None) -> list[str]:
		# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
		return PrePrepareStaticGate.__scan_dirty_prod(Path(repo).resolve())[3] if None is not repo and (Path(repo).resolve() / '.git').exists() else []
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PrePrepareStaticGate.prepare_artifacts()`
	@staticmethod
	def __raise_pre_errors(kind: str, repo: Path | None, modules: dict[str, dict[str, Any]], strict_code_diff_files: bool, remediation_errors: Sequence[str]) -> tuple[dict[str, str | None] | None, tuple[list[str], str] | None]:
		cd_errs, prefetched, git_ctx = PrePrepareStaticGate.__eval_code_diff_files(repo, list(modules), strict=strict_code_diff_files) if 'code_diff' == kind else ([], None, None)
		if (pre_errs := list(remediation_errors) + cd_errs):
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(pre_errs))
		return (prefetched, git_ctx)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	# @used-by tests/101–120/115.py::T115::t4
	# @used-by tests/21–40/31.py::T31::t7
	# @used-by tests/61–80/70.py::T70::t9
	@staticmethod
	def prepare_artifacts(kind: str, *, spec_text: str | None, response_text: str | None, repo: Path | None, modules: dict[str, dict[str, Any]], root: Path | None=None, unified_design: bool=False, require_unified_spec: bool=False, strict_code_diff_files: bool=False, remediation_errors: Sequence[str]=(), ledger_entry: Mapping[str, Any] | None=None) -> dict[str, Any]:
		# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
		prefetched, git_ctx = ReviewContextEnricher.unpack_pre_result(PrePrepareStaticGate.__raise_pre_errors(kind, repo, modules, strict_code_diff_files, remediation_errors))
		check_spec = spec_text if None is not spec_text else response_text
		need_spec = 'design' == kind or None is not check_spec
		spec_res = SpecValidator().validate(check_spec or '', require_full_fields='response' != kind) if need_spec else {'valid': True, 'specs': [], 'patterns': [], 'participants': [], 'idiom_exceptions': [], 'issues': []}
		chk = PrePrepareStaticGate.check(kind, spec_text=check_spec, repo=repo, target_rels=list(modules), spec_validation=spec_res if need_spec else None, root=root, unified_design=unified_design, require_unified_spec=require_unified_spec, pivot_target_sloc_cap=(ledger_entry or {}).get('pivot_target_sloc_cap'), banned_boundary_classes=(ledger_entry or {}).get('banned_boundary_classes') or (), base_texts=prefetched)
		if not chk['valid']:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(chk['violations']))
		# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
		# 2026-12-28
		# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
		# https://github.com/dmitry-ai/harness/issues/1171
		# 2026-12-31
		# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
		# https://github.com/dmitry-ai/harness/issues/1463
		test_errs, ctx_extras = ReviewContextEnricher.evaluate_and_collect(kind, repo, list(modules), {'git_ctx': git_ctx, 'root': root})
		post_errs = [*SpecScopeShrinkageSpecification.evaluate_round2(kind, check_spec, ledger_entry, {'base_texts': PrePrepareStaticGate.__manifest_base_texts(kind, repo, (*modules, *((ledger_entry or {}).get('round1_flagged_modules') or ())), prefetched) or prefetched, 'modules': modules, 'repo': repo, 'root': root}), *DesignlessCodeDiffCapSpecification.evaluate(kind, modules, chk['ast_manifest'], {'issue_url': (ledger_entry or {}).get('issue_url'), 'repo': repo, 'root': root, 'unified_design': unified_design}), *test_errs]
		if post_errs:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(post_errs))
		impact_manifest = chk['impact_manifest']
		spec_errs, excerpts = EvidenceMementoHydrator.hydrate(root, SpecValidator.selected_spec_markdown(check_spec) if check_spec else None, repo=repo, kind=kind, unified_design=unified_design)
		if spec_errs:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(spec_errs))
		cluster_cands = DeltaPinnedAudit.select_cluster_candidates(modules, spec_res['participants'])
		audit_clusters = DeltaPinnedAudit.partition_clusters(cluster_cands, dependency_order=impact_manifest.get('dependency_order') or ())
		return {'spec_validation': spec_res, 'impact_manifest': impact_manifest, 'allowed_cross_imports': list(impact_manifest.get('allowed_cross_imports') or ()), 'external_spec_excerpts': excerpts, 'paradigm_invariants_required': bool(chk['paradigm']['required']), 'paradigm_matrix': chk['paradigm'], 'ast_manifest': chk['ast_manifest'], 'cluster_candidates': cluster_cands, 'audit_clusters': audit_clusters, 'unified_design': bool(unified_design), **ctx_extras}
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by unused
	@staticmethod
	def validate(kind: str, *, spec_text: str | None=None, repo: Path | None=None, target_rels: Sequence[str]=(), spec_validation: dict[str, Any] | None=None, root: Path | None=None) -> dict[str, Any]:
		res = PrePrepareStaticGate.check(kind, spec_text=spec_text, repo=repo, target_rels=target_rels, spec_validation=spec_validation, root=root)
		if not res['valid']:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(res['violations']))
		return res['impact_manifest']
