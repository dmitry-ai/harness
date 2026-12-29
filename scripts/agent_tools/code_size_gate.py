# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.git import df_git_root
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.CodeSizeAnalyzer import CodeSizeAnalyzer
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.CodeSizePreToolGate import CodeSizePreToolGate
from Df.Harness.Gate.CodeSizeStagedGate import CodeSizeStagedGate
import ast
PROD_FILE_SLOC_LIMIT = CodeSizeChecker.PROD_FILE_SLOC_LIMIT
PROD_FUNC_SLOC_LIMIT = CodeSizeChecker.PROD_FUNC_SLOC_LIMIT
PROD_MCCABE_LIMIT = CodeSizeChecker.PROD_MCCABE_LIMIT
TEST_FILE_SLOC_LIMIT = CodeSizeChecker.TEST_FILE_SLOC_LIMIT
TEST_FUNC_SLOC_LIMIT = CodeSizeChecker.TEST_FUNC_SLOC_LIMIT
TEST_MCCABE_LIMIT = CodeSizeChecker.TEST_MCCABE_LIMIT
# @used-by :mod:`agent_tools.code_size_gate`
def _find_git_root(path: Path) -> Path | None:
	return df_git_root(path)
# @used-by :mod:`agent_tools.code_size_gate`
def _iter_functions(node: ast.AST, prefix: str='') -> list[tuple[str, ast.AST]]:
	return CodeSizeAnalyzer.iter_functions(node, prefix)
# @used-by :mod:`agent_tools.code_size_gate`
def _resolve_python_target(args: dict, payload: dict) -> tuple[Path, Path, str] | None:
	return CodeSizeAnalyzer.resolve_python_target(args, payload)
# @used-by :mod:`agent_tools.code_size_gate`
# @used-by tests/21–40/21.py::T21::t1
def analyze_python_source(source: str) -> dict:
	return CodeSizeAnalyzer(source).analyze()
# @used-by :mod:`agent_tools.code_size_gate`
# @used-by tests/21–40/21.py::T21::t1
# @used-by tests/81–100/89.py::T89::t10
def check_python_size_violations(path: str | Path, source: str, *, baseline_source: str | None=None, policy=None) -> list[str]:
	# 2026-12-29
	# "Forward TurnAspectPolicy in CodeSizeChecker and code_size_gate":
	# https://github.com/dmitry-ai/harness/issues/1217
	return CodeSizeChecker(path, source, baseline_source=baseline_source).check(policy=policy)
# @used-by :mod:`agent_tools.code_size_gate`
def evaluate_pre_tool_use_code_size(name: str, args: dict, payload: dict) -> str | None:
	return CodeSizePreToolGate().check(name, args, payload)
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_code_size_ratchet()`
# @used-by :mod:`agent_tools.code_size_gate`
# @used-by tests/81–100/89.py::T89::t8
def verify_staged_code_size_ratchet(repo_root: Path, staged_paths: list[str], *, use_index: bool=True, policy=None) -> list[str]:
	# 2026-12-27
	# "Forward explicit TurnAspectPolicy from RepoGate into CodeSizeStagedGate":
	# https://github.com/dmitry-ai/harness/issues/1086
	return CodeSizeStagedGate(repo_root, staged_paths, use_index=use_index, policy=policy).verify()
__all__ = ['PROD_FILE_SLOC_LIMIT', 'PROD_FUNC_SLOC_LIMIT', 'PROD_MCCABE_LIMIT', 'TEST_FILE_SLOC_LIMIT', 'TEST_FUNC_SLOC_LIMIT', 'TEST_MCCABE_LIMIT', '_find_git_root', '_iter_functions', '_resolve_python_target', 'analyze_python_source', 'check_python_size_violations', 'evaluate_pre_tool_use_code_size', 'verify_staged_code_size_ratchet']
