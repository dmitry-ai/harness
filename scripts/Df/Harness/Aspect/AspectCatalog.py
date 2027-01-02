# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from collections.abc import Collection
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
class AspectCatalog:
	# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
	ANSWER_DOC4_ASPECT_IDS: frozenset[str] = frozenset({'doc4.hard_break', 'doc4.markdown_table', 'doc4.single_sentence'})
	ANSWER_LINK6_ASPECT_IDS: frozenset[str] = frozenset({'link6.repo_blob'})
	# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
	BROWSER_MCP_ASPECT_IDS: frozenset[str] = frozenset({'browser.mcp_config_autoconnect', 'browser.user_tab_guard', 'cdp.loopback_script'})
	CDP_ASPECT_IDS: frozenset[str] = frozenset({'browser.profile_access', 'cdp.active_port', 'cdp.cookie_storage', 'cdp.loopback_script', 'cdp.windows_lnk_max_path'})
	# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
	DF_ANALYSIS_ASPECT_IDS: frozenset[str] = frozenset({'doc2.hypotheses', 'doc3.methods', 'doc4.heading_numbering', 'doc5.cli_hygiene', 'doc5.schema', 'doc5.verbatim_desc', 'exec5.problem_issue', 'file6.scatter_banner'})
	# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	GIT_STAGED_ASPECT_IDS: frozenset[str] = frozenset({'code.operational_atomicity', 'code1.canonical_term_casing', 'code1.hardcoded_path_literal', 'code1.literal_unicode', 'code1.magento_eof_newline', 'code1.member_static_order', 'code1.no_blank_lines', 'code1.single_quotes', 'code1.single_return', 'code1.stringified_class_name', 'code1.stringified_code_blob', 'code1.tab_indent', 'code1.yoda', 'code2.js_private_jsdoc', 'code2.php_directory_separator', 'code2.php_private_prop_naming', 'code2.php_use_alias', 'code3.block_comment_continuity', 'code3.issue_comment_wrap', 'code3.test_structure_header', 'code3.xref_removal_no_comment', 'code4.func_params', 'code4.test_quality_hygiene', 'code4.test_sleep_budget', 'code4.test_subprocess_guard', 'staged.ast_guards', 'staged.gate_policy_invariant', 'staged.hook_specs', 'staged.issue_comment', 'staged.subprocess_hygiene'})
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	ISSUE_COMMENT_STYLE_ASPECT_IDS: frozenset[str] = frozenset({'code3.block_comment_continuity', 'code3.issue_comment_wrap', 'code3.xref_removal_no_comment'})
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	ISSUE_SCOPE_ASPECT_IDS: frozenset[str] = frozenset({'exec5.issue_atomic_scope'})
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	MARKDOWN_ASPECT_IDS: frozenset[str] = frozenset({'doc4.hard_break', 'doc4.markdown_table', 'doc4.markdown_table.rule_file', 'doc4.single_sentence', 'link6.repo_blob', 'verify1.local_numbers'})
	# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
	# https://github.com/dmitry-ai/harness/issues/1431
	# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
	# https://github.com/dmitry-ai/harness/issues/1432
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	NON_PY_CODE_STYLE_ASPECT_IDS: frozenset[str] = frozenset({'code1.canonical_term_casing', 'code1.hardcoded_path_literal', 'code1.literal_unicode', 'code1.magento_eof_newline', 'code1.member_static_order', 'code1.stringified_class_name', 'code1.stringified_code_blob', 'code1.yoda', 'code2.js_private_jsdoc', 'code2.php_directory_separator', 'code2.php_private_prop_naming', 'code2.php_use_alias', 'code4.func_params'})
	# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# "Enforce universal polyglot Stringified Code Blob ban":
	# https://github.com/dmitry-ai/harness/issues/1347
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# 2027-01-02
	# "Enforce polyglot hardcoded path and URL literal ban":
	# https://github.com/dmitry-ai/harness/issues/1718
	PYTHON_CODE_STYLE_ASPECT_IDS: frozenset[str] = frozenset({'code1.canonical_term_casing', 'code1.hardcoded_path_literal', 'code1.literal_unicode', 'code1.member_static_order', 'code1.no_blank_lines', 'code1.single_quotes', 'code1.single_return', 'code1.stringified_class_name', 'code1.stringified_code_blob', 'code1.tab_indent', 'code1.yoda', 'code3.test_structure_header', 'code4.test_quality_hygiene', 'code4.test_sleep_budget', 'code4.test_subprocess_guard'})
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	REFUSAL_BANNER_ASPECT_IDS: frozenset[str] = frozenset({'file6.refusal_banner'})
	# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
	RESPONSE_AUDITOR_ASPECT_IDS: frozenset[str] = frozenset({'kb1.url_membership', 'link.local_target', 'link5.non_www_policy', 'verify1.evidence_presence', 'verify1.link_title', 'verify1.quote_match'})
	# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
	STAGED_HARD_ASPECT_IDS: frozenset[str] = frozenset({'staged.ast_guards', 'staged.gate_policy_invariant', 'staged.hook_specs', 'staged.issue_comment', 'staged.subprocess_hygiene'})
	__DEFAULT_REGISTRY: AspectRegistry | None = None
	__MD_MUTATION_TOOLS: frozenset[str] = frozenset({'Edit', 'MultiEdit', 'Write', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file'})
	__SUB_REGISTRIES: dict[frozenset[str], AspectRegistry] = {}
	# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.BrowserMcpConfigCheck.BrowserMcpConfigCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.BrowserProfileAccessCheck.BrowserProfileAccessCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.BrowserUserTabCheck.BrowserUserTabCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.CdpActivePortCheck.CdpActivePortCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.CdpCookieStorageCheck.CdpCookieStorageCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.CdpLoopbackScriptCheck.CdpLoopbackScriptCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.CdpWindowsLnkCheck.CdpWindowsLnkCheck.evaluate()`
	@staticmethod
	def __cdp_browser_specs() -> tuple[AspectSpec, ...]:
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='cdp.active_port', rule_ref='EXEC-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=15, tool_selector=frozenset({'edit_file', 'read_file', 'write_file'}), module_path='Df.Harness.Aspect.Checks.CdpActivePortCheck', class_name='CdpActivePortCheck', description='Forbid reading or modifying browser DevToolsActivePort files outside Harness browser tools / Запрет чтения и правки DevToolsActivePort браузера'),
			AspectSpec(id='cdp.cookie_storage', rule_ref='EXEC-6', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=20, tool_selector=frozenset({'edit_file', 'read_file', 'write_file'}), module_path='Df.Harness.Aspect.Checks.CdpCookieStorageCheck', class_name='CdpCookieStorageCheck', description='Forbid reading or copying raw Chrome cookie and session storage files / Запрет прямого чтения cookie и хранилища сессий Chrome'),
			AspectSpec(id='cdp.loopback_script', rule_ref='EXEC-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=25, tool_selector=frozenset({'edit_file', 'invoke_subagent', 'run_command', 'write_file'}), module_path='Df.Harness.Aspect.Checks.CdpLoopbackScriptCheck', class_name='CdpLoopbackScriptCheck', description='Forbid ad-hoc shell or Python scripts probing Chrome DevTools loopback endpoints / Запрет самописных скриптов к локальному CDP-порту браузера'),
			AspectSpec(id='browser.mcp_config_autoconnect', rule_ref='EXEC-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=30, tool_selector=frozenset({'edit_file', 'write_file'}), module_path='Df.Harness.Aspect.Checks.BrowserMcpConfigCheck', class_name='BrowserMcpConfigCheck', description='Forbid modifying browser MCP autoconnect configuration or remote debugging targets / Запрет правки MCP autoconnect конфигурации браузера'),
			AspectSpec(id='browser.user_tab_guard', rule_ref='EXEC-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=35, tool_selector=frozenset({'mcp_*'}), module_path='Df.Harness.Aspect.Checks.BrowserUserTabCheck', class_name='BrowserUserTabCheck', description='Forbid touching, navigating, or closing user browser tabs outside dedicated agent windows / Запрет вмешательства в пользовательские вкладки браузера'),
			AspectSpec(id='cdp.windows_lnk_max_path', rule_ref='EXEC-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=40, tool_selector=frozenset({'run_command'}), module_path='Df.Harness.Aspect.Checks.CdpWindowsLnkCheck', class_name='CdpWindowsLnkCheck', description='Forbid creating Windows Chrome shortcuts exceeding MAX_PATH argument limits / Запрет превышения лимита MAX_PATH в ярлыках Chrome на Windows'),
			AspectSpec(id='browser.profile_access', rule_ref='EXEC-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=45, tool_selector=frozenset({'edit_file', 'read_file', 'write_file'}), module_path='Df.Harness.Aspect.Checks.BrowserProfileAccessCheck', class_name='BrowserProfileAccessCheck', description='Forbid direct file access to live Chrome user profile directories / Запрет прямого файлового доступа к профилям Chrome'),
		)
	# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck.Doc4HeadingNumberingCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Doc5CliHygieneCheck.Doc5CliHygieneCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Doc5SchemaCheck.Doc5SchemaCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Doc5VerbatimDescCheck.Doc5VerbatimDescCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck.Exec5ProblemIssueCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.File6ScatterBannerCheck.File6ScatterBannerCheck.evaluate()`
	@staticmethod
	def __df_analysis_specs() -> tuple[AspectSpec, ...]:
		surfs = frozenset({'chat_reply', 'markdown_file', 'plan_artifact'})
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='doc5.schema', rule_ref='DOC-5', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=180, module_path='Df.Harness.Aspect.Checks.Doc5SchemaCheck', class_name='Doc5SchemaCheck', description='Require structured DOC-5 problem analysis tracks and JSON metadata blocks / Обязательная структура треков и JSON-метаданных DOC-5'),
			AspectSpec(id='doc5.verbatim_desc', rule_ref='DOC-5', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=185, module_path='Df.Harness.Aspect.Checks.Doc5VerbatimDescCheck', class_name='Doc5VerbatimDescCheck', description='Require verbatim problem description without paraphrasing in DOC-5 reports / Дословное описание проблемы без пересказа в отчётах DOC-5'),
			AspectSpec(id='doc2.hypotheses', rule_ref='DOC-2', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=190, module_path='Df.Harness.Aspect.Checks.Doc2HypothesesCheck', class_name='Doc2HypothesesCheck', description='Require multi-hypothesis causal analysis with Status, evidence, and plausibility bounds / Многогипотезный анализ причин с оценками правдоподобия DOC-2'),
			AspectSpec(id='doc3.methods', rule_ref='DOC-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=195, module_path='Df.Harness.Aspect.Checks.Doc3MethodsCheck', class_name='Doc3MethodsCheck', description='Require admissible solution methods covering all hypotheses without rejected decoys / Допустимые методы решения всех гипотез без отклонённых заглушек DOC-3'),
			AspectSpec(id='exec5.problem_issue', rule_ref='EXEC-5', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=200, module_path='Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck', class_name='Exec5ProblemIssueCheck', description='Require an open unparented GitHub issue URL in DOC-5 problem metadata / Обязательная открытая корневая задача GitHub в метаданных проблемы EXEC-5'),
			AspectSpec(id='doc5.cli_hygiene', rule_ref='DOC-5', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=205, module_path='Df.Harness.Aspect.Checks.Doc5CliHygieneCheck', class_name='Doc5CliHygieneCheck', description='Require command-line hygiene audit track when CLI or hook failures occurred / Обязательный трек гигиены CLI при ошибках команд или хуков DOC-5'),
			# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
			AspectSpec(id='file6.scatter_banner', rule_ref='FILE-6', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=210, module_path='Df.Harness.Aspect.Checks.File6ScatterBannerCheck', class_name='File6ScatterBannerCheck', description='Require FILE-6 warning banner on proposals placing files outside the project root / Предупреждающий баннер FILE-6 при файлах вне корня проекта'),
			AspectSpec(id='doc4.heading_numbering', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=215, module_path='Df.Harness.Aspect.Checks.Doc4HeadingNumberingCheck', class_name='Doc4HeadingNumberingCheck', description='Require continuous monotonic heading numbering across Markdown responses / Сквозная иерархическая нумерация заголовков в Markdown-ответах DOC-4'),
		)
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck.Code3BlockCommentContinuityCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck.Code3IssueCommentWrapCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck.Code3XrefRemovalNoCommentCheck.evaluate()`
	@staticmethod
	def __issue_comment_style_specs() -> tuple[AspectSpec, ...]:
		stages = frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED})
		surfs = frozenset({'any', 'code_file'})
		tools = frozenset({'edit_file', 'write_file'})
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='code3.issue_comment_wrap', rule_ref='CODE-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=True, priority=267, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck', class_name='Code3IssueCommentWrapCheck', description='Wrap dated GitHub issue comments to 106 visual columns counting tabs as 4 spaces / Перенос датированных комментариев issue по ширине 106 колонок CODE-3'),
			AspectSpec(id='code3.block_comment_continuity', rule_ref='CODE-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=True, priority=268, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck', class_name='Code3BlockCommentContinuityCheck', description='Append chronological issue comments inside existing block comments without splitting lines / Непрерывность блочных комментариев при добавлении issue-ссылок CODE-3'),
			# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
			AspectSpec(id='code3.xref_removal_no_comment', rule_ref='CODE-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=269, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck', class_name='Code3XrefRemovalNoCommentCheck', description='Forbid adding issue or explanatory comments when the only diff is removing cross-reference annotations / Запрет лишних комментариев при одном лишь удалении xref-аннотаций'),
		)
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck.Exec5IssueAtomicScopeCheck.evaluate()`
	@staticmethod
	def __issue_scope_specs() -> tuple[AspectSpec, ...]:
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='exec5.issue_atomic_scope', rule_ref='EXEC-5', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'any', 'chat_reply', 'markdown_file'}), default_lifetime='conversation', priority=202, module_path='Df.Harness.Aspect.Checks.Exec5IssueAtomicScopeCheck', class_name='Exec5IssueAtomicScopeCheck', description='Require atomic single-concern GitHub issue scope with Scope Kind, Target Slice, and Acceptance Invariant / Атомарность одной задачи GitHub без смешивания несвязанных изменений EXEC-5'),
		)
	# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck.Code1MagentoEofNewlineCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck.Code2PhpUseAliasCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	@staticmethod
	def __non_py_code_style_specs() -> tuple[AspectSpec, ...]:
		stages = frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED})
		surfs = frozenset({'code_file'})
		tools = frozenset({'edit_file', 'write_file'})
		return (
			# 2026-12-29
			# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
			# https://github.com/dmitry-ai/harness/issues/1240
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='code1.member_static_order', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=245, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck', class_name='Code1MemberStaticOrderCheck', description='CODE-1 non-static (instance) before static class member ordering across Python, PHP, JavaScript, TypeScript, and Java / Порядок нестатических членов класса перед статическими CODE-1'),
			# 2026-12-31
			# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
			# https://github.com/dmitry-ai/harness/issues/1499
			AspectSpec(id='code1.literal_unicode', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=246, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck', class_name='Code1LiteralUnicodeCheck', description='CODE-1 literal UTF-8 Unicode characters instead of hex escape sequences across Python, JS/TS, PHP, Java, Kotlin, C/C++, and PowerShell / Литеральные символы UTF-8 вместо шестнадцатеричных escape-последовательностей CODE-1'),
			# 2026-12-30
			# "Enforce canonical technical term casing across all languages":
			# https://github.com/dmitry-ai/harness/issues/1345
			AspectSpec(id='code1.canonical_term_casing', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=247, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck', class_name='Code1CanonicalTermCasingCheck', description='CODE-1 canonical technical term casing (GraphQL, GitHub, PowerShell, TypeScript, etc.) across all languages / Единообразный регистр технических терминов во всех языках CODE-1'),
			# 2026-12-30
			# "Forbid stringified class names across all languages":
			# https://github.com/dmitry-ai/harness/issues/1346
			AspectSpec(id='code1.stringified_class_name', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=248, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck', class_name='Code1StringifiedClassNameCheck', description='CODE-1 ban on stringified fully qualified class names across PHP, Python, JS/TS, and Java / Запрет имён классов в строковых литералах во всех языках CODE-1'),
			# 2026-12-30
			# "Enforce universal polyglot Stringified Code Blob ban":
			# https://github.com/dmitry-ai/harness/issues/1347
			AspectSpec(id='code1.stringified_code_blob', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=249, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck', class_name='Code1StringifiedCodeBlobCheck', description='CODE-1 universal polyglot ban on Stringified Code Blobs (inline php -r, node -e, python -c, pwsh -Command, eval/exec, embedded code strings) / Универсальный запрет строковых блоков кода во всех языках CODE-1'),
			# 2027-01-02
			# "Enforce polyglot hardcoded path and URL literal ban":
			# https://github.com/dmitry-ai/harness/issues/1718
			AspectSpec(id='code1.hardcoded_path_literal', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=251, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck', class_name='Code1HardcodedPathLiteralCheck', description='CODE-1 polyglot ban on hardcoded directory/file path literals, inline slashes, and hardcoded URL literals / Универсальный запрет захардкоженных путей и URL в строковых литералах CODE-1'),
			AspectSpec(id='code1.magento_eof_newline', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=250, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck', class_name='Code1MagentoEofNewlineCheck', description='Forbid trailing blank lines or trailing newlines at EOF in Magento repository files / Запрет пустой строки или перевода строки в конце файлов Magento CODE-1'),
			# 2026-12-30
			# "Ban DIRECTORY_SEPARATOR in owned Magento PHP code via Code2PhpDirectorySeparatorCheck":
			# https://github.com/dmitry-ai/harness/issues/1431
			AspectSpec(id='code2.php_directory_separator', rule_ref='CODE-2', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=252, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck', class_name='Code2PhpDirectorySeparatorCheck', description='Forbid DIRECTORY_SEPARATOR constant in owned Magento PHP code and tests to prevent Windows backslash URL/path bugs / Запрет DIRECTORY_SEPARATOR в собственном PHP-коде Magento CODE-2'),
			# 2026-12-30
			# "Enforce mage2pro PHP private property naming via Code2PhpPrivatePropNamingCheck":
			# https://github.com/dmitry-ai/harness/issues/1432
			AspectSpec(id='code2.php_private_prop_naming', rule_ref='CODE-2', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=253, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck', class_name='Code2PhpPrivatePropNamingCheck', description='Enforce mage2pro II/A.2.8-II/A.2.9 private property naming (private $_camelCase vs private static $UPPER_SNAKE_CASE) / Именование приватных PHP-свойств II/A.2.8-II/A.2.9 CODE-2'),
			AspectSpec(id='code2.php_use_alias', rule_ref='CODE-2', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=255, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck', class_name='Code2PhpUseAliasCheck', description='Require short uppercase PHP use aliases per mage2pro conventions / Короткие заглавные псевдонимы PHP use по стандарту mage2pro CODE-2'),
			AspectSpec(id='code2.js_private_jsdoc', rule_ref='CODE-2', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=260, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck', class_name='Code2JsPrivateJsdocCheck', description='Require @private JSDoc tags, leading underscores, and alphabetical order on JS private members / Тег @private, подчёркивание и алфавитный порядок приватных JS-методов CODE-2'),
			# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
			# 2026-12-27
			# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
			# https://github.com/dmitry-ai/harness/issues/1074
			AspectSpec(id='code4.func_params', rule_ref='CODE-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=265, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code4FuncParamsCheck', class_name='Code4FuncParamsCheck', description='CODE-4 four-parameter limit across Python, PHP, JavaScript, TypeScript, and Java functions, methods, and lambdas / Лимит не более 4 параметров функций и методов CODE-4'),
		)
	# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1NoBlankLinesCheck.Code1NoBlankLinesCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1SingleQuotesCheck.Code1SingleQuotesCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1SingleReturnCheck.Code1SingleReturnCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1TabIndentCheck.Code1TabIndentCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.TestSleepBudgetCheck.TestSleepBudgetCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.TestStructureHeaderCheck.TestStructureHeaderCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.TestSubprocessGuardCheck.TestSubprocessGuardCheck.evaluate()`
	@staticmethod
	def __python_code_style_specs() -> tuple[AspectSpec, ...]:
		stages = frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED})
		surfs = frozenset({'code_file'})
		tools = frozenset({'edit_file', 'write_file'})
		return (
			# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
			# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='code4.test_subprocess_guard', rule_ref='CODE-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=216, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.TestSubprocessGuardCheck', class_name='TestSubprocessGuardCheck', description='Forbid spawning subprocesses inside Python unit tests / Запрет запуска подпроцессов в юнит-тестах Python CODE-4'),
			AspectSpec(id='code4.test_sleep_budget', rule_ref='CODE-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=217, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.TestSleepBudgetCheck', class_name='TestSleepBudgetCheck', description='Forbid non-zero time.sleep calls inside Python unit tests / Запрет ненулевого time.sleep в юнит-тестах Python CODE-4'),
			AspectSpec(id='code3.test_structure_header', rule_ref='CODE-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=218, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.TestStructureHeaderCheck', class_name='TestStructureHeaderCheck', description='Require numbered test class T<N> layout with dated GitHub issue headers on class and methods / Нумерованный класс T<N> и датированные issue-заголовки в тестах CODE-3'),
			# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
			AspectSpec(id='code4.test_quality_hygiene', rule_ref='CODE-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', ratchet_legacy=False, priority=219, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.TestQualityHygieneCheck', class_name='TestQualityHygieneCheck', description='Forbid source-grep assertions, stub tests, and live rules/skills prose reads in unit tests / Запрет source-grep, пустых заглушек и чтения прозы правил в тестах CODE-4'),
			AspectSpec(id='code1.no_blank_lines', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=220, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1NoBlankLinesCheck', class_name='Code1NoBlankLinesCheck', description='Forbid completely blank lines in Python source code / Запрет пустых строк в коде Python CODE-1'),
			AspectSpec(id='code1.yoda', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=225, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1YodaCheck', class_name='Code1YodaCheck', description='Require Yoda comparisons placing constants on the left side across Python, PHP, JS/TS, Java, and SQL predicates / Обязательные Йода-сравнения с константой слева в Python, PHP, JS/TS, Java и SQL CODE-1'),
			AspectSpec(id='code1.single_quotes', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=230, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1SingleQuotesCheck', class_name='Code1SingleQuotesCheck', description='Require single-quoted string literals by default in Python / Одинарные кавычки для строковых литералов в Python по умолчанию CODE-1'),
			AspectSpec(id='code1.tab_indent', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=235, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1TabIndentCheck', class_name='Code1TabIndentCheck', description='Require tab indentation instead of spaces in Python source code / Обязательная табуляция вместо пробелов в коде Python CODE-1'),
			AspectSpec(id='code1.single_return', rule_ref='CODE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=240, tool_selector=tools, module_path='Df.Harness.Aspect.Checks.Code1SingleReturnCheck', class_name='Code1SingleReturnCheck', description='Require at most one return statement per Python function or method / Единая точка возврата return в функциях и методах Python CODE-1'),
		)
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.RefusalBannerCheck.RefusalBannerCheck.evaluate()`
	@staticmethod
	def __refusal_banner_specs() -> tuple[AspectSpec, ...]:
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='file6.refusal_banner', rule_ref='FILE-6', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'any', 'chat_reply', 'plan_artifact'}), default_lifetime='turn', priority=6, module_path='Df.Harness.Aspect.Checks.RefusalBannerCheck', class_name='RefusalBannerCheck', description='Require FILE-6 refusal or unfinished-work banner when refusing, deferring, or escalating unresolved work / Обязательный баннер отказа или незавершённой работы FILE-6'),
		)
	# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Kb1UrlMembershipCheck.Kb1UrlMembershipCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Link5NonWwwPolicyCheck.Link5NonWwwPolicyCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Verify1EvidencePresenceCheck.Verify1EvidencePresenceCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Verify1LinkTitleCheck.Verify1LinkTitleCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.Verify1QuoteMatchCheck.Verify1QuoteMatchCheck.evaluate()`
	@staticmethod
	def __response_auditor_specs() -> tuple[AspectSpec, ...]:
		surfs = frozenset({'chat_reply', 'markdown_file', 'plan_artifact'})
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='kb1.url_membership', rule_ref='KB-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=150, module_path='Df.Harness.Aspect.Checks.Kb1UrlMembershipCheck', class_name='Kb1UrlMembershipCheck', description='Require cited external URLs to match verified KB/Evidence captures / Обязательное наличие внешних URL в сохранённой базе KB/Evidence'),
			AspectSpec(id='verify1.link_title', rule_ref='VERIFY-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=155, module_path='Df.Harness.Aspect.Checks.Verify1LinkTitleCheck', class_name='Verify1LinkTitleCheck', description='Require cited external link titles to match verified KB/Evidence observations / Соответствие заголовков ссылок сохранённым наблюдениям VERIFY-1'),
			AspectSpec(id='verify1.evidence_presence', rule_ref='VERIFY-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=160, module_path='Df.Harness.Aspect.Checks.Verify1EvidencePresenceCheck', class_name='Verify1EvidencePresenceCheck', description='Require valid saved primary KB/Evidence observations for external links / Обязательное первичное сохранённое доказательство для внешних ссылок VERIFY-1'),
			AspectSpec(id='verify1.quote_match', rule_ref='VERIFY-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=165, module_path='Df.Harness.Aspect.Checks.Verify1QuoteMatchCheck', class_name='Verify1QuoteMatchCheck', description='Require quoted evidence excerpts to match saved primary observations verbatim / Дословное совпадение цитат с первичными источниками VERIFY-1'),
			AspectSpec(id='link5.non_www_policy', rule_ref='LINK-5', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=170, module_path='Df.Harness.Aspect.Checks.Link5NonWwwPolicyCheck', class_name='Link5NonWwwPolicyCheck', description='Require omitting leading www. in user-facing links whenever non-www host works / Опускание префикса www. в пользовательских ссылках LINK-5'),
			AspectSpec(id='link.local_target', rule_ref='LINK-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.ANSWER_PREPARE}), allowed_surfaces=surfs, default_lifetime='turn', priority=175, module_path='Df.Harness.Aspect.Checks.LinkLocalTargetCheck', class_name='LinkLocalTargetCheck', description='Require local Markdown link targets to resolve to existing files and anchors / Проверка существования локальных файлов и якорей в ссылках LINK-1'),
		)
	# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck.CodeOperationalAtomicityCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck.StagedSubprocessHygieneCheck.evaluate()`
	@staticmethod
	def __staged_hard_specs() -> tuple[AspectSpec, ...]:
		stages = frozenset({Stage.GIT_STAGED})
		surfs = frozenset({'any'})
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			# 2026-12-31
			# "Implement polyglot operational atomicity gate and AspectCatalog registration":
			# https://github.com/dmitry-ai/harness/issues/1470
			AspectSpec(id='code.operational_atomicity', rule_ref='EXEC-7', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=frozenset({'any', 'code_file'}), default_lifetime='turn', priority=268, module_path='Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck', class_name='CodeOperationalAtomicityCheck', description='Enforce polyglot operational atomicity, fsync durability, resource cleanup, and runtime-state hygiene / Полиглотный гейт атомарности записей, fsync и очистки ресурсов EXEC-7'),
			AspectSpec(id='staged.subprocess_hygiene', rule_ref='EXEC-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=270, module_path='Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck', class_name='StagedSubprocessHygieneCheck', description='Verify staged code obeys subprocess working-directory and stdin hygiene invariants / Проверка гигиены подпроцессов в staged-коммите EXEC-1'),
			AspectSpec(id='staged.issue_comment', rule_ref='CODE-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=275, module_path='Df.Harness.Aspect.Checks.StagedIssueCommentCheck', class_name='StagedIssueCommentCheck', description='Verify staged executable edits carry required contextual dated GitHub issue comments / Проверка контекстных датированных issue-комментариев в staged-коммите CODE-3'),
			AspectSpec(id='staged.hook_specs', rule_ref='EXEC-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=280, module_path='Df.Harness.Aspect.Checks.StagedHookSpecsCheck', class_name='StagedHookSpecsCheck', description='Verify staged hook modules satisfy startup import-time budgets and runtime specs / Проверка бюджета импорта и спецификаций хуков в staged-коммите EXEC-1'),
			AspectSpec(id='staged.ast_guards', rule_ref='EXEC-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=285, module_path='Df.Harness.Aspect.Checks.StagedAstGuardsCheck', class_name='StagedAstGuardsCheck', description='Verify staged Python code satisfies static AST guards such as JsonlSplitlinesBan and NlParserBan / Проверка статических AST-гардов в staged-коммите EXEC-1'),
			AspectSpec(id='staged.gate_policy_invariant', rule_ref='EXEC-5', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=stages, allowed_surfaces=surfs, default_lifetime='turn', priority=290, module_path='Df.Harness.Aspect.Checks.StagedGatePolicyCheck', class_name='StagedGatePolicyCheck', description='Verify staged gate policy changes preserve Harness enforcement invariants / Проверка сохранности инвариантов политики гейтов в staged-коммите EXEC-5'),
		)
	# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
	# @used-by :meth:`AspectCatalog.build_registry()`
	# @uses :meth:`Df.Harness.Aspect.Checks.JournalRequiredCheck.JournalRequiredCheck.evaluate()`
	@classmethod
	def __wave1_specs(cls) -> tuple[AspectSpec, ...]:
		md_tools = cls.__MD_MUTATION_TOOLS
		return (
			# 2026-12-29
			# "Populate bilingual semantic descriptions for atomic AspectCatalog entries":
			# https://github.com/dmitry-ai/harness/issues/1284
			AspectSpec(id='file3.journal_required', rule_ref='FILE-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.TURN_STOP}), allowed_surfaces=frozenset({'any', 'chat_reply'}), default_lifetime='turn', priority=5, module_path='Df.Harness.Aspect.Checks.JournalRequiredCheck', class_name='JournalRequiredCheck', description='Require saving verbatim request and final response through answer-prepare into the turn journal / Обязательная запись запроса и ответа в журнал хода FILE-3'),
			# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
			AspectSpec(id='file3.turn_state_perimeter', rule_ref='FILE-3', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), default_lifetime='turn', priority=10, module_path='Df.Harness.Aspect.Checks.TurnStatePerimeterCheck', class_name='TurnStatePerimeterCheck', description='Forbid direct writes to journal, turn-state, or receipt files outside Harness tools / Запрет прямой правки журнала, состояния хода и квитанций FILE-3'),
			AspectSpec(id='doc4.markdown_table.rule_file', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=95, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck', class_name='Doc4MarkdownTableCheck', description='Forbid Markdown tables inside Harness rule files / Запрет Markdown-таблиц внутри файлов правил DOC-4'),
			AspectSpec(id='doc4.markdown_table', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file', 'plan_artifact'}), default_lifetime='conversation', ratchet_legacy=True, priority=100, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck', class_name='Doc4MarkdownTableCheck', description='Forbid Markdown tables in chat replies, Markdown files, and plan artifacts / Запрет Markdown-таблиц в ответах, Markdown-файлах и планах DOC-4'),
			AspectSpec(id='doc4.single_sentence', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file', 'plan_artifact', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=110, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4SingleSentenceCheck', class_name='Doc4SingleSentenceCheck', description='Require starting every prose sentence on its own line in Markdown documents / Каждое предложение с новой строки в Markdown DOC-4'),
			AspectSpec(id='doc4.hard_break', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file', 'plan_artifact', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=120, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Doc4HardBreakCheck', class_name='Doc4HardBreakCheck', description='Require two trailing spaces hard breaks at the end of Markdown prose lines / Два завершающих пробела hard break в конце строк Markdown DOC-4'),
			AspectSpec(id='link6.repo_blob', rule_ref='LINK-6', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'markdown_file', 'plan_artifact', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=130, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Link6RepoBlobCheck', class_name='Link6RepoBlobCheck', description='Require pushed daily-tag GitHub blob URLs instead of file:/// links for GitHub repos / Тегированные GitHub blob-ссылки вместо file:/// для репозиториев LINK-6'),
			# 2026-12-29
			# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
			# https://github.com/dmitry-ai/harness/issues/1278
			AspectSpec(id='verify1.local_numbers', rule_ref='VERIFY-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'markdown_file', 'plan_artifact', 'rule_file'}), default_lifetime='turn', ratchet_legacy=True, priority=140, tool_selector=md_tools, module_path='Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck', class_name='Verify1LocalNumbersCheck', description='Forbid unverified local numeric claims without primary observation backing in Markdown / Запрет неподтверждённых чисел без первоисточника в Markdown VERIFY-1'),
		)
	# @used-by :meth:`AspectCatalog.default_registry()`
	# @used-by tests/121–140/130.py
	# @used-by tests/1–20/20.py::T20::t7
	# @used-by tests/201–220/210.py::T210::t13
	# @used-by tests/201–220/213.py
	# @used-by tests/21–40/25.py::T25::t1
	# @used-by tests/21–40/25.py::T25::t7
	# @used-by tests/21–40/36.py::T36::t2
	# @used-by tests/21–40/36.py::T36::t3
	# @used-by tests/21–40/36.py::T36::t4
	# @used-by tests/21–40/36.py::T36::t6
	# @used-by tests/21–40/36.py::T36::t9
	# @used-by tests/221–240/223.py::T223::t1
	# @used-by tests/221–240/230.py
	# @used-by tests/221–240/231.py
	# @used-by tests/221–240/236.py::T236::_run_begin_case
	# @used-by tests/261–280/263.py
	# @used-by tests/41–60/42.py
	# @used-by tests/41–60/42.py::T42::t10
	# @used-by tests/41–60/42.py::T42::t12
	# @used-by tests/41–60/42.py::T42::t13
	# @used-by tests/41–60/42.py::T42::t15
	# @used-by tests/41–60/42.py::T42::t3
	# @used-by tests/41–60/42.py::T42::t4
	# @used-by tests/41–60/42.py::T42::t5
	# @used-by tests/41–60/45.py
	# @used-by tests/41–60/50.py
	# @used-by tests/41–60/50.py::T50::t6
	# @used-by tests/41–60/55.py
	# @used-by tests/41–60/55.py::T55::t7
	# @used-by tests/41–60/56.py
	# @used-by tests/41–60/56.py::T56::t3
	# @used-by tests/41–60/56.py::T56::t4
	# @used-by tests/41–60/56.py::T56::t5
	# @used-by tests/41–60/56.py::T56::t6
	# @used-by tests/41–60/56.py::T56::t8
	# @used-by tests/61–80/63.py
	# @used-by tests/61–80/77.py::T77::t1
	# @used-by tests/81–100/83.py::T83::t5
	# @used-by tests/81–100/89.py
	@classmethod
	def build_registry(cls) -> AspectRegistry:
		reg = AspectRegistry()
		# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
		# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
		# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
		# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
		# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
		# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
		# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
		for spec in (*cls.__wave1_specs(), *cls.__refusal_banner_specs(), *cls.__cdp_browser_specs(), *cls.__response_auditor_specs(), *cls.__df_analysis_specs(), *cls.__issue_comment_style_specs(), *cls.__issue_scope_specs(), *cls.__python_code_style_specs(), *cls.__non_py_code_style_specs(), *cls.__staged_hard_specs(), *HarnessGateSpecs.specs()):
			reg.register(spec)
		return reg
	# @used-by :meth:`AspectCatalog.sub_registry()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneCanaryCorpus.ControlPlaneCanaryCorpus.run_suite()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__merged_registry()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__default_registry_for_turn()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_in_begin()`
	# @used-by tests/101–120/106.py::T106::t1
	# @used-by tests/101–120/106.py::T106::t2
	# @used-by tests/121–140/130.py
	# @used-by tests/141–160/142.py::T142::t2
	# @used-by tests/141–160/145.py::T145::t9
	# @used-by tests/141–160/146.py::T146::t3
	# @used-by tests/141–160/150.py::T150::t1
	# @used-by tests/141–160/150.py::T150::t2
	# @used-by tests/141–160/152.py
	# @used-by tests/141–160/153.py
	# @used-by tests/161–180/166.py
	# @used-by tests/161–180/175.py
	# @used-by tests/1–20/17.py
	# @used-by tests/1–20/2.py::T2::t4
	# @used-by tests/201–220/205.py::T205::t11
	# @used-by tests/201–220/219.py
	# @used-by tests/201–220/220.py
	# @used-by tests/81–100/83.py
	# @used-by tests/81–100/89.py::T89::t1
	@classmethod
	def default_registry(cls) -> AspectRegistry:
		if None is cls.__DEFAULT_REGISTRY:
			cls.__DEFAULT_REGISTRY = cls.build_registry()
		return cls.__DEFAULT_REGISTRY
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_markdown_slop_issues()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__check_style_aspects()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__check_turn_perimeter()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__run_banner_gate()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.validate()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.lint_issue_scope()`
	# @used-by tests/121–140/130.py
	# @used-by tests/141–160/142.py
	# @used-by tests/141–160/142.py::T142::t2
	# @used-by tests/141–160/154.py
	# @used-by tests/161–180/172.py::T172::t4
	# @used-by tests/161–180/173.py::T173::t4
	# @used-by tests/161–180/174.py::T174::t4
	# @used-by tests/161–180/175.py
	# @used-by tests/181–200/187.py
	# @used-by tests/181–200/187.py::T187::t4
	# @used-by tests/181–200/193.py
	# @used-by tests/181–200/195.py::T195::t3
	# @used-by tests/181–200/196.py::T196::t3
	# @used-by tests/1–20/2.py::T2::t4
	# @used-by tests/1–20/20.py::T20::t8
	# @used-by tests/1–20/3.py::T3::t5
	# @used-by tests/201–220/204.py
	# @used-by tests/201–220/213.py
	# @used-by tests/21–40/23.py
	# @used-by tests/21–40/25.py::T25::t2
	# @used-by tests/21–40/26.py
	# @used-by tests/21–40/31.py
	# @used-by tests/21–40/37.py
	# @used-by tests/221–240/221.py
	# @used-by tests/261–280/263.py::T263::t5
	# @used-by tests/41–60/45.py
	# @used-by tests/41–60/50.py
	# @used-by tests/61–80/63.py::T63::t6
	# @used-by tests/61–80/66.py
	# @used-by tests/61–80/77.py::T77::t5
	# @used-by tests/81–100/82.py
	# @used-by tests/81–100/83.py
	# @used-by tests/81–100/83.py::T83::t3
	# @used-by tests/81–100/83.py::T83::t4
	# @used-by tests/81–100/89.py
	@classmethod
	def sub_registry(cls, aspect_ids: Collection[str]) -> AspectRegistry:
		key = frozenset(aspect_ids)
		if key not in cls.__SUB_REGISTRIES:
			reg = AspectRegistry()
			for spec in cls.default_registry().all_specs():
				if spec.id in key:
					reg.register(spec)
			cls.__SUB_REGISTRIES[key] = reg
		return cls.__SUB_REGISTRIES[key]
