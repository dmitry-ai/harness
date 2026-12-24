# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
from Df.Harness.Gate.SubprocessHygieneChecker import SubprocessHygieneChecker
from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Tdd.DiffContract import DiffContract
from Df.Harness.Tdd.Enforcement import Enforcement
from agent_tools.arch.enforcement import verify_staged_arch_audit
import sys
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
class StagedGates:
	# @used-by :func:`agent_tools.staged_gates.verify_staged_extra_gates()`
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_pre_tool_gate_registry_policy_and_staged_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_07_staged_gates_catches_culp_2_gcm_culp_3_init_and_culp_6_cli_runner()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_02_staged_gates_reads_index_once_per_file_and_enforces_code4_sleep_and_all_staged_guards()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_04_r1_fixes_dotfile_surface_prefix_normalization_and_non_target_zero_git_show()`
	def __init__(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> None:
		self.__repo_root = Path(repo_root).resolve()
		self.__staged_paths = list(staged_paths or ())
		self.__use_index = use_index
	# @used-by :meth:`StagedGates.__is_per_file_target()`
	# @used-by :meth:`StagedGates.verify_per_file()`
	@staticmethod
	def __is_code_style_target(rel: str) -> bool:
		return rel.lower().endswith('.py') or NonPyCodeStyleSpecification.is_supported_rel(rel)
	# @used-by :meth:`StagedGates.verify_per_file()`
	@classmethod
	def __is_per_file_target(cls, rel: str) -> bool:
		return cls.__is_code_style_target(rel) or cls.__needs_head_baseline(rel) or cls.__is_spec_target(rel)
	# @used-by :meth:`StagedGates.__is_per_file_target()`
	@staticmethod
	def __is_spec_target(rel: str) -> bool:
		return HookStartupBudgetSpecification.is_target(rel) or HookManifestOverlapSpecification.is_target(rel) or TurnBeginCommandSpecification.is_target(rel) or CommandRegexBanSpecification.is_target(rel) or SingleCodecAstVisitor.is_target(rel) or GatePolicyInvariantSpecification.is_target(rel)
	# @used-by :meth:`StagedGates.__is_per_file_target()`
	# @used-by :meth:`StagedGates.verify_per_file()`
	@staticmethod
	def __needs_head_baseline(rel: str) -> bool:
		return rel.lower().endswith('.py') or SubprocessHygieneChecker.is_target(rel) or df_path_suffix(rel) in IssueCommentScanner.SUPPORTED_SUFFIXES
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __normalized_paths(self) -> list[str]:
		out: list[str] = []
		for raw in self.__staged_paths:
			rel = self.norm_rel(raw)
			if rel and (not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/'))):
				out.append(rel)
		return list(dict.fromkeys(out))
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __read_staged_text(self, rel: str) -> str | None:
		if self.__use_index:
			r = Enforcement.git_index_text(self.__repo_root, rel)
		else:
			fp = self.__repo_root / rel
			r = fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck.StagedSubprocessHygieneCheck.evaluate()`
	# @used-by :meth:`StagedGates.__normalized_paths()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_04_r1_fixes_dotfile_surface_prefix_normalization_and_non_target_zero_git_show()`
	@staticmethod
	def norm_rel(raw: str | None) -> str:
		rel = str(raw or '').strip().replace('\\', '/')
		while rel.startswith('./') or rel.startswith('/'):
			rel = rel[2:] if rel.startswith('./') else rel[1:]
		return rel
	# @used-by :func:`agent_tools.staged_gates.verify_staged_extra_gates()`
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_pre_tool_gate_registry_policy_and_staged_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_07_staged_gates_catches_culp_2_gcm_culp_3_init_and_culp_6_cli_runner()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
	def verify(self) -> list[str]:
		violations = self.verify_per_file()
		violations.extend(RulesAuditor.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		violations.extend(RepoLinkGate().verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		violations.extend(XrefStagedGate(self.__repo_root, self.__staged_paths, use_index=self.__use_index).verify())
		violations.extend(verify_staged_arch_audit(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		warn = DiffContract.check_staged_mixed_commit_warning(self.__repo_root, self.__staged_paths, use_index=self.__use_index)
		if None is not warn:
			sys.stderr.write(f"WARNING: {warn['message']}\n")
		return violations
	# @used-by :meth:`StagedGates.verify()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_02_staged_gates_reads_index_once_per_file_and_enforces_code4_sleep_and_all_staged_guards()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_04_r1_fixes_dotfile_surface_prefix_normalization_and_non_target_zero_git_show()`
	def verify_per_file(self) -> list[str]:
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS))
		repo_str = str(self.__repo_root)
		violations: list[str] = []
		for rel in self.__normalized_paths():
			if not self.__is_per_file_target(rel):
				continue
			text = self.__read_staged_text(rel)
			if None is not text:
				base = Enforcement.git_head_text(self.__repo_root, rel) if self.__needs_head_baseline(rel) else None
				surf = 'code_file' if self.__is_code_style_target(rel) else None
				tgt, ctx = StageAdapter.for_git_staged(rel, text, baseline_text=base, repo_root=repo_str, surface=surf)
				res = eng.evaluate(Stage.GIT_STAGED, tgt, ctx)
				violations.extend((v.message for v in res['violations']))
		return violations