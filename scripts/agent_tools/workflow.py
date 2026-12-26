# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
from Df.Harness.Workflow.HashCollector import HashCollector
from Df.Harness.Workflow.HealthAuditor import HealthAuditor as ProjectHealthAuditor
from Df.Harness.Workflow.KbAuditor import KbAuditor
from Df.Harness.Workflow.QuestionRegistry import QuestionRegistry as ResearchQuestionRegistry
from Df.Harness.Workflow.RegistrationStatusChecker import RegistrationStatusChecker
from Df.Harness.Workflow.StageEngine import StageEngine as WorkflowStateEngine
from Df.Harness.Workflow.StageStatusEvaluator import STAGES
from .analysis import SECTIONS, analysis_issues, publish_owned
from .evidence import evidence_issues
# @used-by :mod:`agent_tools.workflow`
def _target_complete(target, item):
	return RegistrationStatusChecker.target_complete(target, item)
# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_question_add()`
# @used-by :mod:`agent_tools.workflow`
def add_question(root, ident, question, impact, done_when, inputs, outputs, *, requirements=None, supersedes=None):
	return ResearchQuestionRegistry(root, update_fn=update).add(ident, question, impact, done_when, inputs, outputs, requirements=requirements, supersedes=supersedes)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_adopt_requests()`
# @used-by :mod:`agent_tools.workflow`
def adopt_requests(root, conversation_id, *, allow_finalized=False, backend=None, platform=None):
	return WorkflowStateEngine(root, update_fn=update).adopt_requests(conversation_id, allow_finalized=allow_finalized, backend=backend, platform=platform)
# @used-by :mod:`agent_tools.workflow`
def attachment_issues(root):
	return ProjectHealthAuditor(root).attachment_issues()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_check_project()`
# @used-by :func:`agent_tools.review.authorize()`
# @used-by :func:`complete_stage()`
# @used-by :mod:`agent_tools.workflow`
def check_project(root, *, prevalidated_analysis=None):
	from . import project_drift
	return ProjectHealthAuditor(root, analysis_issues_fn=analysis_issues, evidence_issues_fn=evidence_issues, drift_fn=project_drift.domain_drift_issues).check_project(prevalidated_analysis=prevalidated_analysis)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_question_claim()`
# @used-by :mod:`agent_tools.workflow`
def claim_question(root, ident, owner):
	return ResearchQuestionRegistry(root, update_fn=update).claim(ident, owner)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_stage()`
# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__execute_finalize_reply()`
# @used-by :mod:`agent_tools.workflow`
def complete_stage(root, stage, inputs, outputs, *, note=None):
	from . import project_drift
	from .review import authorize
	return WorkflowStateEngine(root, update_fn=update, check_project_fn=check_project, authorize_fn=authorize, drift_fn=project_drift.domain_drift_issues).complete_stage(stage, inputs, outputs, note=note)
# @used-by :mod:`agent_tools.workflow`
# @used-by tests/21–40/26.py::T26::t3
def doc4_sentence_issues(text):
	return KbAuditor.doc4_sentence_issues(text)
# @used-by :mod:`agent_tools.workflow`
def evidence_paths(root):
	return HashCollector.evidence_paths(root)
# @used-by :mod:`agent_tools.workflow`
def file_hash(path):
	return HashCollector.file_hash(path)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_question_finish()`
# @used-by :mod:`agent_tools.workflow`
def finish_question(root, ident, owner, outputs, gap=None, *, results=None):
	return ResearchQuestionRegistry(root, update_fn=update).finish(ident, owner, outputs, gap=gap, results=results)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_question_handoff()`
# @used-by :mod:`agent_tools.workflow`
def handoff(root, ident, previous_owner, new_owner, reason):
	return ResearchQuestionRegistry(root, update_fn=update).handoff(ident, previous_owner, new_owner, reason)
# @used-by :meth:`Df.Harness.Text.ReviewRecorder.ReviewRecorder.record()`
# @used-by :mod:`agent_tools.workflow`
def hashes(root, paths):
	return HashCollector(root, paths).collect()
# @used-by :mod:`agent_tools.workflow`
def kb_issues(root):
	return ProjectHealthAuditor(root).kb_issues()
# @used-by :mod:`agent_tools.workflow`
def kb_paths(root):
	return HashCollector.kb_paths(root)
# @used-by :func:`Df.Harness.lib.blocked_report_ops._standard_workflow_errors()`
# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_evaluate_check_workflow_errors()`
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_workflow_gate_resolved()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__audit_workflow_scope()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.project_metrics()`
# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_finalize_stage()`
# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_review_stage()`
# @used-by :mod:`agent_tools.workflow`
def load(root):
	return WorkflowStateEngine(root).load()
# @used-by :meth:`Df.Harness.Text.ReviewRecorder.ReviewRecorder.record()`
# @used-by :mod:`agent_tools.workflow`
def now():
	return HashCollector.utc_now()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_prepare_review()`
# @used-by :mod:`agent_tools.workflow`
def prepare_review(root, parent_id, spec=None, response=None):
	from .review import prepare
	return prepare(root, parent_id, spec, response)
# @used-by :mod:`agent_tools.workflow`
def publish_progress(root, state, *, statuses=None):
	return WorkflowStateEngine(root).publish_progress(state, statuses=statuses)
# @used-by :mod:`agent_tools.workflow`
def question_contract_issues(root, question):
	return ResearchQuestionRegistry(root).contract_issues(question)
# @used-by :mod:`agent_tools.workflow`
def questions_current(root, state):
	return ResearchQuestionRegistry(root).current(state)
# @used-by :mod:`agent_tools.workflow`
def receipt_current(root, receipt):
	return WorkflowStateEngine(root).receipt_current(receipt)
# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_sync_authorized_workflow_requests()`
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_record_answer()`
# @used-by :mod:`agent_tools.workflow`
def record_current_answer(root, response, *, journal_directory=None, request_ids=None, preauthorized=None, recorded_steps=None, turn_token=None):
	from .review import authorize
	return WorkflowStateEngine(root, update_fn=update, authorize_fn=authorize).record_current_answer(response, journal_directory=journal_directory, request_ids=request_ids, preauthorized=preauthorized, recorded_steps=recorded_steps, turn_token=turn_token)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_record_review()`
# @used-by :mod:`agent_tools.workflow`
def record_review(root, report, *, parent_id, reviewer_id, role='AA', native_evidence=None, risk=None):
	from .review import record
	return record(root, report, parent_id=parent_id, reviewer_id=reviewer_id, role=role, native_evidence=native_evidence, risk=risk)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_review_disposition()`
# @used-by :mod:`agent_tools.workflow`
def record_review_disposition(root, review_id, finding_id, status, basis, evidence, parent_id):
	from .review import disposition
	return disposition(root, review_id, finding_id, status, basis, evidence, parent_id)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_question_search()`
# @used-by :mod:`agent_tools.workflow`
def record_search(root, ident, owner, query, useful=False, method_change=None):
	return ResearchQuestionRegistry(root, update_fn=update).record_search(ident, owner, query, useful=useful, method_change=method_change)
# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_question_refresh()`
# @used-by :mod:`agent_tools.workflow`
def refresh_question(root, ident, reason):
	return ResearchQuestionRegistry(root, update_fn=update).refresh(ident, reason)
# @used-by :mod:`agent_tools.workflow`
def registration_status(root):
	return WorkflowStateEngine(root).registration_status()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_resume()`
# @used-by :mod:`agent_tools.workflow`
def resume(root, reason, request=None):
	return WorkflowStateEngine(root, update_fn=update).resume(reason, request=request)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_review_input()`
# @used-by :mod:`agent_tools.workflow`
def review_input(root, package):
	from .review import input_receipt
	return input_receipt(root, package)
# @used-by :func:`agent_tools.project_rename_verify.capture_pre_rename_snapshot()`
# @used-by :func:`agent_tools.project_rename_verify.verify_post_rename()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.project_metrics()`
# @used-by :mod:`agent_tools.workflow`
def stage_statuses(root, state):
	return WorkflowStateEngine(root).stage_statuses(state)
# @used-by :mod:`agent_tools.workflow`
def state_path(root):
	return WorkflowStateEngine(root).state_path()
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_status()`
# @used-by :mod:`agent_tools.workflow`
def status(root, *, state=None, statuses=None):
	return WorkflowStateEngine(root).status(state=state, statuses=statuses)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_unadopt_requests()`
# @used-by :mod:`agent_tools.workflow`
def unadopt_requests(root, conversation_id=None, request_ids=None):
	return WorkflowStateEngine(root, update_fn=update).unadopt_requests(conversation_id=conversation_id, request_ids=request_ids)
# @used-by :func:`Df.Harness.lib.blocked_report_ops._update_reprepared_workflow()`
# @used-by :func:`add_question()`
# @used-by :func:`adopt_requests()`
# @used-by :func:`claim_question()`
# @used-by :func:`complete_stage()`
# @used-by :func:`finish_question()`
# @used-by :func:`handoff()`
# @used-by :func:`record_current_answer()`
# @used-by :func:`record_search()`
# @used-by :func:`refresh_question()`
# @used-by :func:`resume()`
# @used-by :func:`unadopt_requests()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__post_finalize_workflow()`
# @used-by :mod:`agent_tools.workflow`
def update(root, event, change):
	return WorkflowStateEngine(root).update(event, change)
__all__ = ['ProjectHealthAuditor', 'ResearchQuestionRegistry', 'SECTIONS', 'STAGES', 'WorkflowStateEngine', '_target_complete', 'add_question', 'adopt_requests', 'analysis_issues', 'attachment_issues', 'check_project', 'claim_question', 'complete_stage', 'doc4_sentence_issues', 'evidence_issues', 'evidence_paths', 'file_hash', 'finish_question', 'handoff', 'hashes', 'kb_issues', 'kb_paths', 'load', 'now', 'prepare_review', 'publish_owned', 'publish_progress', 'question_contract_issues', 'questions_current', 'receipt_current', 'record_current_answer', 'record_review', 'record_review_disposition', 'record_search', 'refresh_question', 'registration_status', 'resume', 'review_input', 'stage_statuses', 'state_path', 'status', 'unadopt_requests', 'update']
