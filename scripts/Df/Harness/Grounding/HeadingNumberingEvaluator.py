# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
from __future__ import annotations
from typing import Any
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
class HeadingNumberingEvaluator:
	# @used-by :func:`Df.Harness.lib.completion_commands._eval_heading_numbering()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__heading_numbering_messages()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_heading_numbering()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`HeadingNumberingEvaluator.check_runner()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_01_arabic_topology_shifts_headings_and_rewrites_root_and_sub_anchors()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_02_roman_part_and_zero_heading_topologies_preserve_numbering()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_07_multiline_yaml_frontmatter_and_commonmark_backtick_spans()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_06_evaluator_strips_metadata_and_persists_runner_check()`
	def __init__(self, response: str | None) -> None:
		self.__response = response or ''
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._run_runner_audits()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_06_evaluator_strips_metadata_and_persists_runner_check()`
	@staticmethod
	def check_runner(runner: Any) -> None:
		chk = HeadingNumberingEvaluator(getattr(runner, 'response', '')).evaluate()
		runner.value['heading_numbering_check'] = chk
		if not chk['verified']:
			runner._fail_gate('heading_numbering', '; '.join(chk['violations']))
	# @used-by :func:`Df.Harness.lib.completion_commands._eval_heading_numbering()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__heading_numbering_messages()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_heading_numbering()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`HeadingNumberingEvaluator.check_runner()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_01_arabic_topology_shifts_headings_and_rewrites_root_and_sub_anchors()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_02_roman_part_and_zero_heading_topologies_preserve_numbering()`
	# @used-by :meth:`test_deliverable_envelope_codec.DeliverableEnvelopeCodecTests.test_07_multiline_yaml_frontmatter_and_commonmark_backtick_spans()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_06_evaluator_strips_metadata_and_persists_runner_check()`
	def evaluate(self) -> dict[str, Any]:
		body = HeaderRenderer.strip_leading(self.__response)
		roots = HeadingTreeParser(body).parse()
		return HeadingNumberingSpecification(roots).evaluate()
