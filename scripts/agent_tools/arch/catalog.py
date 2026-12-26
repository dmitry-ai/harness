# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add software design pattern specification validator and trigger checks":
# https://github.com/dmitry-ai/harness/issues/349
from __future__ import annotations
from pathlib import Path
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
from Df.Harness.Arch.Catalog import Catalog
# @used-by :mod:`agent_tools.arch.catalog`
# @used-by :mod:`agent_tools.arch`
# @used-by tests/21–40/24.py::T24::t7
def catalog_pattern_names(*, catalog: dict | None=None) -> set[str]:
	return Catalog.names(catalog=catalog)
# @used-by :mod:`agent_tools.arch.catalog`
# @used-by :mod:`agent_tools.arch`
# @used-by tests/21–40/24.py::T24::t7
def load_pattern_catalog(primary: str | Path | None=None) -> dict:
	return Catalog.load(primary)
# @used-by :mod:`agent_tools.arch.catalog`
# @used-by :mod:`agent_tools.arch`
# @used-by tests/21–40/24.py::T24::t7
def lookup_pattern(name: str, *, catalog: dict | None=None) -> dict | None:
	return Catalog(catalog=catalog).lookup(name)
__all__ = ['catalog_pattern_names', 'load_pattern_catalog', 'lookup_pattern']
