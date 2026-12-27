# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
_DQ_ESCAPE_RE = re.compile(r'\\(["\\])')
_LIT_ESCAPE_RE = re.compile(r'\\(["\'`\\])')
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
class ShellArgCodec:
	# @used-by :func:`agent_tools.shell_audit._unquote()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoLocalVhostCheck.MagentoLocalVhostCheck.__check_root_entry()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoLocalVhostCheck.MagentoLocalVhostCheck.__load_apache_defines()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoLocalVhostCheck.MagentoLocalVhostCheck.__load_nginx_sets()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoLocalVhostCheck.MagentoLocalVhostCheck.__norm_host()`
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
	@staticmethod
	def unquote_literal(token: str) -> str:
		r = token
		if 2 <= len(token) and token[0] == token[-1] and token[0] in ('"', "'", '`'):
			r = _LIT_ESCAPE_RE.sub(r'\1', token[1:-1])
		return r
