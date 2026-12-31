# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
# 2026-12-31
# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1483
from Df.Harness.Arch.MutationSurfaceAuditor import MutationSurfaceAuditor
# 2026-12-31
# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1463
from Df.Harness.Arch.ReviewContextEnricher import ReviewContextEnricher
class ReviewInputProjector:
	__DEFAULT_MAX_DIFF_BYTES = 24576
	__HEAVY_MANIFEST_KEYS = frozenset({'dependency_order', 'transitive_consumers'})
	__PER_FILE_MAX_DIFF_BYTES = 8192
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`ReviewInputProjector.project()`
	@staticmethod
	def __attach_atomicity_contract(out: dict[str, Any]) -> None:
		surf = out.get('mutation_and_resource_surface')
		if isinstance(surf, list) and None is not (payload := MutationSurfaceAuditor.contract_payload(surf)):
			out['atomicity_checks_contract'] = payload
	# @used-by :meth:`ReviewInputProjector.__project_delta_context()`
	@staticmethod
	def __build_code_diffs(store_root: Path, mod_hashes: Mapping[str, Any], prev_hashes: Mapping[str, Any], *, max_bytes: int=__DEFAULT_MAX_DIFF_BYTES) -> tuple[dict[str, str], list[str]]:
		diffs: dict[str, str] = {}
		omitted: list[str] = []
		remaining = max(0, int(max_bytes))
		for rel in sorted(set(mod_hashes) | set(prev_hashes)):
			cur_sha = str(mod_hashes.get(rel) or '').strip()
			prev_sha = str(prev_hashes.get(rel) or '').strip()
			if prev_sha == cur_sha:
				continue
			if 0 >= remaining:
				omitted.append(rel)
				continue
			cur_txt = ModuleBlobStore.read_blob_text(store_root, cur_sha) if cur_sha else ''
			prev_txt = ModuleBlobStore.read_blob_text(store_root, prev_sha) if prev_sha else ''
			if None is not cur_txt and None is not prev_txt:
				patch = DeltaPinnedAudit.build_code_diff(rel, prev_txt, cur_txt, max_bytes=min(ReviewInputProjector.__PER_FILE_MAX_DIFF_BYTES, remaining))
				if patch:
					diffs[rel] = patch
					remaining = max(0, remaining - len(patch.encode('utf-8')))
		return (diffs, omitted)
	# @used-by :meth:`ReviewInputProjector.project()`
	@staticmethod
	def __compact_impact_manifest(manifest: Mapping[str, Any]) -> dict[str, Any]:
		out = {k: v for k, v in manifest.items() if k not in ReviewInputProjector.__HEAVY_MANIFEST_KEYS}
		out['dependency_order_count'] = len(manifest.get('dependency_order') or ())
		out['transitive_consumer_count'] = len(manifest.get('transitive_consumers') or ())
		out['projected_compact'] = True
		return out
	# @used-by :meth:`ReviewInputProjector.project()`
	@staticmethod
	def __narrow_ast_manifest(ast_man: Mapping[str, Any], dv: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
		active = {str(p) for p in dv.get('changed_modules_since_base') or () if str(p)}
		for f in dv.get('round1_findings') or ():
			if isinstance(f, Mapping):
				active.update((rel for rel in ast_man if FindingScopeSpecification.target_matches(f.get('target'), rel)))
		if active:
			narrowed = {rel: val for rel, val in ast_man.items() if rel in active}
			r = (narrowed, len(ast_man) - len(narrowed))
		else:
			r = (dict(ast_man), 0)
		return r
	# @used-by :meth:`ReviewInputProjector.project()`
	@staticmethod
	def __project_delta_context(store_root: Path, pkg: Mapping[str, Any], dv: Mapping[str, Any]) -> dict[str, Any]:
		out = dict(dv)
		prev_hashes = dv.get('prev_module_hashes')
		mod_hashes = pkg.get('module_hashes')
		if isinstance(prev_hashes, Mapping) and prev_hashes and isinstance(mod_hashes, Mapping):
			diffs, omitted = ReviewInputProjector.__build_code_diffs(store_root, mod_hashes, prev_hashes)
			if diffs:
				out['code_diff'] = diffs
			if omitted:
				out['code_diff_omitted'] = omitted
		return out
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.read_review_input()`
	# @used-by tests/201–220/204.py::T204::t4
	# @used-by tests/201–220/207.py::T207::t4
	# @used-by tests/201–220/207.py::T207::t7
	@staticmethod
	def project(store_root: Path, pkg: Mapping[str, Any], *, full: bool=False) -> dict[str, Any]:
		out = dict(pkg)
		dv = out.get('delta_verify_context')
		if isinstance(dv, Mapping):
			out['delta_verify_context'] = ReviewInputProjector.__project_delta_context(store_root, pkg, dv)
		if not full:
			manifest = out.get('impact_manifest')
			if isinstance(manifest, Mapping):
				out['impact_manifest'] = ReviewInputProjector.__compact_impact_manifest(manifest)
			ast_man = out.get('ast_manifest')
			if isinstance(dv, Mapping) and isinstance(ast_man, Mapping) and ast_man:
				narrowed, omitted = ReviewInputProjector.__narrow_ast_manifest(ast_man, dv)
				out['ast_manifest'] = narrowed
				if 0 < omitted:
					out['ast_manifest_omitted_count'] = omitted
			# 2026-12-31
			# "Add test-file Tier-0 checks and author_style_divergence to arch-auditor":
			# https://github.com/dmitry-ai/harness/issues/1463
			ReviewContextEnricher.project_compact_extras(out)
		# 2026-12-31
		# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
		# https://github.com/dmitry-ai/harness/issues/1483
		ReviewInputProjector.__attach_atomicity_contract(out)
		return out
