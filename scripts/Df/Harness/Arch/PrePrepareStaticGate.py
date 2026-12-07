# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
import ast
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
class PrePrepareStaticGate:
	__EMPTY_MANIFEST: dict[str, Any] = {'targets': [], 'direct_consumers': [], 'transitive_consumers': [], 'dependency_order': [], 'cycle_nodes': [], 'unmentioned_direct_consumers': [], 'breaking_symbol_changes': [], 'omitted_breaking_consumers': [], 'allowed_cross_imports': []}
	# @used-by :meth:`PrePrepareStaticGate.__filter_python_modules()`
	@staticmethod
	def __check_python_file(repo_p: Path, rel: str) -> tuple[str | None, bool]:
		fpath = repo_p / rel
		err: str | None = None
		syntax_err = False
		if rel.endswith('.py') and fpath.is_file():
			try:
				tree = ast.parse(fpath.read_text(encoding='utf-8', errors='replace'), filename=rel)
			except SyntaxError as exc:
				syntax_err = True
				err = f'AST_SYNTAX_ERROR: {rel}:{exc.lineno or 0} {exc.msg}'
			else:
				if PrePrepareStaticGate.__requires_single_class(rel):
					classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
					stem = Path(rel).stem
					if [stem] != classes:
						err = f'SINGLE_CLASS_MODULE_VIOLATION: {rel} must define exactly one top-level class named {stem}, found {classes}'
		return (err, syntax_err)
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __effective_targets(repo: Path | None, target_rels: Sequence[str], spec_text: str | None) -> list[str]:
		found = {str(x).strip().replace('\\', '/').lstrip('./') for x in target_rels if str(x).strip()}
		if (not found) and None is not repo and spec_text:
			repo_p = Path(repo).resolve()
			for rel in SymbolContractVerifier.extract_code_paths(spec_text):
				if rel and (not rel.startswith(('tests/', '\ua616/', '\ua66e/'))) and (repo_p / rel).is_file():
					found.add(rel)
		return sorted(found)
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
	def __filter_python_modules(repo: Path | None, targets: list[str]) -> tuple[list[str], bool]:
		errs: list[str] = []
		has_syntax = False
		if None is not repo:
			repo_p = Path(repo).resolve()
			for rel in targets:
				err, syn = PrePrepareStaticGate.__check_python_file(repo_p, rel)
				if None is not err:
					errs.append(err)
				if syn:
					has_syntax = True
		return (errs, has_syntax)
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
	# @used-by :meth:`PrePrepareStaticGate.__check_python_file()`
	@staticmethod
	def __requires_single_class(rel: str) -> bool:
		parts = Path(rel).parts
		return rel.startswith(('scripts/Df/Harness/', 'Df/Harness/')) and 'lib' not in parts and '__init__.py' != Path(rel).name
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_package_payload()`
	@staticmethod
	def artifact_extras(kind: str, artifacts: dict[str, Any] | None) -> dict[str, Any]:
		art = artifacts or {}
		out: dict[str, Any] = {}
		manifest = art.get('impact_manifest')
		if manifest and manifest.get('targets'):
			out['impact_manifest'] = manifest
		clusters = art.get('audit_clusters')
		if clusters and 1 < len(clusters):
			out['audit_clusters'] = clusters
		allowed = art.get('allowed_cross_imports') or ()
		if 'design' == kind and allowed:
			out['allowed_cross_imports'] = list(allowed)
		# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
		excerpts = art.get('external_spec_excerpts') or ()
		if 'design' == kind and excerpts:
			out['external_spec_excerpts'] = list(excerpts)
		# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
		if 'design' == kind and True is art.get('paradigm_invariants_required'):
			out['paradigm_invariants_required'] = True
			if isinstance(art.get('paradigm_matrix'), dict):
				out['paradigm_matrix'] = art['paradigm_matrix']
		return out
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`PrePrepareStaticGate.prepare_artifacts()`
	# @used-by :meth:`PrePrepareStaticGate.validate()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_01_spec_validator_and_preprepare_extract_link6_blob_paths()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_02_symbol_contract_verifier_catches_missing_readonly_member_and_planned_multiclass()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_03_symbol_contract_verifier_catches_xref_builtin_method_collision()`
	@staticmethod
	def check(kind: str, *, spec_text: str | None=None, repo: Path | None=None, target_rels: Sequence[str]=(), spec_validation: dict[str, Any] | None=None, root: Path | None=None, strict_paradigms: bool | None=None) -> dict[str, Any]:
		eff_spec = spec_validation if None is not spec_validation else (SpecValidator().validate(spec_text or '', require_full_fields=True) if 'design' == kind or ('code_diff' == kind and None is not spec_text) else None)
		violations = PrePrepareStaticGate.__filter_spec(kind, spec_text, eff_spec)
		targets = PrePrepareStaticGate.__effective_targets(repo, target_rels, spec_text)
		mod_errs, has_syntax = PrePrepareStaticGate.__filter_python_modules(repo, targets)
		violations.extend(mod_errs)
		if not has_syntax:
			violations.extend(SymbolContractVerifier.verify(repo, spec_text, spec_validation=eff_spec, kind=kind))
		declared = list((eff_spec or {}).get('participants') or ())
		paradigm = ParadigmInvariantSpecification.evaluate(kind, spec_text, target_rels=targets, declared_participants=declared, repo=repo, workspace_root=root, strict=strict_paradigms)
		violations.extend(paradigm['violations'])
		imp_errs, manifest = PrePrepareStaticGate.__filter_impact_consumers(repo, targets, spec_text, has_syntax, declared_participants=declared)
		violations.extend(imp_errs)
		return {'valid': not violations, 'violations': violations, 'impact_manifest': manifest, 'paradigm': paradigm}
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	@staticmethod
	def prepare_artifacts(kind: str, *, spec_text: str | None, response_text: str | None, repo: Path | None, modules: dict[str, dict[str, Any]], root: Path | None=None) -> dict[str, Any]:
		spec_src = spec_text if None is not spec_text else (response_text or '')
		spec_res = SpecValidator().validate(spec_src, require_full_fields='response' != kind)
		chk = PrePrepareStaticGate.check(kind, spec_text=spec_text, repo=repo, target_rels=list(modules), spec_validation=spec_res, root=root)
		if not chk['valid']:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(chk['violations']))
		impact_manifest = chk['impact_manifest']
		spec_errs, excerpts = EvidenceMementoHydrator.hydrate(root, spec_text, repo=repo, kind=kind)
		if spec_errs:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(spec_errs))
		cluster_cands = DeltaPinnedAudit.select_cluster_candidates(modules, spec_res['participants'])
		audit_clusters = DeltaPinnedAudit.partition_clusters(cluster_cands, dependency_order=impact_manifest.get('dependency_order') or ())
		allowed_imports = list(impact_manifest.get('allowed_cross_imports') or ())
		return {'spec_validation': spec_res, 'impact_manifest': impact_manifest, 'allowed_cross_imports': allowed_imports, 'external_spec_excerpts': excerpts, 'paradigm_invariants_required': bool(chk['paradigm']['required']), 'paradigm_matrix': chk['paradigm'], 'cluster_candidates': cluster_cands, 'audit_clusters': audit_clusters}
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_01_paradigm_matrix_taxonomic_orthogonality_invariants_and_scoped_activation()`
	@staticmethod
	def validate(kind: str, *, spec_text: str | None=None, repo: Path | None=None, target_rels: Sequence[str]=(), spec_validation: dict[str, Any] | None=None, root: Path | None=None) -> dict[str, Any]:
		res = PrePrepareStaticGate.check(kind, spec_text=spec_text, repo=repo, target_rels=target_rels, spec_validation=spec_validation, root=root)
		if not res['valid']:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(res['violations']))
		return res['impact_manifest']
