# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.ShellLexer import ShellLexer
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class ShellSegmenter:
	# @used-by :func:`agent_tools.shell_audit._split_shell_segments()`
	# @used-by :meth:`Df.Harness.Gate.ArchPrepareCommandParser.ArchPrepareCommandParser.parse_prepare_commands()`
	# @used-by :meth:`Df.Harness.Git.BrowserShortcutAudit.BrowserShortcutAudit.__unsanctioned_text()`
	# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.detect()`
	def __init__(self, cmd: str) -> None:
		self.__cmd = cmd
	# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :func:`agent_tools.shell_audit._split_shell_segments()`
	# @used-by :meth:`Df.Harness.Gate.ArchPrepareCommandParser.ArchPrepareCommandParser.parse_prepare_commands()`
	# @used-by :meth:`Df.Harness.Git.BrowserShortcutAudit.BrowserShortcutAudit.__unsanctioned_text()`
	# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.detect()`
	def split(self) -> list[str]:
		return ShellLexer(self.__cmd).split_segments()
