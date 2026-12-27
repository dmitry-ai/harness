# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
# 2026-11-24
# "Decompose metadata.py into modular metadata collection package":
# https://github.com/dmitry-ai/harness/issues/170
# 2026-11-26
# "Surface ask_question clarifications in journal headers and require deferral disclosure":
# https://github.com/dmitry-ai/harness/issues/376
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
_HARNESS_TOP_KEYS = HeaderRenderer.HARNESS_TOP_KEYS
_LEADING_JSON_FENCE_RE = HeaderRenderer.LEADING_JSON_FENCE_RE
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
def _is_harness_metadata_obj(obj: Any) -> bool:
	return HeaderRenderer.is_harness_metadata_obj(obj)
# @used-by :func:`Df.Harness.lib.cleanup_lifecycle_ops._step_response_time()`
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.__remote_or_built_meta()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.__saved_issue_meta()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.decorate_edit_body()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.prepend()`
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
# @used-by tests/81–100/82.py
# @used-by tests/81–100/82.py::T82::t6
# @used-by tests/81–100/82.py::T82::t7
# @used-by tests/81–100/82.py::T82::t8
def extract_leading_metadata_header(text: str) -> tuple[dict[str, Any] | None, str]:
	return HeaderRenderer.extract_leading(text)
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._build_emergency_response()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.decorate_edit_body()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.prepend()`
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
# @used-by tests/81–100/82.py::T82::t6
# @used-by tests/81–100/82.py::T82::t7
# @used-by tests/81–100/82.py::T82::t8
def prepend_metadata_header(body: str, data: dict[str, Any]) -> str:
	return HeaderRenderer.prepend(body, data)
# @used-by :func:`Df.Harness.lib.cleanup_audit_ops.dfh_record_cleanup_answer_log()`
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_problem_metadata()`
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
def render_metadata_header(data: dict[str, Any]) -> str:
	return HeaderRenderer(data).render()
# @used-by :func:`Df.Harness.lib.cleanup_audit_ops.dfh_record_cleanup_answer_log()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._record_emergency_files()`
# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.__init__()`
# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.authorize()`
# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__load_candidate()`
# @used-by :meth:`Df.Harness.Text.ResponseChecker.ResponseChecker.__check_duplicates()`
# @used-by :meth:`Df.Harness.Text.ResponseChecker.ResponseChecker.check()`
# @used-by :meth:`Df.Harness.Workflow.FinalizeStageRunner.FinalizeStageRunner.__load_latest_reply()`
# @used-by :meth:`Df.Harness.Workflow.RequestAdopter.RequestAdopter.__saved_answers()`
# @used-by :mod:`agent_tools.meta`
# @used-by :mod:`agent_tools.metadata`
def strip_leading_metadata_header(text: str) -> str:
	return HeaderRenderer.strip_leading(text)
