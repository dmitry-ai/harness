# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Core.lib.fs.path.ds.cc import df_cc_path
from Df.Core.lib.fs.path.ds.const import DF_DS
from Df.Harness.Path.PathNameContract import PathNameContract as N
import ipaddress
import re
# 2027-01-02
# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
class Urls:
	__BAD_HOST_CHARS = frozenset({' ', '\t', '\r', '\n', '/', '\\', '@', '?', '#'})
	__SCHEME_RE = re.compile(r'^[a-z][a-z0-9+.-]*$')
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Urls.origin()`
	@classmethod
	def __format_host(cls, raw: str) -> str:
		h = str(raw or '').strip()
		if (not h) or any((ch in h for ch in cls.__BAD_HOST_CHARS)):
			raise ValueError(f'Invalid URL host: {raw!r}')
		if h.startswith('[') and h.endswith(']'):
			ipaddress.IPv6Address(h[1:-1])
			r = h
		elif ':' in h:
			try:
				ipaddress.IPv6Address(h)
			except ValueError as exc:
				raise ValueError(f'Invalid URL host (pass port via port=): {raw!r}') from exc
			r = f'[{h}]'
		else:
			r = h
		return r
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Urls.github_repo_api()`
	@classmethod
	def github_api(cls, *parts: Any) -> str:
		return df_cc_path(cls.origin(N.API_GITHUB_HOST), *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t3
	@classmethod
	def github_blob(cls, owner: str, repo: str, ref: str, *parts: Any) -> str:
		return cls.github_repo(owner, repo, N.BLOB, ref, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t3
	@classmethod
	def github_issue(cls, owner: str, repo: str, number: int | str) -> str:
		return cls.github_repo(owner, repo, N.ISSUES, str(number))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.official_git_repo_url()`
	# @used-by :meth:`Urls.github_blob()`
	# @used-by :meth:`Urls.github_issue()`
	@classmethod
	def github_repo(cls, owner: str, repo: str, *parts: Any) -> str:
		return df_cc_path(cls.origin(N.GITHUB_HOST), owner, repo, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t3
	@classmethod
	def github_repo_api(cls, owner: str, repo: str, *parts: Any) -> str:
		return cls.github_api(N.REPOS, owner, repo, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t3
	@staticmethod
	def join(base: str, *parts: Any) -> str:
		return df_cc_path(base, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t3
	@classmethod
	def loopback(cls, port: int, *parts: Any, scheme: str=N.HTTP, host: str=N.LOCALHOST) -> str:
		return df_cc_path(cls.origin(host, scheme=scheme, port=port), *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Urls.github_api()`
	# @used-by :meth:`Urls.github_repo()`
	# @used-by :meth:`Urls.loopback()`
	# @used-by tests/261–280/262.py::T262::t3
	@classmethod
	def origin(cls, host: str, *, scheme: str=N.HTTPS, port: int | None=None) -> str:
		sch = str(N.HTTPS if None is scheme else scheme).strip().lower()
		if None is cls.__SCHEME_RE.fullmatch(sch):
			raise ValueError(f'Invalid URL scheme: {scheme!r}')
		h = cls.__format_host(host)
		if None is port:
			suffix = ''
		else:
			if isinstance(port, bool) or 1 > (p_num := int(port)) or 65535 < p_num:
				raise ValueError(f'URL port out of range: {port!r}')
			suffix = f':{p_num}'
		return f'{sch}:{DF_DS}{DF_DS}{h}{suffix}'