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
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.assemble_for_turn()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__process_step()`
	@classmethod
	def build(cls, chat_body: str, artifacts: Sequence[TurnArtifactDescriptor | dict[str, Any]], *, backfilled: bool=False) -> dict[str, Any]:
		from Df.Harness.Artifact.CompositeDeliverableBuilder import CompositeDeliverableBuilder
		descs = cls.__coerce_descriptors(artifacts)
		return CompositeDeliverableBuilder(chat_body, descs, backfilled=backfilled).build()
	# @used-by unused
	@staticmethod
	def extract_comparable_chat_body(text: str, *, header_artifacts: Sequence[dict[str, Any]] | None=None) -> str:
		return dfh_extract_comparable_chat_body(text, header_artifacts=header_artifacts)
	# @used-by unused
	@staticmethod
	def has_envelope(text: str) -> bool:
		return dfh_has_artifact_envelope(text)
	# @used-by unused
	@staticmethod
	def parse_descriptors(text: str) -> list[dict[str, Any]]:
		return dfh_extract_artifact_blocks(text)
	# @used-by unused
	@staticmethod
	def strip_markers_only(text: str) -> str:
		return dfh_strip_markers_only(text)
