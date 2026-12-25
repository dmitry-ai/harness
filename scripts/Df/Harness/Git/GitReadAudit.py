# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Codec.ShellArgCodec import ShellArgCodec
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Git.GitGlobalOptsScanner import GitGlobalOptsScanner
from Df.Harness.Git.GitSegmentExtractor import GitSegmentExtractor
import re
_ARGV_LIST_RE = re.compile(r'[\[\(]\s*([\'"](?:[^\'"]*?[\\/])?git(?:\.exe)?[\'"](?:\s*,\s*[^\]\)]+)+)[\]\)]')
_BRAIN_SCRATCH_RE = re.compile(r'[\\/]\.gemini[\\/]antigravity[\\/]brain[\\/][^\\/]+[\\/]scratch[\\/]', re.I)
_EXEC_CMD_RE = re.compile(r'\bcmd\s*:\s*("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`)')
_LIT_RE = re.compile(r'[\'"]([^\'"]*)[\'"]')
READ_SUBCOMMANDS = ('status', 'diff', 'log', 'rev-parse', 'show', 'ls-files')
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class GitReadAudit:
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.unflagged_git_read_commands()`
	def __init__(self, text: str) -> None:
		self.__text = text
	# @used-by :meth:`GitReadAudit.__scan_shell_candidates()`
	@staticmethod
	def __has_opt_locks_env(candidate: str) -> bool:
		return '0' == CommandParser.extract_local_bindings(candidate)['env'].get('GIT_OPTIONAL_LOCKS') or any((('GIT_OPTIONAL_LOCKS', '0') in inv.env_overrides for inv in CommandParser.parse_all(candidate)))
	# @used-by :meth:`GitReadAudit.__scan_argv_lists()`
	# @used-by :meth:`GitReadAudit.__scan_shell_candidates()`
	@staticmethod
	def __is_unflagged_read(tokens: list[str]) -> bool:
		sub_idx, has_flag, _ = GitGlobalOptsScanner(tokens).scan()
		subcommand = tokens[sub_idx] if None is not sub_idx else None
		return subcommand in READ_SUBCOMMANDS and (not has_flag)
	# @used-by :meth:`GitReadAudit.detect()`
	def __scan_argv_lists(self, out: list[str]) -> None:
		for match in _ARGV_LIST_RE.finditer(self.__text):
			raw_items = [part.strip() for part in match.group(1).split(',')]
			parsed = [lit.group(1) if (lit := _LIT_RE.fullmatch(item)) else '<expr>' for item in raw_items[1:]]
			if self.__is_unflagged_read(parsed):
				snippet = ' '.join(match.group(0).split())
				if snippet not in out:
					out.append(snippet)
	# @used-by :meth:`GitReadAudit.detect()`
	def __scan_shell_candidates(self, out: list[str]) -> None:
		# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
		exec_cmds = [ShellArgCodec.unquote_literal(cm.group(1)) for cm in _EXEC_CMD_RE.finditer(self.__text)] if 'exec_command' in self.__text else []
		for candidate in exec_cmds or [self.__text]:
			if not GitReadAudit.__has_opt_locks_env(candidate):
				for segment, tokens in GitSegmentExtractor(candidate).extract():
					if self.__is_unflagged_read(tokens):
						normalized = ' '.join(segment.strip().split())
						if normalized not in out:
							out.append(normalized)
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.unflagged_git_read_commands()`
	def detect(self) -> list[str]:
		r: list[str] = []
		if isinstance(self.__text, str) and 'git' in self.__text and (not _BRAIN_SCRATCH_RE.search(self.__text)):
			self.__scan_argv_lists(r)
			self.__scan_shell_candidates(r)
		return r
