# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
from Df.Harness.Platform.OpenCode.ExecutorMetadataReader import ExecutorMetadataReader
from Df.Harness.Platform.OpenCode.ProofVerifier import ProofVerifier
from Df.Harness.Platform.OpenCode.ReviewProver import ReviewProver
from Df.Harness.Platform.OpenCode.TitleSyncer import TitleSyncer
from Df.Harness.Platform.OpenCode.TokenSummarizer import TokenSummarizer
from Df.Harness.Platform.OpenCode.ToolTraceReader import ToolTraceReader
from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as OpenCodeTurnScanner
from Df.Harness.lib.oc_db import dfh_oc_native_requests, dfh_oc_require_current_binding
from Df.Harness.lib.runtime_context import dfh_platform_settings
from Df.Harness.lib.trace_review import dfh_reviewer_isolation_issues as reviewer_isolation_issues
from ..runtime import settings
from . import trace_common as _trace_common
# 2026-12-12 "Implement OpenCode SQLite TurnScanner and platform adapter core": https://github.com/dmitry-ai/harness/issues/688
# @used-by :func:`native_answers()`
# @used-by :func:`native_executor_metadata()`
# @used-by :func:`native_review_proof()`
# @used-by :func:`native_tool_trace()`
# @used-by :func:`update_conversation_title()`
# @used-by :func:`verify_native_proof()`
def _oc_ops() -> dict[str, Any]:
	return {'native_review_proof': native_review_proof, 'platform_settings': lambda name: dfh_platform_settings(name, settings_fn=settings), 'settings': settings, 'shell_violations_fn': _trace_common.collect_shell_violations}
# @used-by :func:`agent_tools.platforms.adapter()`
def native_answers(root, conversation_id, *, backend=None, instance=None):
	return OpenCodeTurnScanner(root, conversation_id, backend=backend, instance=instance, _ops=_oc_ops()).scan()
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
# @used-by :func:`agent_tools.platforms.adapter()`
def native_executor_metadata(root, conversation_id, *, role='primary', parent_id=None, backend=None, instance=None):
	return ExecutorMetadataReader(root, conversation_id, role=role, parent_id=parent_id, backend=backend, instance=instance, _ops=_oc_ops()).run()
# @used-by :func:`agent_tools.platforms.adapter()`
def native_requests(root, conversation_id, *, backend=None, instance=None):
	return dfh_oc_native_requests(root, conversation_id, backend=backend, instance=instance, settings_fn=settings)
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :func:`_oc_ops()`
# @used-by :func:`agent_tools.platforms.adapter()`
# @used-by :meth:`test_arch_m92_wt3a_platform_round_slice.ArchM92Wt3aPlatformRoundSliceTests.test_03_opencode_round_slice_and_executor_verification_recomputation()`
def native_review_proof(root, parent_id, reviewer_id, *, backend=None, instance=None, write=True, wait_timeout=0.0, role='AA', storage_root=None, round_start_step=None, expected_final_step=None, expected_package_sha256=None):
	kw = {k: v for k, v in (('storage_root', storage_root if None is not storage_root and str(storage_root).strip() else None), ('round_start_step', round_start_step), ('expected_final_step', expected_final_step), ('expected_package_sha256', expected_package_sha256)) if None is not v}
	return ReviewProver(root, parent_id, reviewer_id, backend=backend, instance=instance, write=write, wait_timeout=wait_timeout, role=role, _ops=_oc_ops(), **kw).run()
# @used-by :func:`agent_tools.platforms.adapter()`
def native_tool_trace(root, request):
	return ToolTraceReader(root, request, _ops=_oc_ops()).run()
# @used-by :func:`agent_tools.platforms.adapter()`
def require_current_binding(root, conversation_id, *, backend=None, instance=None, session=None, messages=None, until=None, role='AA'):
	return dfh_oc_require_current_binding(root, conversation_id, backend=backend, instance=instance, session=session, messages=messages, until=until, role=role, settings_fn=settings)
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
# @used-by :func:`agent_tools.platforms.adapter()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.summarize()`
def summarize(paths, bindings=None, *, session_ids=None):
	return TokenSummarizer(paths, bindings=bindings, session_ids=session_ids).run()
# @used-by :func:`agent_tools.platforms.adapter()`
def update_conversation_title(conversation_id, title, *, backend=None, instance=None, paths=None, timeout=2.0):
	return TitleSyncer(conversation_id, title, backend=backend, instance=instance, paths=paths, timeout=timeout, _ops=_oc_ops()).run()
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
# @used-by :func:`agent_tools.platforms.adapter()`
def verify_native_proof(root, native, package=None, *, storage_root=None):
	kw = {'storage_root': storage_root} if None is not storage_root and str(storage_root).strip() else {}
	return ProofVerifier(root, native, package, _ops=_oc_ops(), **kw).run()
