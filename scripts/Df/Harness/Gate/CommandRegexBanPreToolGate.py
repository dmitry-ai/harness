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
	# @used-by :meth:`CommandRegexBanPreToolGate.check()`
	@staticmethod
	def __resolve_rel(target: Path) -> str:
		norm = target.as_posix()
		idx = norm.lower().rfind('/scripts/')
		return norm[idx + 1:] if -1 != idx else target.name
	# @used-by :func:`agent_tools.gates.command_regex_ban.check()`
	# @used-by tests/21–40/22.py::T22::t6
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		raw_p = str((args or {}).get('Path') or '').strip()
		if name in CommandRegexBanPreToolGate.TOOLS and raw_p:
			cwd_raw = str((payload or {}).get('cwd') or '').strip()
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			rel = CommandRegexBanPreToolGate.__resolve_rel(target)
			if CommandRegexBanSpecification.is_target(rel):
				_, new_text, _, _ = _compute_edited_content(name, args or {}, target)
				if None is not new_text:
					errs = CommandRegexBanSpecification.evaluate_source(new_text, rel_path=rel)
					if errs:
						r = '; '.join(errs[:3])
		return r
