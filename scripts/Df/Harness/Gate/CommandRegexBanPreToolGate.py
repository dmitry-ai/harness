# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
from agent_tools.shell_audit import normalize_host_path
from agent_tools.tdd.enforcement import _compute_edited_content
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
# @used-by :mod:`agent_tools.gates.command_regex_ban`
class CommandRegexBanPreToolGate:
	NAME = 'COMMAND-REGEX-BAN-GATE'
	PRIORITY = 72
	TOOLS = frozenset({'edit_file', 'write_file'})
	# @used-by :func:`agent_tools.gates.command_regex_ban.check()`
	# @used-by tests/101–120/102.py::T102::t11
	# @used-by tests/21–40/21.py::T21::t15
	# @used-by tests/21–40/22.py::T22::t6
	# @used-by tests/41–60/43.py::T43::t10
	# @used-by tests/41–60/43.py::T43::t6
	# @used-by tests/61–80/67.py::T67::t7
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		raw_p = str((args or {}).get('Path') or '').strip()
		if name in CommandRegexBanPreToolGate.TOOLS and raw_p:
			cwd_raw = str((payload or {}).get('cwd') or '').strip()
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			repo_root, rel = CommandRegexBanPreToolGate.__resolve_target(target)
			# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
			# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
			if CommandRegexBanPreToolGate.__is_any_target(rel):
				_, new_text, _, _ = _compute_edited_content(name, args or {}, target)
				if None is not new_text and (errs := CommandRegexBanPreToolGate.__evaluate_all(repo_root, rel, new_text)):
					r = '; '.join(errs[:3])
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`CommandRegexBanPreToolGate.check()`
	@staticmethod
	def __evaluate_all(repo_root: Path | None, rel: str, new_text: str) -> list[str]:
		from Df.Harness.Gate.InlinePythonBlobSpecification import InlinePythonBlobSpecification
		from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
		errs = CommandRegexBanSpecification.evaluate_source(new_text, rel_path=rel)
		if NlParserBanSpecification.is_target(rel):
			errs.extend(CommandRegexBanPreToolGate.__evaluate_nl(repo_root, rel, new_text))
		if InlinePythonBlobSpecification.is_target(rel):
			errs.extend(CommandRegexBanPreToolGate.__evaluate_inline_py(repo_root, rel, new_text))
		# 2026-12-28
		# "Add JsonlSplitlinesBanSpecification static AST guard":
		# https://github.com/dmitry-ai/harness/issues/1169
		errs.extend(CommandRegexBanPreToolGate.__evaluate_jsonl(repo_root, rel, new_text))
		return errs
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`CommandRegexBanPreToolGate.__evaluate_all()`
	@staticmethod
	def __evaluate_inline_py(repo_root: Path | None, rel: str, new_text: str) -> list[str]:
		from Df.Harness.Gate.InlinePythonBlobSpecification import InlinePythonBlobSpecification
		errs = InlinePythonBlobSpecification.evaluate_source(new_text, rel_path=rel)
		if errs and None is not repo_root:
			from Df.Harness.Tdd.Enforcement import Enforcement
			base_text = Enforcement.git_head_text(repo_root, rel)
			if None is not base_text:
				errs = InlinePythonBlobSpecification.evaluate_source(new_text, rel_path=rel, baseline_source=base_text)
		return errs
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :meth:`CommandRegexBanPreToolGate.__evaluate_all()`
	@staticmethod
	def __evaluate_jsonl(repo_root: Path | None, rel: str, new_text: str) -> list[str]:
		from Df.Harness.Gate.JsonlSplitlinesBanSpecification import JsonlSplitlinesBanSpecification
		errs = JsonlSplitlinesBanSpecification.evaluate_source(new_text, rel_path=rel)
		if errs and None is not repo_root:
			from Df.Harness.Tdd.Enforcement import Enforcement
			base_text = Enforcement.git_head_text(repo_root, rel)
			if None is not base_text:
				errs = JsonlSplitlinesBanSpecification.evaluate_source(new_text, rel_path=rel, baseline_source=base_text)
		return errs
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`CommandRegexBanPreToolGate.__evaluate_all()`
	@staticmethod
	def __evaluate_nl(repo_root: Path | None, rel: str, new_text: str) -> list[str]:
		from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
		errs = NlParserBanSpecification.evaluate_source(new_text, rel_path=rel)
		if errs and None is not repo_root:
			from Df.Harness.Tdd.Enforcement import Enforcement
			base_text = Enforcement.git_head_text(repo_root, rel)
			if None is not base_text:
				errs = NlParserBanSpecification.evaluate_source(new_text, rel_path=rel, baseline_source=base_text)
		return errs
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`CommandRegexBanPreToolGate.check()`
	@staticmethod
	def __is_any_target(rel: str) -> bool:
		from Df.Harness.Gate.InlinePythonBlobSpecification import InlinePythonBlobSpecification
		# 2026-12-28
		# "Add JsonlSplitlinesBanSpecification static AST guard":
		# https://github.com/dmitry-ai/harness/issues/1169
		from Df.Harness.Gate.JsonlSplitlinesBanSpecification import JsonlSplitlinesBanSpecification
		from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
		return CommandRegexBanSpecification.is_target(rel) or NlParserBanSpecification.is_target(rel) or InlinePythonBlobSpecification.is_target(rel) or JsonlSplitlinesBanSpecification.is_target(rel)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :meth:`CommandRegexBanPreToolGate.check()`
	@staticmethod
	def __resolve_target(target: Path) -> tuple[Path | None, str]:
		from Df.Core.lib.git import df_git_root
		repo_root = df_git_root(target)
		if None is not repo_root and target.is_relative_to(repo_root):
			r = (repo_root, target.relative_to(repo_root).as_posix())
		else:
			# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
			norm = target.as_posix()
			low = norm.lower()
			s_idx = low.rfind('/scripts/')
			if -1 != s_idx:
				rel = f'scripts/{norm[s_idx + 9:]}'
			else:
				best = max(((low.rfind(f'/{pfx}/'), pfx) for pfx in ('apps', 'platforms')), key=lambda x: x[0])
				rel = f'{best[1]}/{norm[best[0] + len(best[1]) + 2:]}' if -1 != best[0] else target.name
			r = (None, rel)
		return r
