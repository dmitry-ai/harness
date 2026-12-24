# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
from Df.Harness.lib.artifact_envelope_ops import dfh_extract_artifact_blocks, dfh_extract_comparable_chat_body, dfh_has_artifact_envelope, dfh_strip_markers_only
class DeliverableEnvelopeCodec:
	# @used-by :meth:`DeliverableEnvelopeCodec.build()`
	@staticmethod
	def __coerce_descriptors(artifacts: Sequence[TurnArtifactDescriptor | dict[str, Any]]) -> list[TurnArtifactDescriptor]:
		out: list[TurnArtifactDescriptor] = []
		for item in artifacts or ():
			if isinstance(item, TurnArtifactDescriptor):
				out.append(item)
			elif isinstance(item, dict):
				out.append(TurnArtifactDescriptor.from_dict(item))
		return out
	# @used-by :func:`test_composite_answer_gate_engine._build_composite()`
	# @used-by :func:`test_deliverable_reconciliation_parity._build_sample_composite()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.assemble_for_turn()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__process_step()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_01_arabic_topology_shifts_headings_and_rewrites_root_and_sub_anchors()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_02_roman_part_and_zero_heading_topologies_preserve_numbering()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_06_span_safe_crlf_inline_code_frontmatter_and_explicit_heading_ids()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_07_multiline_yaml_frontmatter_and_commonmark_backtick_spans()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_08_unmatched_multi_backtick_run_follows_commonmark_6_1()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_06_reprepare_updates_embedded_artifact_and_matches_headerless_composite()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_02_plan_deliverable_spec_blocks_missing_artifact_and_empty_plan_turn()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_04_composite_deliverable_honors_independent_chat_reply_and_plan_artifact_waivers()`
	# @used-by :meth:`test_turn_artifact_adapters.TurnArtifactAdapterTests.test_04_codex_inline_dedup_and_opencode_step_bounded_replay()`
	@classmethod
	def build(cls, chat_body: str, artifacts: Sequence[TurnArtifactDescriptor | dict[str, Any]], *, backfilled: bool=False) -> dict[str, Any]:
		from Df.Harness.Artifact.CompositeDeliverableBuilder import CompositeDeliverableBuilder
		descs = cls.__coerce_descriptors(artifacts)
		return CompositeDeliverableBuilder(chat_body, descs, backfilled=backfilled).build()
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_01_arabic_topology_shifts_headings_and_rewrites_root_and_sub_anchors()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_02_roman_part_and_zero_heading_topologies_preserve_numbering()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_06_span_safe_crlf_inline_code_frontmatter_and_explicit_heading_ids()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_07_multiline_yaml_frontmatter_and_commonmark_backtick_spans()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_08_unmatched_multi_backtick_run_follows_commonmark_6_1()`
	@staticmethod
	def extract_comparable_chat_body(text: str, *, header_artifacts: Sequence[dict[str, Any]] | None=None) -> str:
		return dfh_extract_comparable_chat_body(text, header_artifacts=header_artifacts)
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	@staticmethod
	def has_envelope(text: str) -> bool:
		return dfh_has_artifact_envelope(text)
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_03_inline_dedup_header_artifacts_block_and_stdlib_ops_isolation()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_05_fenced_markers_and_prose_marker_mentions_preserve_roundtrip()`
	@staticmethod
	def parse_descriptors(text: str) -> list[dict[str, Any]]:
		return dfh_extract_artifact_blocks(text)
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_01_arabic_topology_shifts_headings_and_rewrites_root_and_sub_anchors()`
	@staticmethod
	def strip_markers_only(text: str) -> str:
		return dfh_strip_markers_only(text)
