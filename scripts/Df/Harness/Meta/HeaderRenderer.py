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
	HARNESS_TOP_KEYS = frozenset(('Time', 'Issue', 'Issues', 'Lite Override', 'Aspect Policy', 'Project', 'Journal', 'Agent', 'Clarifications', 'Artifacts', 'Trace'))
	LEADING_JSON_FENCE_RE = re.compile(r'^```json[ \t]*\r?\n([\s\S]*?)\r?\n```[ \t]*(?:\r?\n\r?\n|\r?\n|$)')
	# @used-by :func:`agent_tools.meta.headers.render_metadata_header()`
	# @used-by :func:`test_artifact_backfill_reconciler._seed_prepared_journal()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__finalize_built_step()`
	# @used-by :meth:`HeaderRenderer.prepend()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_06_multistep_backfill_preserves_canonical_first_step_response_file()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	def __init__(self, data: dict[str, Any]) -> None:
		self.__data = data
	# @used-by :func:`agent_tools.meta.headers.render_metadata_header()`
	# @used-by :func:`test_artifact_backfill_reconciler._seed_prepared_journal()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__finalize_built_step()`
	# @used-by :meth:`HeaderRenderer.prepend()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_06_multistep_backfill_preserves_canonical_first_step_response_file()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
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
	# @used-by :meth:`HeaderRenderer.strip_leading()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_02_journal_header_projects_aspect_policy_block_and_preserves_clean_body_sha()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	# @used-by :meth:`test_journal_metadata_issues_block.JournalMetadataIssuesBlockTests.test_builders_build_journal_emits_optional_issues_block_and_preserves_body_sha256()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_05_answer_preparer_and_reprepare_two_phase_header_telemetry()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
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
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	# @used-by :meth:`test_journal_metadata_issues_block.JournalMetadataIssuesBlockTests.test_builders_build_journal_emits_optional_issues_block_and_preserves_body_sha256()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	@staticmethod
	def is_harness_metadata_obj(obj: Any) -> bool:
		proj = obj.get('Project') if isinstance(obj, dict) else None
		has_proj = isinstance(proj, dict) and isinstance(proj.get('Path'), str) and bool(proj['Path'].strip())
		return bool(obj) and isinstance(obj, dict) and set(obj).issubset(HeaderRenderer.HARNESS_TOP_KEYS) and has_proj and any((k in obj for k in ('Time', 'Issue', 'Journal', 'Agent', 'Trace')))
	# @used-by :func:`agent_tools.meta.headers.prepend_metadata_header()`
	# @used-by :func:`test_deliverable_reconciliation_parity._build_sample_composite()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_02_journal_header_projects_aspect_policy_block_and_preserves_clean_body_sha()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	# @used-by :meth:`test_journal_metadata_issues_block.JournalMetadataIssuesBlockTests.test_builders_build_journal_emits_optional_issues_block_and_preserves_body_sha256()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_preamble_candidate_metadata_header_and_missing_legacy_package()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_turn_issue_disclosure_specification_rejects_omitted_mutations_and_allows_fetch_or_disclosed()`
	@staticmethod
	def prepend(body: str, data: dict[str, Any]) -> str:
		return HeaderRenderer(data).render() + HeaderRenderer.strip_leading(body)
	# @used-by :func:`Df.Harness.lib.completion_record.dfh_matches_recorded_response()`
	# @used-by :func:`agent_tools.meta.headers.strip_leading_metadata_header()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__active_proposal_text()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.extract_units()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_scatter_banner()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__clean_body_sha()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__resolve_lite_lease()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__scatter_banner_messages()`
	# @used-by :meth:`Df.Harness.Gate.EphemeralArtifactLinkSpecification.EphemeralArtifactLinkSpecification.__iter_unmasked_uris()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.__has_structured_inline_plan()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_scatter_banner()`
	# @used-by :meth:`Df.Harness.Grounding.HeadingNumberingEvaluator.HeadingNumberingEvaluator.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.HypothesisCoverageSpecification.HypothesisCoverageSpecification.__load_issue_corpus()`
	# @used-by :meth:`Df.Harness.Issue.TurnIssueDisclosureSpecification.TurnIssueDisclosureSpecification.validate()`
	# @used-by :meth:`HeaderRenderer.prepend()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e()`
	# @used-by :meth:`test_journal_metadata_issues_block.JournalMetadataIssuesBlockTests.test_builders_build_journal_emits_optional_issues_block_and_preserves_body_sha256()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_09_journal_header_blocks_builders_renderer_telemetry_and_clean_body_sha()`
	@staticmethod
	def strip_leading(text: str) -> str:
		return HeaderRenderer.extract_leading(text)[1]
