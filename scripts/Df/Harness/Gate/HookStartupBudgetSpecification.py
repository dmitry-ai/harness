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
	# @used-by :meth:`test_answer_prepare_receipt.AnswerPrepareReceiptTests.test_04_legacy_receiptless_state_fallback_and_stop_gate_budgets()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_04_stop_gate_import_budget_remains_within_limits()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_05_stop_gate_real_body_sha_tamper_and_runtime_eval_import_budget()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_02_startup_budget_spec_importtime_parser_and_hook_budgets()`
	# @used-by :meth:`test_opencode_pre_invocation_fast_exit.OpenCodePreInvocationFastExitTests.test_04_subprocess_importtime_stays_within_stdlib_budget_for_opencode()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_05_stop_checks_gate_rejects_unrewritten_brain_link_and_preserves_startup_budget()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
	@classmethod
	def evaluate_importtime(cls, hook_name: str, imported_modules: Collection[str]) -> list[str]:
		return dfh_evaluate_hook_importtime(hook_name, imported_modules)
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`HookStartupBudgetSpecification.is_satisfied_by()`
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_04_turn_begin_command_spec_and_startup_budget()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_06_hook_startup_budget_zero_violations_for_wave6b()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_01_stdlib_layers_code_size_ops_and_hook_budget_ops_parity()`
	@classmethod
	def evaluate_source(cls, rel_path: str, source: str) -> list[str]:
		return dfh_evaluate_hook_source(rel_path, source)
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_02_startup_budget_spec_importtime_parser_and_hook_budgets()`
	@classmethod
	def is_importtime_satisfied(cls, hook_name: str, imported_modules: Collection[str]) -> bool:
		return 0 == len(cls.evaluate_importtime(hook_name, imported_modules))
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
	@classmethod
	def is_satisfied_by(cls, rel_path: str, source: str) -> bool:
		return 0 == len(cls.evaluate_source(rel_path, source))
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_spec_target()`
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		return dfh_is_hook_budget_target(rel_path)
	# @used-by :meth:`test_answer_prepare_receipt.AnswerPrepareReceiptTests.test_04_legacy_receiptless_state_fallback_and_stop_gate_budgets()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_04_stop_gate_import_budget_remains_within_limits()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_05_stop_gate_real_body_sha_tamper_and_runtime_eval_import_budget()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_02_startup_budget_spec_importtime_parser_and_hook_budgets()`
	# @used-by :meth:`test_opencode_pre_invocation_fast_exit.OpenCodePreInvocationFastExitTests.test_04_subprocess_importtime_stays_within_stdlib_budget_for_opencode()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_05_stop_checks_gate_rejects_unrewritten_brain_link_and_preserves_startup_budget()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
	@staticmethod
	def parse_importtime(stderr_text: str) -> tuple[str, ...]:
		return dfh_parse_importtime(stderr_text)
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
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
