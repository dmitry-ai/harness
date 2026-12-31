# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
from Df.Harness.lib.code_params_ops import PROD_FUNC_PARAMS_LIMIT, TEST_FUNC_PARAMS_LIMIT, dfh_check_python_params
# 2026-12-27
# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
# https://github.com/dmitry-ai/harness/issues/1074
from Df.Harness.lib.code_size_ops import PROD_FILE_SLOC_LIMIT, PROD_FUNC_SLOC_LIMIT, PROD_MCCABE_LIMIT, TEST_FILE_SLOC_LIMIT, TEST_FUNC_SLOC_LIMIT, TEST_MCCABE_LIMIT, dfh_check_python_size, dfh_is_legacy_oversized_baseline
# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
# https://github.com/dmitry-ai/harness/issues/1565
import hashlib
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeSizeChecker:
	PROD_FILE_SLOC_LIMIT = PROD_FILE_SLOC_LIMIT
	PROD_FUNC_PARAMS_LIMIT = PROD_FUNC_PARAMS_LIMIT
	PROD_FUNC_SLOC_LIMIT = PROD_FUNC_SLOC_LIMIT
	PROD_MCCABE_LIMIT = PROD_MCCABE_LIMIT
	TEST_FILE_SLOC_LIMIT = TEST_FILE_SLOC_LIMIT
	TEST_FUNC_PARAMS_LIMIT = TEST_FUNC_PARAMS_LIMIT
	TEST_FUNC_SLOC_LIMIT = TEST_FUNC_SLOC_LIMIT
	TEST_MCCABE_LIMIT = TEST_MCCABE_LIMIT
	# @used-by :func:`agent_tools.code_size_gate.check_python_size_violations()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.__check_python()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_touched()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
	# @used-by tests/1–20/3.py::T3::t4
	# @used-by tests/201–220/216.py::T216::t10
	# @used-by tests/21–40/21.py::T21::t1
	# @used-by tests/21–40/21.py::T21::t2
	# @used-by tests/21–40/21.py::T21::t9
	# @used-by tests/81–100/89.py::T89::t1
	# @used-by tests/81–100/89.py::T89::t10
	def __init__(self, path: str | Path, source: str, *, baseline_source: str | None=None) -> None:
		self.__path = path
		self.__source = source
		self.__baseline_source = baseline_source
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :func:`agent_tools.code_size_gate.check_python_size_violations()`
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.__check_python()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_touched()`
	# @used-by :meth:`Df.Harness.Gate.PythonIntegrity.PythonIntegrity.verify_worktree()`
	# @used-by tests/1–20/3.py::T3::t4
	# @used-by tests/201–220/216.py::T216::t10
	# @used-by tests/21–40/21.py::T21::t1
	# @used-by tests/21–40/21.py::T21::t2
	# @used-by tests/21–40/21.py::T21::t9
	# @used-by tests/81–100/89.py::T89::t1
	# @used-by tests/81–100/89.py::T89::t10
	def check(self, *, check_size: bool=True, check_params: bool=True, policy=None) -> list[str]:
		# 2026-12-29
		# "Forward TurnAspectPolicy in CodeSizeChecker and code_size_gate":
		# https://github.com/dmitry-ai/harness/issues/1217
		size_waived = (None is not policy) and policy.grants_aspect('gate.code_size', 'code_file')
		eff_size = check_size and (not size_waived)
		eff_params = check_params and (not size_waived) and ((None is policy) or (not policy.grants_aspect('code4.func_params', 'code_file')))
		r = dfh_check_python_size(self.__path, self.__source, baseline_source=self.__baseline_source, is_test=CodeClassifier.is_test_file(self.__path)) if eff_size else []
		if eff_params and (not any(('syntax error' in e.lower() for e in r))):
			r = r + self.check_params()
		return r
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :meth:`CodeSizeChecker.check()`
	def check_params(self) -> list[str]:
		return dfh_check_python_params(self.__path, self.__source, baseline_source=self.__baseline_source, is_test=CodeClassifier.is_test_file(self.__path))
	# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1565
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.__format_decision()`
	@staticmethod
	def format_full_summary(rel: str, violations: list[str] | tuple[str, ...]) -> str:
		return f"{rel} ({len(violations)} CODE-4 issue(s)): {'; '.join(violations)}"
	# @used-by unused
	@staticmethod
	def is_legacy_oversized_baseline(path: str | Path, baseline_source: str | None) -> bool:
		return dfh_is_legacy_oversized_baseline(baseline_source, is_test=CodeClassifier.is_test_file(path))
	# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1565
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.__format_decision()`
	# @used-by tests/201–220/216.py::T216::t10
	@staticmethod
	def violation_signature(rel: str, violations: list[str] | tuple[str, ...]) -> str:
		digest = hashlib.sha256('\n'.join(violations).encode('utf-8')).hexdigest()[:12]
		return f'{rel}:{digest}'
