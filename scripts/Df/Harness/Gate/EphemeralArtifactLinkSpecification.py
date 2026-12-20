# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
from __future__ import annotations
from typing import Any
from urllib.parse import unquote
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.artifact_envelope_ops import ARTIFACT_BEGIN_PREFIX, ARTIFACT_END_MARKER, dfh_decode_begin_marker, dfh_split_inline_code
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import posixpath
import re
_BRAIN_RE = re.compile(r'/brain/[a-f0-9-]{36}/(.+)$', re.IGNORECASE)
_FILE_URI_RE = re.compile(r'<(file://[^>\r\n]+)>|(file://[^\s)\]>'"'"'"\u00ab\u00bb!]+)', re.IGNORECASE)
_IGNORED_NAMES = frozenset({'task.md'})
_IGNORED_SEGMENTS = frozenset({'.system_generated', '.user_uploaded', 'browser_sandbox', 'scratch'})
_OPENCODE_DEFAULT_NAMES = frozenset({'implementation_plan.md', 'plan.md', 'walkthrough.md'})
_OPENCODE_DIR_RE = re.compile(r'/(?:\.opencode/(?:plans|artifacts))/(.+)$', re.IGNORECASE)
_OPENCODE_ROOT_RE = re.compile(r'/\.opencode/([^/]+)$', re.IGNORECASE)
_TRAILING_PUNCT = '.,;:!?\'"\u00ab\u00bb'
class EphemeralArtifactLinkSpecification:
	# @used-by :meth:`EphemeralArtifactLinkSpecification.__iter_unmasked_uris()`
	@staticmethod
	def __is_envelope_marker_line(stripped: str) -> bool:
		return ARTIFACT_END_MARKER == stripped or (stripped.startswith(ARTIFACT_BEGIN_PREFIX) and stripped.endswith(' -->') and None is not dfh_decode_begin_marker(stripped[len(ARTIFACT_BEGIN_PREFIX):-4]))
	# @used-by :meth:`EphemeralArtifactLinkSpecification.is_ephemeral_user_doc_uri()`
	@staticmethod
	def __is_user_md_rel(rel: str) -> bool:
		norm = posixpath.normpath('/' + rel.lstrip('/')).lstrip('/')
		parts = [p for p in norm.split('/') if p and '.' != p]
		name_low = parts[-1].lower() if parts else ''
		return bool(parts) and name_low.endswith('.md') and name_low not in _IGNORED_NAMES and '.resolved' not in name_low and all((seg.lower() not in _IGNORED_SEGMENTS for seg in parts[:-1]))
	# @used-by :meth:`EphemeralArtifactLinkSpecification.extract_ephemeral_uris()`
	@classmethod
	def __iter_unmasked_uris(cls, text: str) -> list[str]:
		body = HeaderRenderer.strip_leading(text or '')
		uris: list[str] = []
		for _, line, fenced in dfh_mask_fenced_lines(body):
			if fenced or cls.__is_envelope_marker_line(line.strip()):
				continue
			for seg, is_code in dfh_split_inline_code(line):
				if not is_code:
					for m in _FILE_URI_RE.finditer(seg):
						raw_u = m.group(1) if None is not m.group(1) else m.group(2)
						uris.append(raw_u.rstrip(_TRAILING_PUNCT))
		return uris
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_turn_hygiene()`
	@classmethod
	def check_runner(cls, runner: Any) -> None:
		viols = cls.violations(getattr(runner, 'response', '') or '')
		runner.value['ephemeral_artifact_link_check'] = {'verified': not viols, 'violations': viols}
		if viols:
			runner._fail_gate('ephemeral_artifact_link', '; '.join(viols))
	# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__fallback_disk_artifacts()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__infer_brain_dir()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__step_matches_all()`
	# @used-by :meth:`EphemeralArtifactLinkSpecification.violations()`
	@classmethod
	def extract_ephemeral_uris(cls, content: str) -> list[str]:
		r: list[str] = []
		seen: set[str] = set()
		for uri in cls.__iter_unmasked_uris(content):
			if uri not in seen and cls.is_ephemeral_user_doc_uri(uri):
				seen.add(uri)
				r.append(uri)
		return r
	# @used-by :meth:`EphemeralArtifactLinkSpecification.extract_ephemeral_uris()`
	@classmethod
	def is_ephemeral_user_doc_uri(cls, uri: str) -> bool:
		raw = str(uri or '').strip()
		r = False
		if raw.lower().startswith('file://'):
			clean = unquote(raw).replace('\\', '/').split('#', 1)[0].split('?', 1)[0]
			m_brain = _BRAIN_RE.search(clean)
			m_oc_dir = _OPENCODE_DIR_RE.search(clean)
			m_oc_root = _OPENCODE_ROOT_RE.search(clean)
			if None is not m_brain:
				r = cls.__is_user_md_rel(m_brain.group(1))
			elif None is not m_oc_dir:
				r = cls.__is_user_md_rel(m_oc_dir.group(1))
			elif None is not m_oc_root:
				r = m_oc_root.group(1).lower() in _OPENCODE_DEFAULT_NAMES
		return r
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__ephemeral_artifact_link_messages()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__audit_prepared_ephemeral_links()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.chat_reply_link_issues()`
	# @used-by :meth:`EphemeralArtifactLinkSpecification.check_runner()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_01_ephemeral_artifact_link_spec_blocks_brain_user_docs_and_allows_diagnostic_logs()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_08_angle_bracket_space_uri_spoofed_marker_prefix_and_stop_gate_plan_check()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_11_diagnostic_attribution_chat_body_non_misattribution_multi_detail_and_ephemeral_bypasses()`
	@classmethod
	def violations(cls, content: str) -> list[str]:
		return [f'LINK-EPHEMERAL: Ephemeral user artifact link must be ingested into the composite deliverable envelope instead of linking outside the journal: {uri}' for uri in cls.extract_ephemeral_uris(content)]