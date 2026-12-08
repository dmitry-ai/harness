# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from urllib.parse import unquote, urlsplit
import re
_LOCAL_FILE_SCHEME_PREFIX_RE = re.compile(r'^file:///+(?=[A-Za-z]:/)', re.IGNORECASE)
_WIN_DRIVE_HOST_RE = re.compile('[A-Za-z]:')
_WIN_DRIVE_PREFIX_RE = re.compile('^/+([A-Za-z]:/)')
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
class FileUriCodec:
	# @used-by :func:`Df.Core.lib.fs.df_uri_file_decode()`
	# @used-by :meth:`Df.Harness.Codec.PathUriCodec.PathUriCodec.local_uri_to_path()`
	# @used-by :meth:`Df.Harness.Research.LinkAuditor.LinkAuditor.__resolve_local_path_text()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_consumer_delegation_and_behavior()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_link_auditor_delegates_to_file_uri_codec()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_local_uri_to_path_and_uri_lib_delegation()`
	@staticmethod
	def decode_file_uri(uri: str) -> str:
		parsed = urlsplit(uri)
		path = unquote(parsed.path)
		host = unquote(parsed.netloc)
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
	# @used-by :func:`Df.Harness.lib.uri._strip_win_extended_prefix()`
	# @used-by :meth:`Df.Harness.Codec.PathUriCodec.PathUriCodec.local_uri_to_path()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
	# @used-by :meth:`test_path_uri_codec.PathUriCodecTests.test_local_uri_to_path_and_uri_lib_delegation()`
	@staticmethod
	def strip_win_extended_prefix(text: str) -> str:
		r = text
		if text.startswith('\\\\?\\UNC\\'):
			r = '\\\\' + text[8:]
		elif text.startswith('\\\\?\\'):
			r = text[4:]
		return r