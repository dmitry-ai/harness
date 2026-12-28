# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from Df.Harness.lib.hook_budget_ops import HOOK_IMPORTTIME_BUDGETS, HOOK_TARGET_RULES, dfh_evaluate_hook_importtime, dfh_evaluate_hook_source, dfh_is_hook_budget_target, dfh_norm_hook_rel, dfh_parse_importtime
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
class HookStartupBudgetSpecification:
	HOOK_IMPORTTIME_BUDGETS: dict[str, dict[str, Any]] = HOOK_IMPORTTIME_BUDGETS
	TARGET_RULES: dict[str, dict[str, Any]] = HOOK_TARGET_RULES
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	@staticmethod
	def __read_target_text(repo: Path, rel: str, use_index: bool) -> str | None:
		if use_index:
			r = Enforcement.git_index_text(repo, rel)
		else:
			fp = repo / rel
			r = fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
		return r
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops._evaluate_hook_spec_report()`
	# @used-by :meth:`HookStartupBudgetSpecification.is_importtime_satisfied()`
	@classmethod
	def evaluate_importtime(cls, hook_name: str, imported_modules: Collection[str]) -> list[str]:
		return dfh_evaluate_hook_importtime(hook_name, imported_modules)
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`HookStartupBudgetSpecification.is_satisfied_by()`
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	@classmethod
	def evaluate_source(cls, rel_path: str, source: str) -> list[str]:
		return dfh_evaluate_hook_source(rel_path, source)
	# @used-by unused
	@classmethod
	def is_importtime_satisfied(cls, hook_name: str, imported_modules: Collection[str]) -> bool:
		return 0 == len(cls.evaluate_importtime(hook_name, imported_modules))
	# @used-by unused
	@classmethod
	def is_satisfied_by(cls, rel_path: str, source: str) -> bool:
		return 0 == len(cls.evaluate_source(rel_path, source))
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_spec_target()`
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		return dfh_is_hook_budget_target(rel_path)
	# @used-by unused
	@staticmethod
	def parse_importtime(stderr_text: str) -> tuple[str, ...]:
		return dfh_parse_importtime(stderr_text)
	# @used-by tests/101–120/111.py::T111::t7
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		repo = Path(repo_root).resolve()
		r: list[str] = []
		for raw_rel in staged_paths or ():
			rel = dfh_norm_hook_rel(raw_rel)
			if cls.is_target(rel):
				text = cls.__read_target_text(repo, rel, use_index)
				if None is not text:
					r.extend(cls.evaluate_source(rel, text))
		return r
