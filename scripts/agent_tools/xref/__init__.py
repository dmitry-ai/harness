# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Xref.Engine import Engine
from .java_sync import check_java_file_local, check_java_repo, sync_java_repo
from .js_sync import check_js_file_local, check_js_repo, sync_js_repo
from .python_sync import check_python_file_local, check_python_repo, sync_python_repo
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_xref()`
# @used-by :mod:`agent_tools.xref`
def format_xref_text(res: dict) -> str:
	return Engine.format_text(res)
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_xref_check()`
# @used-by :mod:`agent_tools.xref`
def run_xref_check(repo: Path, *, lang: str='all', files: list[str] | None=None, overrides_map: dict[str, str] | None=None) -> dict:
	return Engine(repo).check(lang=lang, files=files, overrides_map=overrides_map)
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_xref_sync()`
# @used-by :mod:`agent_tools.xref`
# @used-by tests/21–40/21.py::T21::t6
# @used-by tests/21–40/21.py::T21::t8
def run_xref_sync(repo: Path, *, lang: str='all', apply: bool=True, files: list[str] | None=None) -> dict:
	return Engine.sync_repo(repo, lang=lang, apply=apply, files=files)
__all__ = ['check_java_file_local', 'check_java_repo', 'check_js_file_local', 'check_js_repo', 'check_python_file_local', 'check_python_repo', 'format_xref_text', 'run_xref_check', 'run_xref_sync', 'sync_java_repo', 'sync_js_repo', 'sync_python_repo']
