# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Platform.Codex.ReviewProver import ReviewProver
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.runtime_context import dfh_platform_settings
from Df.Harness.lib.runtime_instances import dfh_extract_platform_homes
from Df.Harness.lib.trace_review import dfh_verify_review_proof_core
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class ProofVerifier:
	# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
	# @used-by :func:`agent_tools.platforms.codex.verify_native_proof()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_02_codex_round_slice_and_executor_verification_recomputation()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_04_r2_fixes_parent_prompt_bounding_empty_slice_legacy_codex_and_ag_exit0()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_05_r3_fixes_codex_trailing_token_count_r1_survival_and_prompt_bounds()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_ag_and_codex_registrars_verifiers_and_title_sync()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_02_codex_review_prover_and_verifier_split_session_and_storage_root()`
	def __init__(self, root, native: dict[str, Any], package: str | None=None, *, storage_root=None, _ops: dict[str, Any] | None=None) -> None:
		self.__root = root
		self.__native = native
		self.__package = package
		self.__storage_root = storage_root
		self.__ops = _ops or {}
	# @used-by :func:`agent_tools.platforms.codex.verify_native_proof()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_02_codex_round_slice_and_executor_verification_recomputation()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_04_r2_fixes_parent_prompt_bounding_empty_slice_legacy_codex_and_ag_exit0()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_05_r3_fixes_codex_trailing_token_count_r1_survival_and_prompt_bounds()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	# @used-by :meth:`test_df_harness_s11_wave2d_platform_cov.DfHarnessS11Wave2dPlatformCovTests.test_ag_and_codex_registrars_verifiers_and_title_sync()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_02_codex_review_prover_and_verifier_split_session_and_storage_root()`
	def run(self) -> dict[str, Any]:
		load_cfg = self.__ops.get('settings') or (lambda: SettingsLoader().run())
		ps_fn = self.__ops.get('platform_settings') or (lambda name: dfh_platform_settings(name, settings_fn=load_cfg))
		homes_fn = self.__ops.get('extract_platform_homes') or dfh_extract_platform_homes
		home = Path(self.__native.get('native_profile_home', '')).resolve()
		role = StrategistTracePolicy.infer_role(self.__native)
		allowed_homes = [Path(value).resolve() for value in homes_fn(ps_fn('codex'), platform='codex', include_disabled=True).values()]
		if home not in allowed_homes:
			raise ValueError('Saved Codex proof names an unconfigured profile')
		prover_fn = self.__ops.get('native_review_proof') or (lambda r, pid, rid, **kw: ReviewProver(r, pid, rid, _ops=self.__ops, **kw).run())
		p_kw = {'backend': home, 'instance': self.__native.get('instance'), 'write': False, 'role': role}
		if None is not self.__storage_root:
			p_kw['storage_root'] = self.__storage_root
		# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
		p_kw.update(RoundProofSliceSpecification.slice_kwargs(self.__native))
		live = prover_fn(self.__root, self.__native.get('parent_id', ''), self.__native.get('reviewer_id', ''), **p_kw)
		r = dfh_verify_review_proof_core(self.__root, self.__native, live, ('native_log_sha256', 'final_response_sha256', 'assignment_sha256', 'assignment_source', 'review_inputs', 'final_step', 'round_start_step', 'expected_package_sha256', 'job_id', 'observed_model', 'model_selection', 'session_root', 'storage_root'), trace_error='Codex review proof differs from the actual native trace', identity_error='Codex review proof has a different explicit project identity', storage_root=self.__storage_root)
		if self.__package and (not any((Path(item['package']).name == self.__package for item in r['review_inputs']))):
			raise ValueError('Codex reviewer did not verify this immutable KB review package')
		return r
