# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from urllib.parse import unquote, urlsplit
import re
_LOCAL_FILE_SCHEME_PREFIX_RE = re.compile(r'^file:///+(?=[A-Za-z]:/)', re.IGNORECASE)
_WIN_DRIVE_HOST_RE = re.compile('[A-Za-z]:')
_WIN_DRIVE_PREFIX_RE = re.compile('^/+([A-Za-z]:/)')
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
class FileUriCodec:
	# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
	# @used-by :func:`Df.Core.lib.fs.df_uri_file_decode()`
	# @used-by :func:`Df.Harness.lib.completion_links._normalize_file_href_path()`
	# @used-by :func:`Df.Harness.lib.markdown.dfh_decode_file_uri()`
	# @used-by :func:`Df.Harness.lib.research.dfh_readable_reference()`
	# @used-by :func:`Df.Harness.lib.trace_common.dfh_local_uri_to_path()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__decode_path()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.__decode_raw()`
	# @used-by :meth:`Df.Harness.Artifact.CompositeDeliverableBuilder.CompositeDeliverableBuilder.__norm_match_path()`
	# @used-by :meth:`Df.Harness.Codec.PathUriCodec.PathUriCodec.local_uri_to_path()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__fallback_disk_artifacts()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__infer_brain_dir()`
	# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.__resolve_local_path_text()`
	# @used-by :meth:`Df.Harness.Tdd.OutcomeParser.OutcomeParser.uri_to_local_path()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_consumer_delegation_and_behavior()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_link_auditor_delegates_to_file_uri_codec()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_local_uri_to_path_and_uri_lib_delegation()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.test_completion_links_and_markdown_decode_file_uri()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.test_file_uri_codec_decode_percent_and_research_helpers()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.test_outcome_parser_and_trace_common_file_uri_delegation()`
	@staticmethod
	def decode_file_uri(uri: str, *, decode_percent: bool=True) -> str:
		parsed = urlsplit(uri)
		path = unquote(parsed.path) if decode_percent else parsed.path
		host = unquote(parsed.netloc) if decode_percent else parsed.netloc
		if _WIN_DRIVE_HOST_RE.fullmatch(host):
			path = host + path
		elif host and 'localhost' != host.casefold():
			path = '//' + host + path
		return _WIN_DRIVE_PREFIX_RE.sub(r'\1', path)
	# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.readable_link_issues()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_link_auditor_delegates_to_file_uri_codec()`
	@staticmethod
	def strip_local_file_scheme_prefix(target: str) -> str:
		return _LOCAL_FILE_SCHEME_PREFIX_RE.sub('', target or '')
	# @used-by :func:`Df.Harness.lib.trace_common._strip_win_extended_prefix()`
	# @used-by :func:`Df.Harness.lib.uri._strip_win_extended_prefix()`
	# @used-by :meth:`Df.Harness.Codec.PathUriCodec.PathUriCodec.local_uri_to_path()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_local_uri_to_path_and_uri_lib_delegation()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.test_outcome_parser_and_trace_common_file_uri_delegation()`
	@staticmethod
	def strip_win_extended_prefix(text: str) -> str:
		r = text
		if text.startswith('\\\\?\\UNC\\'):
			r = '\\\\' + text[8:]
		elif text.startswith('\\\\?\\'):
			r = text[4:]
		return r