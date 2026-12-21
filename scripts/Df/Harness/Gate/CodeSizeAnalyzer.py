# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.git import df_git_root
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from Df.Harness.lib.code_size_ops import dfh_analyze_python_source, dfh_iter_python_functions
from agent_tools.shell_audit import normalize_host_path
import ast
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeSizeAnalyzer:
	# @used-by :func:`agent_tools.code_size_gate.analyze_python_source()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_gate_classes_enforce_python_and_pretool_checks()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_gate_bulk_size_external_issue_and_subproc()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_01_stdlib_layers_code_size_ops_and_hook_budget_ops_parity()`
	def __init__(self, source: str) -> None:
		self.__source = source or ''
	# @used-by :func:`agent_tools.code_size_gate._iter_functions()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleAnalyzer.CodeStyleAnalyzer.__unique_return_map()`
	@staticmethod
	def iter_functions(node: ast.AST, prefix: str='') -> list[tuple[str, ast.AST]]:
		return dfh_iter_python_functions(node, prefix)
	# @used-by :func:`agent_tools.code_size_gate._resolve_python_target()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_write()`
	@staticmethod
	def resolve_python_target(args: dict, payload: dict) -> tuple[Path, Path, str] | None:
		r = None
		raw_p = str(args.get('Path') or '').strip()
		if raw_p and raw_p.lower().endswith('.py'):
			cwd_raw = str(payload.get('cwd') or '').strip()
			cwd = Path(cwd_raw).resolve() if cwd_raw else None
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((cwd / cand).resolve() if cwd else cand.resolve())
			repo_root = df_git_root(target)
			if None is not repo_root:
				rel = target.relative_to(repo_root).as_posix()
				if not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')):
					r = (repo_root, target, rel)
		return r
	# @used-by :func:`agent_tools.code_size_gate.analyze_python_source()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_gate_classes_enforce_python_and_pretool_checks()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate_cov.DfHarnessS11Wave2bGateCovTests.test_browser_bulk_read_external_write_and_registry_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_gate_bulk_size_external_issue_and_subproc()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_01_stdlib_layers_code_size_ops_and_hook_budget_ops_parity()`
	def analyze(self) -> dict:
		return dfh_analyze_python_source(self.__source)
