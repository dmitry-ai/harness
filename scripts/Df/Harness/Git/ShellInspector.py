# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Git.BrowserShortcutAudit import BrowserShortcutAudit
from Df.Harness.Git.CdpBypassAudit import CdpBypassAudit
from Df.Harness.Git.CommitArgsParser import CommitArgsParser
from Df.Harness.Git.GitGlobalOptsScanner import GitGlobalOptsScanner
from Df.Harness.Git.GitReadAudit import GitReadAudit
from Df.Harness.Git.GitWriteAudit import GitWriteAudit
from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ShellInspector:
	__HTTP_CODE_HINTS = ('httpx.client', 'httpx.get', 'httpx.post', 'invoke-restmethod', 'invoke-webrequest', 'requests.get', 'requests.head', 'requests.post', 'requests.request', 'requests.session', 'urllib.request', 'urlopen(')
	__HTTP_EXES = frozenset({'curl', 'invoke-restmethod', 'invoke-webrequest', 'irm', 'iwr', 'wget'})
	__LOCAL_HOSTS = frozenset({'127.0.0.1', '[::1]', 'localhost'})
	# 2026-12-31
	# "Emit deferred advisories for remote backup and external HTTP shell probes":
	# https://github.com/dmitry-ai/harness/issues/1570
	# @used-by :meth:`Df.Harness.Gate.ServerHygieneGate.ServerHygieneGate.__check_shell()`
	# @used-by :meth:`ShellInspector.unpersisted_http_fetch_commands()`
	# @used-by tests/221–240/232.py::T232::t1
	def adhoc_external_http_commands(self, text: str) -> list[str]:
		r: list[str] = []
		if isinstance(text, str) and text.strip() and (not any((CommandParser.is_sanctioned_runner(c) for c in ShellInspector.__candidate_cmds(text)))) and ShellInspector.__has_external_url(text) and ShellInspector.__has_adhoc_http_client(text):
			r.append(' '.join(text.strip().split())[:240])
		return r
	# @used-by :func:`agent_tools.shell_audit.classify_git_argv()`
	def classify_git_argv(self, argv: list[str] | tuple[str, ...]) -> tuple[str | None, bool]:
		tokens = list(argv)
		sub_idx, has_flag, _ = self.scan_git_global_opts(tokens)
		return (tokens[sub_idx] if None is not sub_idx else None, has_flag)
	# @used-by :func:`agent_tools.shell_audit.extract_issue_actions_from_outputs()`
	def extract_issue_actions(self, outputs: list[str] | tuple[str, ...]) -> list[dict]:
		return IssueActionExtractor(outputs).extract()
	# @used-by :func:`agent_tools.shell_audit._parse_commit_subcommand_args()`
	def parse_commit_subcommand_args(self, argv: list[str] | tuple[str, ...]) -> tuple[list[str], str | None, str | None, bool, bool, list[str]]:
		return CommitArgsParser(argv).parse()
	# @used-by :func:`agent_tools.shell_audit.prohibited_cdp_bypass_commands()`
	# @used-by :meth:`ShellInspector.unpersisted_http_fetch_commands()`
	def prohibited_cdp_bypass_commands(self, text: str, *, config=None) -> list[str]:
		return CdpBypassAudit(text, config=config).detect()
	# @used-by :func:`agent_tools.shell_audit.prohibited_git_write_commands()`
	def prohibited_git_write_commands(self, text: str) -> list[str]:
		return GitWriteAudit(text).detect()
	# 2026-12-14 "Add BrowserShortcutAudit Specification to CdpBypassGate to block unsafe Windows shortcut mutations": https://github.com/dmitry-ai/harness/issues/737
	# @used-by :meth:`Df.Harness.Aspect.Checks.CdpWindowsLnkCheck.CdpWindowsLnkCheck.evaluate()`
	def prohibited_shortcut_mutation_commands(self, text: str) -> list[str]:
		return BrowserShortcutAudit(text).detect()
	# @used-by :func:`agent_tools.shell_audit._scan_git_global_opts()`
	# @used-by :meth:`ShellInspector.classify_git_argv()`
	def scan_git_global_opts(self, argv: list[str] | tuple[str, ...], *, base_dir: Path | None=None) -> tuple[int | None, bool, Path | None]:
		return GitGlobalOptsScanner(argv, base_dir=base_dir).scan()
	# @used-by :func:`agent_tools.shell_audit.unflagged_git_read_commands()`
	def unflagged_git_read_commands(self, text: str) -> list[str]:
		return GitReadAudit(text).detect()
	# @used-by :func:`agent_tools.shell_audit.unpersisted_http_fetch_commands()`
	# @used-by tests/221–240/232.py::T232::t1
	def unpersisted_http_fetch_commands(self, text: str) -> list[str]:
		r = list(self.prohibited_cdp_bypass_commands(text))
		# 2026-12-31
		# "Emit deferred advisories for remote backup and external HTTP shell probes":
		# https://github.com/dmitry-ai/harness/issues/1570
		for snippet in self.adhoc_external_http_commands(text):
			if snippet not in r:
				r.append(snippet)
		return r
	# @used-by :meth:`ShellInspector.__has_adhoc_http_client()`
	# @used-by :meth:`ShellInspector.adhoc_external_http_commands()`
	@staticmethod
	def __candidate_cmds(text: str) -> list[str]:
		cands = [text]
		if 'exec_command' in text:
			pos = 0
			while pos < len(text):
				q_idx = min((i for i in (text.find('"', pos), text.find("'", pos), text.find('`', pos)) if -1 != i), default=-1)
				if -1 == q_idx:
					break
				end = text.find(text[q_idx], q_idx + 1)
				if -1 == end:
					break
				cands.append(text[q_idx + 1:end])
				pos = end + 1
		return cands
	# @used-by :meth:`ShellInspector.adhoc_external_http_commands()`
	@staticmethod
	def __has_adhoc_http_client(text: str) -> bool:
		r = False
		for cand in ShellInspector.__candidate_cmds(text):
			for inv in CommandParser.parse_all(cand):
				if inv.executable in ShellInspector.__HTTP_EXES and (bool(inv.args) or inv.executable.startswith('invoke-')):
					r = True
					break
				if inv.is_python and 'inline_code' == inv.python_target_kind and any((h in inv.python_target.lower() for h in ShellInspector.__HTTP_CODE_HINTS)):
					r = True
					break
			if r:
				break
		if not r:
			low = text.lower()
			r = any((h in low for h in ShellInspector.__HTTP_CODE_HINTS))
		return r
	# @used-by :meth:`ShellInspector.adhoc_external_http_commands()`
	@staticmethod
	def __has_external_url(text: str) -> bool:
		low, pos, r = (text.lower(), 0, False)
		while not r:
			idx = min((p for p in (low.find('http://', pos), low.find('https://', pos)) if -1 != p), default=-1)
			if -1 == idx:
				break
			start = idx + (8 if low.startswith('https://', idx) else 7)
			end = start
			while end < len(low) and (low[end].isalnum() or low[end] in ('.', '-', '[', ']', ':')):
				end += 1
			host = low[start:end].split(':', 1)[0] if '[' != low[start:start + 1] else low[start:end].split(']', 1)[0] + ']'
			if host and host not in ShellInspector.__LOCAL_HOSTS:
				r = True
			pos = max(end, start + 1)
		return r
