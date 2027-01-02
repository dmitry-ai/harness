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
	# @used-by tests/161–180/165.py::T165::_eval
	# @used-by tests/161–180/165.py::T165::t5
	# @used-by tests/161–180/165.py::T165::t8
	# @used-by tests/161–180/177.py::T177::t2
	# @used-by tests/181–200/183.py::T183::t2
	# @used-by tests/181–200/183.py::T183::t4
	# @used-by tests/181–200/195.py::T195::_eval
	# @used-by tests/181–200/195.py::T195::t3
	# @used-by tests/181–200/196.py::T196::_eval
	# @used-by tests/181–200/196.py::T196::t3
	# @used-by tests/1–20/14.py::T14::t10
	# @used-by tests/1–20/14.py::T14::t14
	# @used-by tests/1–20/14.py::T14::t18
	# @used-by tests/1–20/14.py::T14::t19
	# @used-by tests/1–20/14.py::T14::t20
	# @used-by tests/1–20/14.py::T14::t21
	# @used-by tests/1–20/14.py::T14::t5
	# @used-by tests/1–20/14.py::T14::t6
	# @used-by tests/1–20/14.py::T14::t7
	# @used-by tests/201–220/203.py::T203::_stage_ctx
	# @used-by tests/201–220/203.py::T203::t8
	# @used-by tests/201–220/205.py::T205::t6
	# @used-by tests/201–220/205.py::T205::t8
	# @used-by tests/221–240/221.py::T221::t4
	# @used-by tests/221–240/226.py::T226::t3
	# @used-by tests/241–260/250.py::T250::_eval
	# @used-by tests/41–60/41.py::T41::t10
	# @used-by tests/41–60/41.py::T41::t3
	# @used-by tests/41–60/41.py::T41::t4
	# @used-by tests/41–60/41.py::T41::t9
	# @used-by tests/41–60/57.py::T57::_eval
	# @used-by tests/41–60/57.py::T57::t7
	# @used-by tests/41–60/57.py::T57::t8
	# @used-by tests/61–80/62.py::T62::t10
	# @used-by tests/61–80/62.py::T62::t19
	# @used-by tests/61–80/62.py::T62::t5
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t4
	# @used-by tests/81–100/100.py::T100::t15
	# @used-by tests/81–100/100.py::T100::t17
	# @used-by tests/81–100/100.py::T100::t19
	# @used-by tests/81–100/100.py::T100::t9
	# @used-by tests/81–100/90.py::T90::_eval
	# @used-by tests/81–100/91.py::T91::_eval
	# @used-by tests/81–100/91.py::T91::t1
	# @used-by tests/81–100/91.py::T91::t9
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
	# @used-by :meth:`Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck.ComposerVersionDigitsCheck.__read_baseline()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__is_candidate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck.PhpDiAbiCompatibilityCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__read_head_text()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.__resolve_baseline()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.__resolve_baseline()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.__resolve_baseline()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.__resolve_baseline()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.__resolve_baseline()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.__eval_non_py()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck.Code3XrefRemovalNoCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_source()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck.StagedSubprocessHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.analyze_context()`
	# @used-by :meth:`StageContext.for_baseline()`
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
	# @used-by unused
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
	def evidence_index(self) -> Any:
		from Df.Harness.Aspect.Providers.EvidenceIndexProvider import EvidenceIndexProvider
		return EvidenceIndexProvider.for_context(self)
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__eval_single()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.analyze_context()`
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
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.is_upstream_magento_core_file()`
	# @used-by :meth:`StageContext.baseline_text()`
	# @used-by :meth:`StageContext.commonmark_tokens()`
	# @used-by :meth:`StageContext.doc4_sentence_issues()`
	# @used-by :meth:`StageContext.for_baseline()`
	# @used-by :meth:`StageContext.js_tokens()`
	# @used-by :meth:`StageContext.parsed_commands()`
	# @used-by :meth:`StageContext.py_ast()`
	# @used-by :meth:`StageContext.raw_text()`
	# @used-by :meth:`StageContext.tier0_index()`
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
	def heading_tree(self) -> Any:
		from Df.Harness.Aspect.Providers.HeadingTreeProvider import HeadingTreeProvider
		return HeadingTreeProvider.for_context(self)
	# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by tests/1–20/20.py::T20::t7
	def js_tokens(self) -> tuple[tuple[str, str, int], ...]:
		from Df.Harness.Aspect.Providers.JsLexerProvider import JsLexerProvider
		return self.get_or_compute('js_tokens', lambda: JsLexerProvider.tokenize(self.raw_text()))
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoDeployLockdownCheck.MagentoDeployLockdownCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoEnvConfigTransferCheck.MagentoEnvConfigTransferCheck.evaluate()`
	def parsed_commands(self) -> tuple[Any, ...]:
		from Df.Harness.Aspect.Providers.CommandAstProvider import CommandAstProvider
		cmd = str(self.tool_args.get('CommandLine') or self.tool_args.get('command') or '')
		return self.get_or_compute('parsed_commands', lambda: CommandAstProvider.parse(cmd))
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_source()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestSleepBudgetCheck.TestSleepBudgetCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestSubprocessGuardCheck.TestSubprocessGuardCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.__analyze_ctx_cached()`
	def py_ast(self) -> Any:
		from Df.Harness.Aspect.Providers.PythonAstProvider import PythonAstProvider
		return self.get_or_compute('py_ast', lambda: PythonAstProvider.parse(self.raw_text()))
	# @used-by :meth:`Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck.ComposerVersionDigitsCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__resolve_candidate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.__is_candidate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__is_candidate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__is_candidate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck.PhpDiAbiCompatibilityCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__read_staged_blobs()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_file()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck.Code1MagentoEofNewlineCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.__eval_non_py()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck.Code2PhpUseAliasCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck.Code3BlockCommentContinuityCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck.Code3IssueCommentWrapCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck.Code3XrefRemovalNoCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.__eval_source()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck.Doc4MarkdownTableCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck.Exec5IssueAtomicScopeCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck.StagedSubprocessHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.build_from_context()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.build_from_context()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.__analyze_ctx_cached()`
	# @used-by :meth:`StageContext.commonmark_tokens()`
	# @used-by :meth:`StageContext.doc4_sentence_issues()`
	# @used-by :meth:`StageContext.js_tokens()`
	# @used-by :meth:`StageContext.py_ast()`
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
	# @used-by unused
	def tier0_index(self) -> Mapping[str, str]:
		from Df.Harness.Aspect.Providers.Tier0IndexProvider import Tier0IndexProvider
		paths = self.extra.get('tier0_paths') or ()
		return self.get_or_compute('tier0_index', lambda: Tier0IndexProvider.build(paths))
	# @used-by :meth:`Df.Harness.Aspect.GateEngine.GateEngine.__run_mutators()`
	def with_tool_args(self, updated: dict[str, Any]) -> StageContext:
		merged = {**self.tool_args, **updated}
		return StageContext(stage=self.stage, target=self.target, raw_text=self.__raw_text, baseline_text=self.__baseline_text, tool_args=merged, payload=self.payload, extra=self.extra, allow_disk_baseline=self.__allow_disk_baseline, policy=self.policy)