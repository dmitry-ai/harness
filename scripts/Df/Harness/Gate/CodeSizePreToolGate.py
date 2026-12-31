# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
# https://github.com/dmitry-ai/harness/issues/1565
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class CodeSizePreToolGate:
	NAME = 'CODE-SIZE-RATCHET-GATE'
	PRIORITY = 120
	TOOLS = frozenset({'write_file', 'edit_file'})
	# @used-by :func:`agent_tools.code_size_gate.evaluate_pre_tool_use_code_size()`
	# @used-by :func:`agent_tools.gates.code_size.check()`
	# @used-by tests/201–220/216.py::T216::t10
	# @used-by tests/201–220/216.py::T216::t11
	# @used-by tests/21–40/21.py::T21::t13
	# @used-by tests/21–40/21.py::T21::t16
	# @used-by tests/21–40/21.py::T21::t3
	# @used-by tests/41–60/44.py::T44::t7
	# @used-by tests/81–100/89.py::T89::t2
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | dict | None:
		# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
		# https://github.com/dmitry-ai/harness/issues/1565
		r: str | dict | None = None
		if name in ('write_file', 'edit_file'):
			from Df.Harness.Gate.CodeSizeAnalyzer import CodeSizeAnalyzer
			from Df.Harness.Tdd.Enforcement import Enforcement
			pl = payload or {}
			resolved = CodeSizeAnalyzer.resolve_python_target(args, pl)
			if None is not resolved:
				repo_root, target, rel = resolved
				old_disk, new_text, _, _ = Enforcement.compute_edited_content(name, args, target)
				if None is not new_text:
					# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
					# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
					# 2026-12-27
					# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
					# https://github.com/dmitry-ai/harness/issues/1074
					prior_text = old_disk if 'edit_file' == name and (not args.get('Edits')) else None
					checks = self.__policy_flags(pl, target)
					errs = self.__evaluate_content(rel, (new_text, Enforcement.git_head_text(repo_root, rel), prior_text), checks)
					# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
					# https://github.com/dmitry-ai/harness/issues/1565
					r = self.__format_decision(repo_root, rel, errs)
		return r
	# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`CodeSizePreToolGate.check()`
	@staticmethod
	def __evaluate_content(rel: str, texts: tuple[str, str | None, str | None], checks: tuple[bool, bool]) -> tuple[list[str], list[str]]:
		from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
		from Df.Harness.Gate.PythonIntegrity import PythonIntegrity
		new_text, base_text, prior_text = texts
		chk_size, chk_params = checks
		# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
		# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
		# https://github.com/dmitry-ai/harness/issues/1565
		size_errs = CodeSizeChecker(rel, new_text, baseline_source=base_text).check(check_size=chk_size, check_params=chk_params)
		if any(('syntax' in e.lower() for e in size_errs)):
			r = (size_errs, [])
		else:
			r = (PythonIntegrity.check(rel, new_text, baseline_source=base_text, prior_source=prior_text), size_errs)
		return r
	# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1565
	# @used-by :meth:`CodeSizePreToolGate.check()`
	@staticmethod
	def __format_decision(repo_root: Path, rel: str, errs: tuple[list[str], list[str]]) -> str | dict | None:
		hard_errs, size_errs = errs
		if hard_errs:
			r: str | dict | None = '; '.join((hard_errs + size_errs)[:3])
		elif not size_errs:
			r = None
		elif not CodeSizePreToolGate.__is_linked_worktree(repo_root):
			r = '; '.join(size_errs[:3])
		else:
			from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
			r = {'advisory': {'dedupe_key': CodeSizeChecker.violation_signature(rel, size_errs), 'hint': CodeSizeChecker.format_full_summary(rel, size_errs), 'rule_id': CodeSizePreToolGate.NAME}, 'decision': 'allow'}
		return r
	# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1565
	# @used-by :meth:`CodeSizePreToolGate.__format_decision()`
	@staticmethod
	def __is_linked_worktree(repo_root: Path) -> bool:
		dot_git = repo_root / '.git'
		r = False
		if dot_git.is_file():
			try:
				r = dot_git.read_text(encoding='utf-8', errors='replace')[:256].lstrip().startswith('gitdir:')
			except OSError:
				r = False
		return r
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`CodeSizePreToolGate.check()`
	@staticmethod
	def __policy_flags(payload: dict, target) -> tuple[bool, bool]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		pol = StageAdapter.resolve_policy_for_pre_tool(payload, target_path=str(target))
		size_waived = pol.grants_aspect('gate.code_size', 'code_file')
		return (not size_waived, not (size_waived or pol.grants_aspect('code4.func_params', 'code_file')))
