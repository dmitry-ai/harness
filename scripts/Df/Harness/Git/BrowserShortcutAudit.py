# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Add BrowserShortcutAudit Specification to CdpBypassGate to block unsafe Windows shortcut mutations": https://github.com/dmitry-ai/harness/issues/737
from __future__ import annotations
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Git.ShellSegmenter import ShellSegmenter
class BrowserShortcutAudit:
	__CHROME_DEFAULT_TARGET_LEN = 67
	__CHROME_HINTS = ('--disable-features', '--profile-directory', '--remote-debugging-port', '--user-data-dir', 'chrome.exe', 'google/chrome', 'google\\chrome')
	__FORBIDDEN_FLAGS = ('--load-extension', '--user-agent', 'disableloadextensioncommandlineswitch')
	__MAX_EDITABLE_TARGET_LEN = 259
	__MUTATION_MARKERS = ('.save(', 'ishelllink', 'setarguments(')
	__SHORTCUT_MARKERS = ('.lnk', 'createshortcut')
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.prohibited_shortcut_mutation_commands()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_01_blocks_load_extension_and_disable_switch_in_shortcut_save()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_02_blocks_user_agent_flag_and_max_path_target_overflow()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_03_allows_readonly_shortcut_inspection_and_short_clean_repair()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_04_handles_explicit_target_path_and_non_shortcut_commands()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_05_catches_multi_assignment_append_setarguments_and_exempts_sanctioned_runner()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_06_blocks_chained_sanctioned_runner_bypass_and_counts_powershell_backslashes()`
	def __init__(self, text: str) -> None:
		self.__text = text if isinstance(text, str) else ''
	# @used-by :meth:`BrowserShortcutAudit.__max_args_len()`
	# @used-by :meth:`BrowserShortcutAudit.__target_prefix_len()`
	@staticmethod
	def __extract_assigned_literals(text: str, prop: str) -> list[tuple[bool, str]]:
		low, pos, out = (text.lower(), 0, [])
		while -1 != (idx := low.find(prop, pos)):
			j = BrowserShortcutAudit.__skip_ws(text, idx + len(prop))
			is_append = '+=' == text[j:j + 2]
			if is_append or (j < len(text) and '=' == text[j]):
				j = BrowserShortcutAudit.__skip_ws(text, j + (2 if is_append else 1))
				if j < len(text) and text[j] in ('"', "'"):
					lit, end_i = BrowserShortcutAudit.__read_quoted(text, j)
					out.append((is_append, lit))
					pos = end_i
					continue
			pos = idx + len(prop)
		return out
	# @used-by :meth:`BrowserShortcutAudit.__max_args_len()`
	@staticmethod
	def __extract_call_literals(text: str, needle: str) -> list[str]:
		low, pos, out = (text.lower(), 0, [])
		while -1 != (idx := low.find(needle, pos)):
			j = BrowserShortcutAudit.__skip_ws(text, idx + len(needle))
			if j < len(text) and text[j] in ('"', "'"):
				lit, end_i = BrowserShortcutAudit.__read_quoted(text, j)
				out.append(lit)
				pos = end_i
			else:
				pos = idx + len(needle)
		return out
	# @used-by :meth:`BrowserShortcutAudit.__read_quoted()`
	@staticmethod
	def __is_double_quote_escape(text: str, idx: int) -> bool:
		ch = text[idx]
		return idx + 1 < len(text) and ('`' == ch or ('\\' == ch and text[idx + 1] in ('"', '\\')))
	# @used-by :meth:`BrowserShortcutAudit.detect()`
	@staticmethod
	def __is_mutating_shortcut(low: str) -> bool:
		return 'setarguments(' in low or (any((m in low for m in BrowserShortcutAudit.__SHORTCUT_MARKERS)) and any((m in low for m in BrowserShortcutAudit.__MUTATION_MARKERS)))
	# @used-by :meth:`BrowserShortcutAudit.detect()`
	@staticmethod
	def __max_args_len(text: str) -> int:
		cur, best = (0, 0)
		for is_append, lit in BrowserShortcutAudit.__extract_assigned_literals(text, '.arguments'):
			cur = cur + len(lit) if is_append else len(lit)
			best = max(best, cur)
		for lit in BrowserShortcutAudit.__extract_call_literals(text, 'setarguments('):
			best = max(best, len(lit))
		return best
	# @used-by :meth:`BrowserShortcutAudit.__extract_assigned_literals()`
	# @used-by :meth:`BrowserShortcutAudit.__extract_call_literals()`
	@staticmethod
	def __read_quoted(text: str, start: int) -> tuple[str, int]:
		q, i, out = (text[start], start + 1, [])
		while i < len(text):
			ch = text[i]
			if '"' == q and BrowserShortcutAudit.__is_double_quote_escape(text, i):
				out.append(text[i + 1])
				i += 2
			elif "'" == q and "'" == ch and i + 1 < len(text) and "'" == text[i + 1]:
				out.append("'")
				i += 2
			elif ch == q:
				i += 1
				break
			else:
				out.append(ch)
				i += 1
		return (''.join(out), i)
	# @used-by :meth:`BrowserShortcutAudit.__extract_assigned_literals()`
	# @used-by :meth:`BrowserShortcutAudit.__extract_call_literals()`
	@staticmethod
	def __skip_ws(text: str, pos: int) -> int:
		while pos < len(text) and text[pos] in ' \t':
			pos += 1
		return pos
	# @used-by :meth:`BrowserShortcutAudit.detect()`
	@staticmethod
	def __target_prefix_len(text: str, low: str) -> int:
		tgts = [lit for _, lit in BrowserShortcutAudit.__extract_assigned_literals(text, '.targetpath')]
		if tgts:
			r = max((len(t) + 2 for t in tgts))
		else:
			r = BrowserShortcutAudit.__CHROME_DEFAULT_TARGET_LEN if any((h in low for h in BrowserShortcutAudit.__CHROME_HINTS)) else 0
		return r
	# @used-by :meth:`BrowserShortcutAudit.detect()`
	@staticmethod
	def __unsanctioned_text(text: str) -> str:
		return '\n'.join((seg for seg in ShellSegmenter(text).split() if not CommandParser.is_sanctioned_runner(seg)))
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.prohibited_shortcut_mutation_commands()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_01_blocks_load_extension_and_disable_switch_in_shortcut_save()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_02_blocks_user_agent_flag_and_max_path_target_overflow()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_03_allows_readonly_shortcut_inspection_and_short_clean_repair()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_04_handles_explicit_target_path_and_non_shortcut_commands()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_05_catches_multi_assignment_append_setarguments_and_exempts_sanctioned_runner()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_06_blocks_chained_sanctioned_runner_bypass_and_counts_powershell_backslashes()`
	def detect(self) -> list[str]:
		r: list[str] = []
		filtered = BrowserShortcutAudit.__unsanctioned_text(self.__text) if self.__text.strip() else ''
		low = filtered.lower()
		if low.strip() and BrowserShortcutAudit.__is_mutating_shortcut(low):
			for flag in BrowserShortcutAudit.__FORBIDDEN_FLAGS:
				if flag in low:
					r.append(f'prohibited Chrome shortcut flag `{flag}` (use normal chrome://extensions install, never .lnk injection)')
			max_args = BrowserShortcutAudit.__max_args_len(filtered)
			if max_args > 0:
				total = BrowserShortcutAudit.__target_prefix_len(filtered, low) + 1 + max_args
				if total > BrowserShortcutAudit.__MAX_EDITABLE_TARGET_LEN:
					r.append(f'shortcut Target+Arguments length {total} exceeds Windows Explorer MAX_PATH-1 editable limit ({BrowserShortcutAudit.__MAX_EDITABLE_TARGET_LEN})')
		return r