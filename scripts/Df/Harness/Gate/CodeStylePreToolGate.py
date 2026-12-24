# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeStylePreToolGate:
	NAME = 'CODE-STYLE-GATE'
	PRIORITY = 125
	TOOLS = frozenset({'write_file', 'edit_file'})
	# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
	# @used-by :meth:`CodeStylePreToolGate.check()`
	@staticmethod
	def __check_nonpy(repo_root, target, rel: str, new_text: str, name: str, pl: dict) -> list[str]:
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
		pol = StageAdapter.resolve_policy_for_pre_tool(pl, target_path=str(target))
		return NonPyCodeStyleSpecification(repo_root, rel, new_text, policy=pol, stage=Stage.PRE_TOOL, tool_name=name).violations()
	# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
	# @used-by :meth:`CodeStylePreToolGate.check()`
	@staticmethod
	def __check_python(repo_root, target, rel: str, new_text: str, name: str, pl: dict) -> list[str]:
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
		from Df.Harness.Tdd.Enforcement import Enforcement
		pol = StageAdapter.resolve_policy_for_pre_tool(pl, target_path=str(target))
		return CodeStyleChecker(rel, new_text, baseline_source=Enforcement.git_head_text(repo_root, rel), policy=pol, stage=Stage.PRE_TOOL, tool_name=name).check()
	# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
	# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
	# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
	# @used-by :func:`agent_tools.code_style_gate.evaluate_pre_tool_use_code_style()`
	# @used-by :func:`agent_tools.gates.code_style.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_thin_pretool_shims_and_checkers()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_03_pretool_policy_grants_waive_nonpy_aspects()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_enforces_js_private_tag_underscore_prefix_and_separate_ordering_in_pretool_and_staged()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_js_lexer_ignores_callbacks_comments_and_distinct_block_scopes()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_rejects_trailing_eof_newline_for_php_phtml_less_and_magento_js_but_allows_generic_js()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_rejects_unaliased_url_interface_in_php_and_phtml()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_04_code_style_checker_pretool_and_staged_gates_enforce_test_sleep_budget()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_05_r1_single_parse_pretool_policy_and_lite_non_deferral()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			from Df.Harness.Gate.CodeSizeAnalyzer import CodeSizeAnalyzer
			from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
			from Df.Harness.Tdd.Enforcement import Enforcement
			pl = payload or {}
			py_target = CodeSizeAnalyzer.resolve_python_target(args, pl)
			resolved = py_target if None is not py_target else NonPyCodeStyleSpecification.resolve_target(args, pl)
			if None is not resolved:
				repo_root, target, rel = resolved
				_, new_text, _, _ = Enforcement.compute_edited_content(name, args, target)
				if None is not new_text:
					errs = self.__check_python(repo_root, target, rel, new_text, name, pl) if None is not py_target else self.__check_nonpy(repo_root, target, rel, new_text, name, pl)
					r = '; '.join(errs[:3]) if errs else None
		return r