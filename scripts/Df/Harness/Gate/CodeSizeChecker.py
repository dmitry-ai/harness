# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from Df.Harness.lib.code_size_ops import PROD_FILE_SLOC_LIMIT, PROD_FUNC_SLOC_LIMIT, PROD_MCCABE_LIMIT, TEST_FILE_SLOC_LIMIT, TEST_FUNC_SLOC_LIMIT, TEST_MCCABE_LIMIT, dfh_check_python_budget, dfh_is_legacy_oversized_baseline
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeSizeChecker:
	PROD_FILE_SLOC_LIMIT = PROD_FILE_SLOC_LIMIT
	PROD_FUNC_SLOC_LIMIT = PROD_FUNC_SLOC_LIMIT
	PROD_MCCABE_LIMIT = PROD_MCCABE_LIMIT
	TEST_FILE_SLOC_LIMIT = TEST_FILE_SLOC_LIMIT
	TEST_FUNC_SLOC_LIMIT = TEST_FUNC_SLOC_LIMIT
	TEST_MCCABE_LIMIT = TEST_MCCABE_LIMIT
	# @used-by :func:`agent_tools.code_size_gate.check_python_size_violations()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_touched()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_01_stdlib_layers_code_size_ops_and_hook_budget_ops_parity()`
	def __init__(self, path: str | Path, source: str, *, baseline_source: str | None=None) -> None:
		self.__path = path
		self.__source = source
		self.__baseline_source = baseline_source
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	@staticmethod
	def is_legacy_oversized_baseline(path: str | Path, baseline_source: str | None) -> bool:
		return dfh_is_legacy_oversized_baseline(baseline_source, is_test=CodeClassifier.is_test_file(path))
	# @used-by :func:`agent_tools.code_size_gate.check_python_size_violations()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_touched()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_01_stdlib_layers_code_size_ops_and_hook_budget_ops_parity()`
	def check(self) -> list[str]:
		return dfh_check_python_budget(self.__path, self.__source, baseline_source=self.__baseline_source, is_test=CodeClassifier.is_test_file(self.__path))
