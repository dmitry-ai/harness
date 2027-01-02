# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from urllib.parse import urlsplit
from Df.Core.lib.array.other.tr import dftr
from Df.Core.lib.fs.path.ds.cc import df_cc_path
from Df.Core.lib.fs.path.ds.const import DF_DS
from Df.Core.lib.fs.path.ds.trim import df_trim_ds
from Df.Core.lib.text.concatenate import df_ccc
from Df.Core.lib.text.explode import df_explode_path
from Df.Core.lib.text.starts_ends import df_starts_with
from Df.Core.lib.text.trim import df_trim_text_left
from Df.Core.lib.url.check import df_is_url
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t3
# @used-by tests/261–280/261.py::T261::t4
def df_domain(u: str, *, www: bool=False) -> str | None:
	try:
		host = urlsplit(str(u or '').strip()).hostname or ''
	except ValueError:
		host = ''
	return None if not host else (host if www else str(df_trim_text_left(host, 'www.')))
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t3
def df_url_base(u: str) -> str:
	return df_url_bp(u)[0]
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :func:`df_url_base()`
# @used-by :func:`df_url_trim_index()`
# @used-by tests/261–280/261.py::T261::t3
# @used-by tests/261–280/261.py::T261::t4
def df_url_bp(u: str) -> tuple[str, str]:
	if not df_is_url(u):
		r = ('', str(u or ''))
	else:
		p = urlsplit(str(u).strip())
		raw_h = p.hostname or ''
		host = f'[{raw_h}]' if ':' in raw_h else raw_h
		port = '' if None is p.port else str(dftr(str(p.port), {'80': ''}))
		base = df_ccc(':', f'{p.scheme}://{host}', port)
		r = (base, str(df_trim_ds(p.path)))
	return r
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t3
# @used-by tests/261–280/261.py::T261::t4
def df_url_path(u: str) -> str:
	try:
		raw_p = urlsplit(str(u or '').strip()).path
	except ValueError:
		raw_p = ''
	return str(df_trim_ds(raw_p))
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t3
# @used-by tests/261–280/261.py::T261::t4
def df_url_trim_index(u: str) -> str:
	base, path = df_url_bp(u)
	parts = df_explode_path(path)
	while parts and parts[-1] in ('', 'index'):
		parts.pop()
	joined = df_cc_path(base, df_cc_path(parts))
	return f'{DF_DS}{joined}' if (not base) and df_starts_with(path, DF_DS) and (not df_starts_with(joined, DF_DS)) else joined
