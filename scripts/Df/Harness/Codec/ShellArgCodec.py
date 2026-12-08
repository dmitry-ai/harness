# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
_DQ_ESCAPE_RE = re.compile(r'\\(["\\])')
_LIT_ESCAPE_RE = re.compile(r'\\(["\'`\\])')
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
class ShellArgCodec:
	# @used-by :func:`agent_tools.shell_audit._unquote()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_shell_arg_codec()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.test_shell_audit_unquote_and_cygdrive_dedup()`
	@staticmethod
	def unquote(token: str) -> str:
		r = token
		if 2 <= len(token) and token[0] == token[-1]:
			if "'" == token[0]:
				r = token[1:-1]
			elif '"' == token[0]:
				r = _DQ_ESCAPE_RE.sub(r'\1', token[1:-1])
		return r
	# @used-by :meth:`Df.Harness.Git.GitReadAudit.GitReadAudit.__scan_shell_candidates()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_consumer_delegation_and_behavior()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_shell_arg_codec()`
	@staticmethod
	def unquote_literal(token: str) -> str:
		r = token
		if 2 <= len(token) and token[0] == token[-1] and token[0] in ('"', "'", '`'):
			r = _LIT_ESCAPE_RE.sub(r'\1', token[1:-1])
		return r
