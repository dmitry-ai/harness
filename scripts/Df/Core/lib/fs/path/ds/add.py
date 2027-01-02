# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs.path.ds.const import DF_DS
from Df.Core.lib.fs.path.ds.trim import df_trim_ds_right
# 2027-01-02
# "Port mage2pro/core fs/path/ds and url libraries into Df.Core (Slice P1)":
# https://github.com/dmitry-ai/harness/issues/1716
# @used-by tests/261–280/261.py::T261::t1
def df_add_ds_right(p: str | Path) -> str:
	return f'{df_trim_ds_right(p)}{DF_DS}'
