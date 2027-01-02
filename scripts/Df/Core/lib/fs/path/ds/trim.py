# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.fs.path.ds.const import DF_DS_CHARS
from Df.Core.lib.lang.call.a import df_call_a
from Df.Core.lib.text.trim import df_trim, df_trim_left, df_trim_right
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :func:`Df.Core.lib.fs.path.ds.cc.df_cc_path()`
# @used-by :func:`Df.Core.lib.url.parse.df_url_bp()`
# @used-by :func:`Df.Core.lib.url.parse.df_url_path()`
# @used-by tests/261–280/261.py::T261::t1
def df_trim_ds(*a: Any) -> Any:
	return df_call_a(a, lambda p: str(df_trim(p.as_posix() if isinstance(p, Path) else str(p), DF_DS_CHARS)))
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t1
def df_trim_ds_left(p: str | Path) -> str:
	return df_trim_left(p.as_posix() if isinstance(p, Path) else str(p), DF_DS_CHARS)
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :func:`Df.Core.lib.fs.path.ds.add.df_add_ds_right()`
# @used-by tests/261–280/261.py::T261::t1
def df_trim_ds_right(p: str | Path) -> str:
	return df_trim_right(p.as_posix() if isinstance(p, Path) else str(p), DF_DS_CHARS)
