# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Platform.Antigravity.ReviewProver import ReviewProver
from Df.Harness.lib.ag_metadata import dfh_proof_paths
from Df.Harness.lib.ag_review_wait import dfh_reviewer_assigned_package
from Df.Harness.lib.trace_review import dfh_verify_review_proof_core
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class ProofVerifier:
	# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
	# @used-by :func:`agent_tools.platforms.antigravity.verify_native_proof()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_01_antigravity_nested_json_truncated_receipt_and_model_ids_slice()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_04_r2_fixes_parent_prompt_bounding_empty_slice_legacy_codex_and_ag_exit0()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_ag_and_codex_registrars_verifiers_and_title_sync()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_01_antigravity_primary_and_child_subagent_split_session_and_storage_root()`
	def __init__(self, root, native: dict[str, Any], package: str | None=None, *, storage_root=None, _ops: dict[str, Any] | None=None) -> None:
		self.__root = root
		self.__native = native
		self.__package = package
		self.__storage_root = storage_root
		self.__ops = _ops or {}
	# @used-by :func:`agent_tools.platforms.antigravity.verify_native_proof()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_01_antigravity_nested_json_truncated_receipt_and_model_ids_slice()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_04_r2_fixes_parent_prompt_bounding_empty_slice_legacy_codex_and_ag_exit0()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_ag_and_codex_registrars_verifiers_and_title_sync()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_01_antigravity_primary_and_child_subagent_split_session_and_storage_root()`
	def run(self) -> dict[str, Any]:
		paths_fn = self.__ops.get('proof_paths') or (lambda n: dfh_proof_paths(n, settings_fn=self.__ops.get('settings'), instances_fn=self.__ops.get('platform_instances')))
		paths = paths_fn(self.__native)
		role = StrategistTracePolicy.infer_role(self.__native)
		prover_fn = self.__ops.get('native_review_proof') or (lambda r, pid, rid, **kw: ReviewProver(r, pid, rid, _ops=self.__ops, **kw).run())
		p_kw = {'backend': paths['backend_dir'], 'instance': paths['instance'], 'write': False, 'role': role}
		if None is not self.__storage_root:
			p_kw['storage_root'] = self.__storage_root
		# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
		p_kw.update(RoundProofSliceSpecification.slice_kwargs(self.__native))
		live = prover_fn(self.__root, self.__native.get('parent_id', ''), self.__native.get('reviewer_id', ''), **p_kw)
		r = dfh_verify_review_proof_core(self.__root, self.__native, live, ('native_log_sha256', 'final_response_sha256', 'final_step', 'round_start_step', 'expected_package_sha256', 'review_inputs', 'job_id', 'session_root', 'storage_root'), allow_legacy_generation_model=True, storage_root=self.__storage_root)
		if self.__package and (not dfh_reviewer_assigned_package(r['native_log'], self.__package, parent_id=r.get('parent_id'), final_step=r.get('final_step'), round_start_step=r.get('round_start_step'))):
			raise ValueError('Native reviewer was not assigned this immutable KB review package')
		return r
