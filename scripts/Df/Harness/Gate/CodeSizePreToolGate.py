# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeSizePreToolGate:
	NAME = 'CODE-SIZE-RATCHET-GATE'
	PRIORITY = 120
	TOOLS = frozenset({'write_file', 'edit_file'})
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# @used-by :meth:`CodeSizePreToolGate.check()`
	@staticmethod
	def __evaluate_content(rel: str, new_text: str, base_text: str | None, prior_text: str | None=None) -> list[str]:
		from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
		from Df.Harness.Gate.PythonIntegrity import PythonIntegrity
		# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
		errs = CodeSizeChecker(rel, new_text, baseline_source=base_text).check()
		if not any(('syntax' in e.lower() for e in errs)):
			errs.extend(PythonIntegrity.check(rel, new_text, baseline_source=base_text, prior_source=prior_text))
		return errs
	# @used-by :func:`agent_tools.code_size_gate.evaluate_pre_tool_use_code_size()`
	# @used-by :func:`agent_tools.gates.code_size.check()`
	# @used-by tests/21–40/21.py::T21::t13
	# @used-by tests/21–40/21.py::T21::t16
	# @used-by tests/21–40/21.py::T21::t3
	# @used-by tests/41–60/44.py::T44::t7
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			from Df.Harness.Gate.CodeSizeAnalyzer import CodeSizeAnalyzer
			from Df.Harness.Tdd.Enforcement import Enforcement
			resolved = CodeSizeAnalyzer.resolve_python_target(args, payload or {})
			if None is not resolved:
				repo_root, target, rel = resolved
				old_disk, new_text, _, _ = Enforcement.compute_edited_content(name, args, target)
				if None is not new_text:
					# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
					# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
					prior_text = old_disk if 'edit_file' == name and (not args.get('Edits')) else None
					errs = self.__evaluate_content(rel, new_text, Enforcement.git_head_text(repo_root, rel), prior_text)
					r = '; '.join(errs[:3]) if errs else None
		return r
