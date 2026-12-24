# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeStyleStagedGate:
	# @used-by :func:`agent_tools.code_style_gate.verify_staged_code_style_ratchet()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_enforces_js_private_tag_underscore_prefix_and_separate_ordering_in_pretool_and_staged()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_04_code_style_checker_pretool_and_staged_gates_enforce_test_sleep_budget()`
	def __init__(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> None:
		self.__repo = Path(repo_root).resolve()
		self.__staged_paths = list(staged_paths or ())
		self.__use_index = use_index
	# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
	# @used-by :meth:`CodeStyleStagedGate.verify()`
	def __read_staged_text(self, rel: str) -> str | None:
		fpath = self.__repo / rel
		return Enforcement.git_index_text(self.__repo, rel) if self.__use_index else (fpath.read_text(encoding='utf-8', errors='replace') if fpath.is_file() else None)
	# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
	# @used-by :func:`agent_tools.code_style_gate.verify_staged_code_style_ratchet()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_enforces_js_private_tag_underscore_prefix_and_separate_ordering_in_pretool_and_staged()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_04_code_style_checker_pretool_and_staged_gates_enforce_test_sleep_budget()`
	def verify(self) -> list[str]:
		violations: list[str] = []
		for rel in self.__staged_paths:
			if rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')):
				continue
			is_py = rel.lower().endswith('.py')
			if is_py or NonPyCodeStyleSpecification.is_supported_rel(rel):
				text = self.__read_staged_text(rel)
				if None is not text:
					errs = CodeStyleChecker(rel, text, baseline_source=Enforcement.git_head_text(self.__repo, rel)).check() if is_py else NonPyCodeStyleSpecification(self.__repo, rel, text).violations()
					violations.extend(errs)
		return violations
