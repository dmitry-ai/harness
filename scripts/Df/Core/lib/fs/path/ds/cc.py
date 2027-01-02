# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.array.clean.main import df_clean
from Df.Core.lib.array.other.flatten import dfa_flatten
from Df.Core.lib.fs.path.ds.const import DF_DS
from Df.Core.lib.fs.path.ds.normalize import df_path_n
from Df.Core.lib.fs.path.ds.trim import df_trim_ds
from Df.Core.lib.text.prepend_append import df_append
from Df.Core.lib.text.starts_ends import df_ends_with, df_starts_with
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :func:`Df.Core.lib.url.parse.df_url_trim_index()`
# @used-by :func:`df_cc_path_p()`
# @used-by :func:`df_cc_path_t()`
# @used-by tests/261–280/261.py::T261::t2
def df_cc_path(*a: Any) -> str:
	parts = [df_path_n(x) for x in df_clean(dfa_flatten(list(a)))]
	joined = ''.join(parts)
	body = DF_DS.join((t for t in (str(df_trim_ds(p)) for p in parts) if t))
	lead = DF_DS if df_starts_with(joined, DF_DS) else ''
	trail = DF_DS if body and df_ends_with(joined, DF_DS) else ''
	return f'{lead}{body}{trail}'
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t2
def df_cc_path_p(*a: Any) -> Path:
	return Path(df_cc_path(*a))
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t2
def df_cc_path_t(*a: Any) -> str:
	return df_append(df_cc_path(dfa_flatten(list(a))), DF_DS)
