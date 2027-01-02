# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from urllib.parse import urlsplit
from Df.Core.lib.text.starts_ends import df_starts_with
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t3
def df_check_https(u: str) -> bool:
	return df_starts_with(str(u or '').lower(), 'https')
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :func:`Df.Core.lib.url.parse.df_url_bp()`
# @used-by tests/261–280/261.py::T261::t3
# @used-by tests/261–280/261.py::T261::t4
def df_is_url(s: str) -> bool:
	try:
		p = urlsplit(str(s or '').strip())
		port = p.port
		r = bool(p.scheme and p.hostname) and (None is port or 1 <= port <= 65535)
	except ValueError:
		r = False
	return r
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t3
def df_is_url_absolute(u: str) -> bool:
	return df_starts_with(str(u or ''), ['http', '//'])
