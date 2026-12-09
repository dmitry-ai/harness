# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.CodeStyleStagedGate import CodeStyleStagedGate
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.Gate.IssueCommentStagedGate import IssueCommentStagedGate
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.RulesAuditor import RulesAuditor
# 2026-12-08 "Add SingleCodecAstVisitor boundary guard to StagedGates": https://github.com/dmitry-ai/harness/issues/625
from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
from Df.Harness.Gate.SubprocessHygieneStagedGate import SubprocessHygieneStagedGate
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Tdd.DiffContract import DiffContract
from agent_tools.arch.enforcement import verify_staged_arch_audit
import sys
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class StagedGates:
	# @used-by :func:`agent_tools.staged_gates.verify_staged_extra_gates()`
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_pre_tool_gate_registry_policy_and_staged_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_07_staged_gates_catches_culp_2_gcm_culp_3_init_and_culp_6_cli_runner()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
	def __init__(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> None:
		self.__repo_root = repo_root
		self.__staged_paths = staged_paths
		self.__use_index = use_index
	# @used-by :func:`agent_tools.staged_gates.verify_staged_extra_gates()`
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_pre_tool_gate_registry_policy_and_staged_gates()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_staged_and_repo_checks()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_07_staged_gates_catches_culp_2_gcm_culp_3_init_and_culp_6_cli_runner()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_git_index_isolation_and_staged_gates()`
	def verify(self) -> list[str]:
		violations = SubprocessHygieneStagedGate(self.__repo_root, self.__staged_paths, use_index=self.__use_index).verify()
		violations.extend(CodeStyleStagedGate(self.__repo_root, self.__staged_paths, use_index=self.__use_index).verify())
		violations.extend(IssueCommentStagedGate(self.__repo_root, self.__staged_paths, use_index=self.__use_index).verify())
		violations.extend(RulesAuditor.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		violations.extend(RepoLinkGate().verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		violations.extend(XrefStagedGate(self.__repo_root, self.__staged_paths, use_index=self.__use_index).verify())
		# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
		violations.extend(HookStartupBudgetSpecification.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		violations.extend(HookManifestOverlapSpecification.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		violations.extend(TurnBeginCommandSpecification.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
		violations.extend(CommandRegexBanSpecification.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		# 2026-12-08 "Add SingleCodecAstVisitor boundary guard to StagedGates": https://github.com/dmitry-ai/harness/issues/625
		violations.extend(SingleCodecAstVisitor.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
		violations.extend(GatePolicyInvariantSpecification.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		violations.extend(verify_staged_arch_audit(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		warn = DiffContract.check_staged_mixed_commit_warning(self.__repo_root, self.__staged_paths, use_index=self.__use_index)
		if None is not warn:
			sys.stderr.write(f"WARNING: {warn['message']}\n")
		return violations
