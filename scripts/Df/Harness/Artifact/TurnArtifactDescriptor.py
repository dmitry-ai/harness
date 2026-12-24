# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
from __future__ import annotations
from pathlib import Path
from typing import Any
import hashlib
class TurnArtifactDescriptor:
	# @used-by :func:`test_composite_answer_consumer_parity._make_turn()`
	# @used-by :func:`test_composite_answer_gate_engine._build_composite()`
	# @used-by :func:`test_deliverable_reconciliation_parity._build_sample_composite()`
	# @used-by :func:`test_plan_deliverable_pipeline._make_turn()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__fallback_disk_artifacts()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnArtifactAdapter.TurnArtifactAdapter.__build_descriptor()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnArtifactAdapter.TurnArtifactAdapter.extract_turn_artifacts()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnArtifactAdapter.TurnArtifactAdapter.__build_descriptor()`
	# @used-by :meth:`TurnArtifactDescriptor.from_dict()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_03_unprepared_journal_reconciler_packages_turn_artifacts_policy_and_cli_registry()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_01_arabic_topology_shifts_headings_and_rewrites_root_and_sub_anchors()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_02_roman_part_and_zero_heading_topologies_preserve_numbering()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_06_span_safe_crlf_inline_code_frontmatter_and_explicit_heading_ids()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_07_multiline_yaml_frontmatter_and_commonmark_backtick_spans()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_08_unmatched_multi_backtick_run_follows_commonmark_6_1()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_06_reprepare_updates_embedded_artifact_and_matches_headerless_composite()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_10_assemble_filters_private_dedups_active_inline_and_is_idempotent()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_04_composite_deliverable_honors_independent_chat_reply_and_plan_artifact_waivers()`
	def __init__(self, artifact_id: str, content: str, *, title: str='', source_uri: str='', source_path: str='', platform: str='antigravity', sha256: str='', start_step: int | None=None, end_step: int | None=None, user_facing: bool=True, request_feedback: bool=False, already_inline: bool=False, backfilled: bool=False, summary: str='') -> None:
		self.artifact_id = artifact_id
		self.content = content
		self.title = title or TurnArtifactDescriptor.default_title_for_name(artifact_id)
		self.source_uri = source_uri
		self.source_path = source_path
		self.platform = platform
		self.sha256 = sha256 or hashlib.sha256((content or '').encode('utf-8')).hexdigest()
		self.start_step = start_step
		self.end_step = end_step
		self.user_facing = user_facing
		self.request_feedback = request_feedback
		self.already_inline = already_inline
		self.backfilled = backfilled
		self.summary = summary
	# @used-by :meth:`TurnArtifactDescriptor.__init__()`
	@staticmethod
	def default_title_for_name(name: str) -> str:
		low = Path(str(name or '')).name.lower()
		known = {'implementation_plan.md': 'Implementation Plan', 'walkthrough.md': 'Walkthrough'}
		if low in known:
			r = known[low]
		else:
			stem = Path(low).stem.replace('_', ' ').replace('-', ' ').strip()
			r = stem.title() if stem else 'Artifact'
		return r
	# @used-by :meth:`Df.Harness.Artifact.DeliverableEnvelopeCodec.DeliverableEnvelopeCodec.__coerce_descriptors()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	@classmethod
	def from_dict(cls, data: dict[str, Any]) -> TurnArtifactDescriptor:
		return cls(
			str(data.get('artifact_id') or data.get('id') or '').strip(),
			str(data.get('content') or ''),
			already_inline=bool(data.get('already_inline', False)),
			backfilled=bool(data.get('backfilled', False)),
			end_step=data.get('end_step') if int is type(data.get('end_step')) else None,
			platform=str(data.get('platform') or 'antigravity').strip().lower(),
			request_feedback=bool(data.get('request_feedback', False)),
			sha256=str(data.get('sha256') or '').strip(),
			source_path=str(data.get('source_path') or '').strip(),
			source_uri=str(data.get('source_uri') or '').strip(),
			start_step=data.get('start_step') if int is type(data.get('start_step')) else None,
			summary=str(data.get('summary') or '').strip(),
			title=str(data.get('title') or '').strip(),
			user_facing=bool(data.get('user_facing', True)),
		)
	# @used-by :func:`test_composite_answer_consumer_parity._make_turn()`
	# @used-by :func:`test_composite_answer_gate_engine._build_composite()`
	# @used-by :func:`test_plan_deliverable_pipeline._make_turn()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__fallback_disk_artifacts()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnArtifactAdapter.TurnArtifactAdapter.__build_descriptor()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnArtifactAdapter.TurnArtifactAdapter.extract_turn_artifacts()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnArtifactAdapter.TurnArtifactAdapter.__build_descriptor()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_03_unprepared_journal_reconciler_packages_turn_artifacts_policy_and_cli_registry()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_10_assemble_filters_private_dedups_active_inline_and_is_idempotent()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_04_composite_deliverable_honors_independent_chat_reply_and_plan_artifact_waivers()`
	def to_dict(self) -> dict[str, Any]:
		return {
			'already_inline': self.already_inline,
			'artifact_id': self.artifact_id,
			'backfilled': self.backfilled,
			'content': self.content,
			'end_step': self.end_step,
			'platform': self.platform,
			'request_feedback': self.request_feedback,
			'sha256': self.sha256,
			'source_path': self.source_path,
			'source_uri': self.source_uri,
			'start_step': self.start_step,
			'summary': self.summary,
			'title': self.title,
			'user_facing': self.user_facing,
		}
