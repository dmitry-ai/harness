# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Harness.Platform.Codex.ExecutorMetadataReader import ExecutorMetadataReader
from Df.Harness.Platform.Codex.ProjectRegistrar import ProjectRegistrar
from Df.Harness.Platform.Codex.ProofVerifier import ProofVerifier
from Df.Harness.Platform.Codex.ReviewProver import ReviewProver
from Df.Harness.Platform.Codex.TokenSummarizer import TokenSummarizer
from Df.Harness.Platform.Codex.ToolTraceReader import ToolTraceReader
from Df.Harness.Platform.Codex.TurnScanner import TurnScanner as CodexTurnScanner
from Df.Harness.lib.codex_control import dfh_shared_control
from Df.Harness.lib.codex_metadata import dfh_codex_assignment_source as _assignment_source, dfh_codex_model as _model, dfh_codex_review_inputs as _review_inputs, dfh_codex_selection as _selection, dfh_codex_spawn as _spawn
from Df.Harness.lib.codex_trace import SUBAGENT_PARENT_CACHE as _SUBAGENT_PARENT_CACHE, dfh_actual_user_input as _actual_user_input, dfh_codex_messages as _messages, dfh_codex_native_requests, dfh_codex_paths, dfh_codex_request_scope as _request_scope, dfh_codex_require_current_binding, dfh_codex_trace, dfh_extract_codex_spawn_output_uuids as _extract_codex_spawn_output_uuids, dfh_extract_codex_target_subagents as _extract_codex_target_subagents, dfh_state_db_files as _state_db_files
from Df.Harness.lib.storage import dfh_iter_embedded_json_objects
from Df.Harness.lib.trace_common import dfh_local_uri_to_path as _local_path
from Df.Harness.lib.trace_review import dfh_reviewer_isolation_issues as reviewer_isolation_issues
from ..runtime import extract_platform_homes, platform_settings, profile_name, registration_profile_name, request_day, resolve_codex_home, resolve_codex_paths, settings
from . import trace_common as _trace_common
import subprocess
# @used-by :func:`native_answers()`
# @used-by :func:`native_executor_metadata()`
# @used-by :func:`native_review_proof()`
# @used-by :func:`native_tool_trace()`
# @used-by :func:`register()`
# @used-by :func:`verify_native_proof()`
def _cx_ops() -> dict[str, Any]:
	return {'extract_platform_homes': extract_platform_homes, 'native_review_proof': native_review_proof, 'platform_settings': platform_settings, 'registration_profile_name': registration_profile_name, 'request_day': request_day, 'settings': settings, 'shared_control': shared_control, 'shell_violations_fn': _trace_common.collect_shell_violations, 'subprocess_run': subprocess.run}
# @used-by unused
def _home(backend=None, profile=None, *, conversation_id=None):
	return _paths(backend, profile=profile, conversation_id=conversation_id)['home']
# @used-by unused
def _json_objects(value):
	return dfh_iter_embedded_json_objects(value, parse_root=False)
# @used-by :func:`_home()`
def _paths(backend=None, profile=None, *, conversation_id=None):
	return dfh_codex_paths(backend, profile=profile, conversation_id=conversation_id, platform_settings_fn=platform_settings)
# @used-by unused
def _trace(home, conversation_id, *, paths=None):
	return dfh_codex_trace(home, conversation_id, paths=paths, platform_settings_fn=platform_settings)
# @used-by unused
def native_answers(root, conversation_id, *, backend=None, instance=None):
	return CodexTurnScanner(root, conversation_id, backend=backend, instance=instance, _ops=_cx_ops()).scan()
# @used-by unused
def native_executor_metadata(root, conversation_id, *, role='primary', parent_id=None, backend=None, instance=None):
	return ExecutorMetadataReader(root, conversation_id, role=role, parent_id=parent_id, backend=backend, instance=instance, _ops=_cx_ops()).run()
# @used-by unused
def native_requests(root, conversation_id, *, backend=None, instance=None):
	return dfh_codex_native_requests(root, conversation_id, backend=backend, instance=instance, platform_settings_fn=platform_settings)
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
# 2026-12-22 "Implement round-sliced platform ReviewProver and ProofVerifier contracts": https://github.com/dmitry-ai/harness/issues/818
# @used-by :func:`_cx_ops()`
def native_review_proof(root, parent_id, reviewer_id, *, backend=None, instance=None, write=True, wait_timeout=0.0, role='AA', storage_root=None, round_start_step=None, expected_final_step=None, expected_package_sha256=None):
	kw = {k: v for k, v in (('storage_root', storage_root if None is not storage_root and str(storage_root).strip() else None), ('round_start_step', round_start_step), ('expected_final_step', expected_final_step), ('expected_package_sha256', expected_package_sha256)) if None is not v}
	return ReviewProver(root, parent_id, reviewer_id, backend=backend, instance=instance, write=write, wait_timeout=wait_timeout, role=role, _ops=_cx_ops(), **kw).run()
# @used-by unused
def native_tool_trace(root, request):
	return ToolTraceReader(root, request, _ops=_cx_ops()).run()
# @used-by unused
def register(project_dir, domain_or_topic, date_str=None):
	return ProjectRegistrar(project_dir, domain_or_topic, date_str, _ops=_cx_ops()).run()
# @used-by unused
def require_current_binding(root, conversation_id, *, backend=None, instance=None, rows=None, until=None, role='AA'):
	return dfh_codex_require_current_binding(root, conversation_id, backend=backend, instance=instance, rows=rows, until=until, role=role, platform_settings_fn=platform_settings)
# @used-by :func:`_cx_ops()`
def shared_control(request):
	return dfh_shared_control(request, platform_settings_fn=platform_settings, run_fn=subprocess.run)
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.summarize()`
def summarize(paths, bindings=None):
	return TokenSummarizer(paths, bindings=bindings).run()
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
# @used-by :func:`agent_tools.platforms.adapter()`
def verify_native_proof(root, native, package=None, *, storage_root=None):
	kw = {'storage_root': storage_root} if None is not storage_root and str(storage_root).strip() else {}
	return ProofVerifier(root, native, package, _ops=_cx_ops(), **kw).run()
