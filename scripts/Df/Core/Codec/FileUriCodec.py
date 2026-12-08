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
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_consumer_delegation_and_behavior()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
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
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
	@staticmethod
	def strip_local_file_scheme_prefix(target: str) -> str:
		return _LOCAL_FILE_SCHEME_PREFIX_RE.sub('', target or '')
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_file_uri_codec()`
	@staticmethod
	def strip_win_extended_prefix(text: str) -> str:
		r = text
		if text.startswith('\\\\?\\UNC\\'):
			r = '\\\\' + text[8:]
		elif text.startswith('\\\\?\\'):
			r = text[4:]
		return r