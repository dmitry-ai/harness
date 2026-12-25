# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by unused
def _resolve_platform_and_backend(platform, backend, instance, conversation_id=None):
	return _resolve_target(platform, backend, instance, conversation_id=conversation_id)[:2]
# @used-by :func:`_resolve_platform_and_backend()`
def _resolve_target(platform, backend, instance, conversation_id=None):
	return MetricsSummarizer.resolve_target(platform, backend, instance, conversation_id=conversation_id)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_native_executor_metadata()`
# @used-by :func:`record_executor_metadata()`
def native_executor_metadata(root, conversation_id, *, role='primary', parent_id=None, platform=None, backend=None, instance=None, write=False):
	return MetricsSummarizer.native_executor_metadata(root, conversation_id, role=role, parent_id=parent_id, platform=platform, backend=backend, instance=instance, write=write)
# @used-by :meth:`Df.Harness.Workflow.RequestAdopter.RequestAdopter.adopt()`
def native_requests(root, conversation_id, *, backend=None, platform=None, instance=None):
	return MetricsSummarizer.native_requests(root, conversation_id, backend=backend, platform=platform, instance=instance)
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_native_review_proof()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__fetch_proof()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.authenticate_report()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.authenticate_strategist_report()`
def native_review_proof(root, parent_id, reviewer_id, *, backend=None, write=True, platform=None, instance=None, wait_timeout=0.0, role='AA', storage_root=None, round_start_step=None, expected_final_step=None, expected_package_sha256=None):
	return MetricsSummarizer.native_review_proof(root, parent_id, reviewer_id, backend=backend, write=write, platform=platform, instance=instance, wait_timeout=wait_timeout, role=role, storage_root=storage_root, round_start_step=round_start_step, expected_final_step=expected_final_step, expected_package_sha256=expected_package_sha256)
# @used-by :meth:`Df.Harness.Experiment.ArtifactIngestor.ArtifactIngestor.__ingest_trace()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactVerifier.ArtifactVerifier.__verify_trace()`
def native_tool_trace(root, request):
	return MetricsSummarizer.native_tool_trace(root, request)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_metrics()`
def project_metrics(root):
	return MetricsSummarizer.project_metrics(root)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_native_executor_metadata()`
def record_executor_metadata(root, conversation_id, *, role='primary', parent_id=None, platform=None, backend=None, instance=None):
	return native_executor_metadata(root, conversation_id, role=role, parent_id=parent_id, platform=platform, backend=backend, instance=instance, write=True)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_metrics()`
def summarize(paths, bindings=None):
	return MetricsSummarizer(paths, bindings).summarize()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_metrics()`
def summarize_instance(conversation_id, *, instance=None, platform=None, bindings=None):
	return MetricsSummarizer.summarize_instance(conversation_id, instance=instance, platform=platform, bindings=bindings)
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_saved_evidence()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.authenticate_report()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.authenticate_strategist_report()`
# @used-by :meth:`Df.Harness.Review.NativeProofVerifier.NativeProofVerifier.verify()`
# @used-by :meth:`Df.Harness.Review.ReportAuthenticator.ReportAuthenticator.__auth_independent()`
def verify_native_proof(root, native, package=None, *, storage_root=None):
	return MetricsSummarizer.verify_native_proof(root, native, package=package, storage_root=storage_root)
# @used-by unused
def wire_fields(data):
	return MetricsSummarizer.wire_fields(data)
