# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeStylePreToolGate:
	NAME = 'CODE-STYLE-GATE'
	PRIORITY = 125
	TOOLS = frozenset({'write_file', 'edit_file'})
	# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
	# @used-by :func:`agent_tools.code_style_gate.evaluate_pre_tool_use_code_style()`
	# @used-by :func:`agent_tools.gates.code_style.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_thin_pretool_shims_and_checkers()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_enforces_js_private_tag_underscore_prefix_and_separate_ordering_in_pretool_and_staged()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_js_lexer_ignores_callbacks_comments_and_distinct_block_scopes()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_rejects_trailing_eof_newline_for_php_phtml_less_and_magento_js_but_allows_generic_js()`
	# @used-by :meth:`test_nonpy_code_style_gate.NonPyCodeStyleGateTests.test_rejects_unaliased_url_interface_in_php_and_phtml()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			from Df.Harness.Gate.CodeSizeAnalyzer import CodeSizeAnalyzer
			from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
			from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
			from Df.Harness.Tdd.Enforcement import Enforcement
			pl = payload or {}
			py_target = CodeSizeAnalyzer.resolve_python_target(args, pl)
			resolved = py_target if None is not py_target else NonPyCodeStyleSpecification.resolve_target(args, pl)
			if None is not resolved:
				repo_root, target, rel = resolved
				_, new_text, _, _ = Enforcement.compute_edited_content(name, args, target)
				if None is not new_text:
					errs = CodeStyleChecker(rel, new_text, baseline_source=Enforcement.git_head_text(repo_root, rel)).check() if None is not py_target else NonPyCodeStyleSpecification(repo_root, rel, new_text).violations()
					r = '; '.join(errs[:3]) if errs else None
		return r
