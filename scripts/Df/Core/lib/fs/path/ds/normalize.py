# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs.path.ds.const import DF_DS, DF_DS_REAL
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by :func:`Df.Core.lib.fs.df_path_posix()`
# @used-by :func:`Df.Core.lib.fs.path.ds.cc.df_cc_path()`
# @used-by :func:`df_path_n_real()`
# @used-by tests/261–280/261.py::T261::t1
def df_path_n(p: str | Path) -> str:
	raw = p.as_posix() if isinstance(p, Path) else str(p)
	return raw.replace('\\/', DF_DS).replace('\\', DF_DS)
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t1
def df_path_n_real(p: str | Path) -> str:
	return df_path_n(p).replace(DF_DS, DF_DS_REAL)
