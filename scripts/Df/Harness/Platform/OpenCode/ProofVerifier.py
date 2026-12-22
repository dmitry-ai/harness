# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.RoundProofSliceSpecification import RoundProofSliceSpecification
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Platform.OpenCode.ReviewProver import ReviewProver
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.runtime_context import dfh_platform_settings
from Df.Harness.lib.runtime_instances import dfh_extract_platform_instances
from Df.Harness.lib.trace_review import dfh_verify_review_proof_core
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
class ProofVerifier:
	# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
	# @used-by :func:`agent_tools.platforms.opencode.verify_native_proof()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_03_opencode_round_slice_and_executor_verification_recomputation()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root()`
	def __init__(self, root, native: dict[str, Any], package: str | None=None, *, storage_root=None, _ops: dict[str, Any] | None=None) -> None:
		self.__root = root
		self.__native = native
		self.__package = package
		self.__storage_root = storage_root
		self.__ops = _ops or {}
	# @used-by :meth:`ProofVerifier.run()`
	def __allowed_db_paths(self) -> set[Path]:
		load_cfg = self.__ops.get('settings') or (lambda: SettingsLoader().run())
		ps_fn = self.__ops.get('platform_settings') or (lambda name: dfh_platform_settings(name, settings_fn=load_cfg))
		insts = dfh_extract_platform_instances(ps_fn('opencode'), platform='opencode', include_disabled=True)
		out: set[Path] = set()
		for item in insts.values():
			sp = item.get('system_paths') or {}
			raw = sp.get('db_path') or (str(Path(sp['data_dir']) / 'opencode.db') if sp.get('data_dir') else '')
			if raw:
				out.add(Path(raw).resolve())
		return out
	# @used-by :func:`agent_tools.platforms.opencode.verify_native_proof()`
	# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_03_opencode_round_slice_and_executor_verification_recomputation()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	# @used-by :meth:`test_platform_review_storage_root.PlatformReviewStorageRootTests.test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root()`
	def run(self) -> dict[str, Any]:
		db_raw = str(self.__native.get('native_db_path') or self.__native.get('native_log') or '').strip()
		if not db_raw:
			raise ValueError('Saved OpenCode proof lacks native_db_path')
		db_path = Path(db_raw).resolve()
		if db_path not in self.__allowed_db_paths():
			raise ValueError('Saved OpenCode proof names an unconfigured profile')
		role = StrategistTracePolicy.infer_role(self.__native)
		prover_fn = self.__ops.get('native_review_proof') or (lambda r, pid, rid, **kw: ReviewProver(r, pid, rid, _ops=self.__ops, **kw).run())
		p_kw = {'backend': db_path, 'instance': self.__native.get('instance'), 'write': False, 'role': role}
		if None is not self.__storage_root:
			p_kw['storage_root'] = self.__storage_root
		# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
		p_kw.update(RoundProofSliceSpecification.slice_kwargs(self.__native))
		live = prover_fn(self.__root, self.__native.get('parent_id', ''), self.__native.get('reviewer_id', ''), **p_kw)
		r = dfh_verify_review_proof_core(self.__root, self.__native, live, ('native_log_sha256', 'final_response_sha256', 'assignment_sha256', 'assignment_source', 'review_inputs', 'final_step', 'round_start_step', 'expected_package_sha256', 'job_id', 'observed_model', 'model_selection', 'session_root', 'storage_root'), trace_error='OpenCode review proof differs from the actual native trace', identity_error='OpenCode review proof has a different explicit project identity', storage_root=self.__storage_root)
		if self.__package and (not any((Path(item['package']).name == self.__package for item in r['review_inputs']))):
			raise ValueError('OpenCode reviewer did not verify this immutable KB review package')
		return r
