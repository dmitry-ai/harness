# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeStyleStagedGate:
	# @used-by :func:`agent_tools.code_style_gate.verify_staged_code_style_ratchet()`
	# @used-by tests/1–20/20.py::T20::t10
	# @used-by tests/1–20/20.py::T20::t3
	# @used-by tests/1–20/20.py::T20::t6
	def __init__(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True, policy: Any=None) -> None:
		self.__repo = Path(repo_root).resolve()
		self.__staged_paths = list(staged_paths or ())
		self.__use_index = use_index
		# 2026-12-27
		# "Propagate live TurnAspectPolicy and gate.code_style grants in CodeStyleStagedGate":
		# https://github.com/dmitry-ai/harness/issues/1087
		self.__policy = policy
	# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
	# @used-by :meth:`CodeStyleStagedGate.verify()`
	def __read_staged_text(self, rel: str) -> str | None:
		fpath = self.__repo / rel
		return Enforcement.git_index_text(self.__repo, rel) if self.__use_index else (fpath.read_text(encoding='utf-8', errors='replace') if fpath.is_file() else None)
	# 2026-12-27
	# "Propagate live TurnAspectPolicy and gate.code_style grants in CodeStyleStagedGate":
	# https://github.com/dmitry-ai/harness/issues/1087
	# @used-by :meth:`CodeStyleStagedGate.verify()`
	def __resolve_policy(self) -> Any:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		return self.__policy if None is not self.__policy else StageAdapter.resolve_live_policy(self.__repo)
	# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
	# @used-by :func:`agent_tools.code_style_gate.verify_staged_code_style_ratchet()`
	# @used-by tests/1–20/20.py::T20::t10
	# @used-by tests/1–20/20.py::T20::t3
	# @used-by tests/1–20/20.py::T20::t6
	def verify(self) -> list[str]:
		# 2026-12-27
		# "Propagate live TurnAspectPolicy and gate.code_style grants in CodeStyleStagedGate":
		# https://github.com/dmitry-ai/harness/issues/1087
		pol = self.__resolve_policy()
		violations: list[str] = []
		if not pol.grants_aspect('gate.code_style', 'code_file'):
			for rel in self.__staged_paths:
				if rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')):
					continue
				is_py = rel.lower().endswith('.py')
				if is_py or NonPyCodeStyleSpecification.is_supported_rel(rel):
					text = self.__read_staged_text(rel)
					if None is not text:
						errs = CodeStyleChecker(rel, text, baseline_source=Enforcement.git_head_text(self.__repo, rel), policy=pol).check() if is_py else NonPyCodeStyleSpecification(self.__repo, rel, text, policy=pol).violations()
						violations.extend(errs)
		return violations