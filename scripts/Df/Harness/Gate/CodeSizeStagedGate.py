# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.PythonIntegrity import PythonIntegrity
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeSizeStagedGate:
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :func:`agent_tools.code_size_gate.verify_staged_code_size_ratchet()`
	# @used-by tests/21–40/21.py::T21::t3
	# @used-by tests/41–60/44.py::T44::t7
	# @used-by tests/81–100/89.py::T89::t3
	def __init__(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True, policy: Any=None) -> None:
		self.__repo = Path(repo_root).resolve()
		self.__staged_paths = list(staged_paths or ())
		self.__use_index = use_index
		self.__policy = policy
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`CodeSizeStagedGate.verify()`
	def __policy_flags(self) -> tuple[bool, bool]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		pol = self.__policy if None is not self.__policy else StageAdapter.resolve_live_policy(self.__repo)
		size_waived = pol.grants_aspect('gate.code_size', 'code_file')
		return (not size_waived, not (size_waived or pol.grants_aspect('code4.func_params', 'code_file')))
	# @used-by :func:`agent_tools.code_size_gate.verify_staged_code_size_ratchet()`
	# @used-by tests/21–40/21.py::T21::t3
	# @used-by tests/41–60/44.py::T44::t7
	# @used-by tests/81–100/89.py::T89::t3
	def verify(self) -> list[str]:
		# 2026-12-27
		# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
		# https://github.com/dmitry-ai/harness/issues/1074
		chk_size, chk_params = self.__policy_flags()
		violations: list[str] = []
		for rel in self.__staged_paths:
			if not rel.lower().endswith('.py') or rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')):
				continue
			fpath = self.__repo / rel
			text = Enforcement.git_index_text(self.__repo, rel) if self.__use_index else (fpath.read_text(encoding='utf-8', errors='replace') if fpath.is_file() else None)
			if None is not text:
				size_errs = CodeSizeChecker(rel, text, baseline_source=Enforcement.git_head_text(self.__repo, rel)).check(check_size=chk_size, check_params=chk_params)
				violations.extend(size_errs)
				if not any(('syntax' in e.lower() for e in size_errs)):
					violations.extend(PythonIntegrity.check(rel, text))
		return violations
