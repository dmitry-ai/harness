# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import json
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class HeaderRenderer:
	# 2026-12-02 "Project turn-mutated GitHub issues into journal response metadata headers": https://github.com/dmitry-ai/harness/issues/516
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
	# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
	# 2026-12-29 "Register Emergency Mode metadata key in HeaderRenderer.HARNESS_TOP_KEYS":
	# https://github.com/dmitry-ai/harness/issues/1207
	# 2026-12-30
	# "Register Freestyle Mode metadata key in HeaderRenderer.HARNESS_TOP_KEYS":
	# https://github.com/dmitry-ai/harness/issues/1306
	HARNESS_TOP_KEYS = frozenset(('Time', 'Issue', 'Issues', 'Lite Override', 'Aspect Policy', 'Emergency Mode', 'Freestyle Mode', 'Project', 'Journal', 'Agent', 'Clarifications', 'Artifacts', 'Trace'))
	LEADING_JSON_FENCE_RE = re.compile(r'^```json[ \t]*\r?\n([\s\S]*?)\r?\n```[ \t]*(?:\r?\n\r?\n|\r?\n|$)')
	# @used-by :func:`agent_tools.meta.headers.render_metadata_header()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__finalize_built_step()`
	# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_plan()`
	# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_sibling_entry()`
	# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__build_plan()`
	# @used-by :meth:`HeaderRenderer.prepend()`
	# @used-by tests/101–120/113.py::T113::t1
	# @used-by tests/101–120/113.py::T113::t2
	# @used-by tests/101–120/113.py::T113::t4
	# @used-by tests/101–120/113.py::T113::t7
	# @used-by tests/101–120/113.py::T113::t8
	# @used-by tests/241–260/243.py::T243::_build_frag
	# @used-by tests/61–80/64.py::T64::_hdr_text
	def __init__(self, data: dict[str, Any]) -> None:
		self.__data = data
	# @used-by :func:`agent_tools.meta.headers.render_metadata_header()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__finalize_built_step()`
	# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_plan()`
	# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_sibling_entry()`
	# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__build_plan()`
	# @used-by :meth:`HeaderRenderer.prepend()`
	# @used-by tests/101–120/113.py::T113::t1
	# @used-by tests/101–120/113.py::T113::t2
	# @used-by tests/101–120/113.py::T113::t4
	# @used-by tests/101–120/113.py::T113::t7
	# @used-by tests/101–120/113.py::T113::t8
	# @used-by tests/241–260/243.py::T243::_build_frag
	# @used-by tests/61–80/64.py::T64::_hdr_text
	def render(self) -> str:
		return '```json\n' + json.dumps(self.__data, ensure_ascii=False, indent='\t') + '\n```\n\n'
	# @used-by :func:`Df.Harness.lib.completion_record._group_payload_matches()`
	# @used-by :func:`Df.Harness.lib.completion_record._resolve_existing_group_payload()`
	# @used-by :func:`Df.Harness.lib.completion_record.dfh_matches_recorded_response()`
	# @used-by :func:`Df.Harness.lib.completion_record.dfh_record()`
	# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_evaluate_prepared_match()`
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_norm_journal_response_text()`
	# @used-by :func:`agent_tools.meta.headers.extract_leading_metadata_header()`
	# @used-by :meth:`Df.Harness.Grounding.DeliveredIssueTracker.DeliveredIssueTracker.__extract_response_body_urls()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__resolve_step_context()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__resolve_target_steps()`
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.__response_matches_group()`
	# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_sibling_entry()`
	# @used-by :meth:`Df.Harness.Journal.JournalCoordinateResolver.JournalCoordinateResolver.__read_file_text()`
	# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__extract_absorbed_meta()`
	# @used-by :meth:`HeaderRenderer.strip_leading()`
	# @used-by tests/101–120/113.py::T113::t7
	# @used-by tests/101–120/113.py::T113::t8
	# @used-by tests/141–160/155.py::T155::t1
	# @used-by tests/141–160/155.py::T155::t5
	# @used-by tests/141–160/155.py::T155::t9
	# @used-by tests/241–260/243.py::T243::t2
	# @used-by tests/61–80/64.py::T64::t10
	# @used-by tests/61–80/64.py::T64::t2
	@staticmethod
	def extract_leading(text: str) -> tuple[dict[str, Any] | None, str]:
		r: tuple[dict[str, Any] | None, str] = (None, text)
		m = HeaderRenderer.LEADING_JSON_FENCE_RE.match(text) if isinstance(text, str) and text.startswith('```json') else None
		if None is not m:
			try:
				parsed = json.loads(m.group(1))
			except ValueError:
				parsed = None
			if HeaderRenderer.is_harness_metadata_obj(parsed):
				r = (parsed, text[m.end():])
		return r
	# @used-by :func:`agent_tools.meta.headers._is_harness_metadata_obj()`
	# @used-by :meth:`HeaderRenderer.extract_leading()`
	# @used-by tests/141–160/155.py::T155::t5
	@staticmethod
	def is_harness_metadata_obj(obj: Any) -> bool:
		proj = obj.get('Project') if isinstance(obj, dict) else None
		has_proj = isinstance(proj, dict) and isinstance(proj.get('Path'), str) and bool(proj['Path'].strip())
		return bool(obj) and isinstance(obj, dict) and set(obj).issubset(HeaderRenderer.HARNESS_TOP_KEYS) and has_proj and any((k in obj for k in ('Time', 'Issue', 'Journal', 'Agent', 'Trace')))
	# @used-by :func:`agent_tools.meta.headers.prepend_metadata_header()`
	# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__build_response()`
	# @used-by tests/141–160/155.py::T155::t5
	@staticmethod
	def prepend(body: str, data: dict[str, Any]) -> str:
		return HeaderRenderer(data).render() + HeaderRenderer.strip_leading(body)
	# @used-by :func:`Df.Harness.lib.completion_record.dfh_matches_recorded_response()`
	# @used-by :func:`agent_tools.meta.headers.strip_leading_metadata_header()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__active_proposal_text()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.extract_units()`
	# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__compute_fields()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_scatter_banner()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__clean_body_sha()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.terminal_escalation_info()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__resolve_lite_lease()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__scatter_banner_messages()`
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.validate_terminal_escalation_response()`
	# @used-by :meth:`Df.Harness.Gate.BlockedEscalationBannerSpecification.BlockedEscalationBannerSpecification.validate_unfinished_work_response()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.__violations_for_record()`
	# @used-by :meth:`Df.Harness.Gate.EphemeralArtifactLinkSpecification.EphemeralArtifactLinkSpecification.__iter_unmasked_uris()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.__has_structured_inline_plan()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_scatter_banner()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingEvaluator.HeadingNumberingEvaluator.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.HypothesisCoverageSpecification.HypothesisCoverageSpecification.__load_issue_corpus()`
	# @used-by :meth:`Df.Harness.Issue.TurnIssueDisclosureSpecification.TurnIssueDisclosureSpecification.validate()`
	# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__validate_response_body()`
	# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__resolve_body_and_meta()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__read_excerpt()`
	# @used-by :meth:`HeaderRenderer.prepend()`
	# @used-by tests/101–120/113.py::T113::t7
	# @used-by tests/101–120/113.py::T113::t8
	@staticmethod
	def strip_leading(text: str) -> str:
		return HeaderRenderer.extract_leading(text)[1]
