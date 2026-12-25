# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
class StageContext:
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.for_answer_prepare()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.for_git_staged()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.for_pre_tool()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.for_turn_stop()`
	# @used-by :meth:`StageContext.for_baseline()`
	# @used-by :meth:`StageContext.with_tool_args()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	def __init__(self, *, stage: Stage, target: TargetDescriptor, raw_text: str | None=None, baseline_text: str | None=None, tool_args: dict[str, Any] | None=None, payload: dict[str, Any] | None=None, extra: dict[str, Any] | None=None, allow_disk_baseline: bool | None=None, policy: TurnAspectPolicy | None=None) -> None:
		self.stage = stage
		self.target = target
		self.__raw_text = raw_text
		self.__baseline_text = baseline_text
		self.__allow_disk_baseline = (Stage.PRE_TOOL == stage and None is not raw_text) if None is allow_disk_baseline else bool(allow_disk_baseline)
		self.tool_args: dict[str, Any] = dict(tool_args) if isinstance(tool_args, dict) else {}
		self.payload: dict[str, Any] = dict(payload) if isinstance(payload, dict) else {}
		self.extra: dict[str, Any] = dict(extra) if isinstance(extra, dict) else {}
		self.policy: TurnAspectPolicy | None = policy
		self.__cache: dict[str, Any] = {}
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck.StagedSubprocessHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.analyze_context()`
	# @used-by :meth:`StageContext.for_baseline()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	def baseline_text(self) -> str | None:
		# @used-by :meth:`StageContext.baseline_text()`
		def _load() -> str | None:
			if None is not self.__baseline_text:
				r: str | None = self.__baseline_text
			elif not self.__allow_disk_baseline:
				r = None
			else:
				from Df.Harness.Aspect.Providers.TextBaselineProvider import TextBaselineProvider
				r = TextBaselineProvider.read_baseline(self.target.path, self.__baseline_text, allow_disk_fallback=True)
			return r
		return self.get_or_compute('baseline_text', _load)
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	def commonmark_tokens(self) -> tuple[Any, ...]:
		from Df.Harness.Aspect.Providers.CommonMarkProvider import CommonMarkProvider
		return self.get_or_compute('commonmark_tokens', lambda: CommonMarkProvider.parse(self.raw_text()))
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4HardBreakCheck.Doc4HardBreakCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4SingleSentenceCheck.Doc4SingleSentenceCheck.evaluate()`
	def doc4_sentence_issues(self) -> tuple[str, ...]:
		from Df.Harness.lib import hook_runtime_ops
		return self.get_or_compute('doc4_sentence_issues', lambda: tuple(hook_runtime_ops.dfh_scan_doc4_sentence_issues(self.raw_text(), mode='hook')))
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`Df.Harness.Aspect.Checks.Kb1UrlMembershipCheck.Kb1UrlMembershipCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Link5NonWwwPolicyCheck.Link5NonWwwPolicyCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1EvidencePresenceCheck.Verify1EvidencePresenceCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LinkTitleCheck.Verify1LinkTitleCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1QuoteMatchCheck.Verify1QuoteMatchCheck.evaluate()`
	# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_01_stage_context_evidence_index_is_lazy_and_memoized()`
	def evidence_index(self) -> Any:
		from Df.Harness.Aspect.Providers.EvidenceIndexProvider import EvidenceIndexProvider
		return EvidenceIndexProvider.for_context(self)
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.analyze_context()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	def for_baseline(self) -> StageContext:
		# @used-by :meth:`StageContext.for_baseline()`
		def _build() -> StageContext:
			base = self.baseline_text()
			return StageContext(stage=self.stage, target=self.target, raw_text='' if None is base else base, baseline_text=None, tool_args=self.tool_args, payload=self.payload, extra=self.extra, allow_disk_baseline=False, policy=self.policy)
		return self.get_or_compute('baseline_context', _build)
	# @used-by :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.for_context()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.for_context()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.__analyze_ctx_cached()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.is_magento_context()`
	# @used-by :meth:`StageContext.baseline_text()`
	# @used-by :meth:`StageContext.commonmark_tokens()`
	# @used-by :meth:`StageContext.doc4_sentence_issues()`
	# @used-by :meth:`StageContext.for_baseline()`
	# @used-by :meth:`StageContext.js_tokens()`
	# @used-by :meth:`StageContext.parsed_commands()`
	# @used-by :meth:`StageContext.py_ast()`
	# @used-by :meth:`StageContext.raw_text()`
	# @used-by :meth:`StageContext.tier0_index()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	def get_or_compute(self, key: str, factory: Callable[[], Any]) -> Any:
		if key not in self.__cache:
			self.__cache[key] = factory()
		return self.__cache[key]
	# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck.Doc4HeadingNumberingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc5CliHygieneCheck.Doc5CliHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc5SchemaCheck.Doc5SchemaCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc5VerbatimDescCheck.Doc5VerbatimDescCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck.Exec5ProblemIssueCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.File6ScatterBannerCheck.File6ScatterBannerCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_01_stage_context_heading_tree_is_lazy_and_memoized()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	def heading_tree(self) -> Any:
		from Df.Harness.Aspect.Providers.HeadingTreeProvider import HeadingTreeProvider
		return HeadingTreeProvider.for_context(self)
	# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_01_aspect_catalog_registers_nonpy_specs_lazily_and_js_lexer_provider_memoizes()`
	def js_tokens(self) -> tuple[tuple[str, str, int], ...]:
		from Df.Harness.Aspect.Providers.JsLexerProvider import JsLexerProvider
		return self.get_or_compute('js_tokens', lambda: JsLexerProvider.tokenize(self.raw_text()))
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.evaluate()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	def parsed_commands(self) -> tuple[Any, ...]:
		from Df.Harness.Aspect.Providers.CommandAstProvider import CommandAstProvider
		cmd = str(self.tool_args.get('CommandLine') or self.tool_args.get('command') or '')
		return self.get_or_compute('parsed_commands', lambda: CommandAstProvider.parse(cmd))
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestSleepBudgetCheck.TestSleepBudgetCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.__analyze_ctx_cached()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	def py_ast(self) -> Any:
		from Df.Harness.Aspect.Providers.PythonAstProvider import PythonAstProvider
		return self.get_or_compute('py_ast', lambda: PythonAstProvider.parse(self.raw_text()))
	# @used-by :func:`test_app_registry_and_boundaries._install_demo_checks()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck.Code1MagentoEofNewlineCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck.Code2PhpUseAliasCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck.Doc4MarkdownTableCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck.StagedSubprocessHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.build_from_context()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.build_from_context()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.__analyze_ctx_cached()`
	# @used-by :meth:`StageContext.commonmark_tokens()`
	# @used-by :meth:`StageContext.doc4_sentence_issues()`
	# @used-by :meth:`StageContext.js_tokens()`
	# @used-by :meth:`StageContext.py_ast()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	def raw_text(self) -> str:
		# @used-by :meth:`StageContext.raw_text()`
		def _load() -> str:
			if None is not self.__raw_text:
				r = self.__raw_text
			else:
				from Df.Harness.Aspect.Providers.TextBaselineProvider import TextBaselineProvider
				r = TextBaselineProvider.resolve_text(self.target.path, self.__raw_text)
			return r
		return self.get_or_compute('raw_text', _load)
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	def tier0_index(self) -> Mapping[str, str]:
		from Df.Harness.Aspect.Providers.Tier0IndexProvider import Tier0IndexProvider
		paths = self.extra.get('tier0_paths') or ()
		return self.get_or_compute('tier0_index', lambda: Tier0IndexProvider.build(paths))
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_mutators()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	def with_tool_args(self, updated: dict[str, Any]) -> StageContext:
		merged = {**self.tool_args, **updated}
		return StageContext(stage=self.stage, target=self.target, raw_text=self.__raw_text, baseline_text=self.__baseline_text, tool_args=merged, payload=self.payload, extra=self.extra, allow_disk_baseline=self.__allow_disk_baseline, policy=self.policy)