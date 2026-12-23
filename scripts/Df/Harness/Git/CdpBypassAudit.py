# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Git.ShellSegmenter import ShellSegmenter
from Df.Harness.lib.shell import dfh_protected_browser_perimeter
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class CdpBypassAudit:
	__CDP_JSON_SUBS = ('list', 'version', 'new', 'activate', 'close', 'protocol')
	__LOOPBACK_HOSTS = ('127.0.0.1', 'localhost', '[::1]')
	__MCP_CDP_FLAGS = ('--browser-url', '--browserurl', '--autoconnect')
	__NET_CLIENTS = frozenset({'curl', 'get-nettcpconnection', 'httpx', 'invoke-restmethod', 'invoke-webrequest', 'irm', 'iwr', 'netstat', 'requests', 'tcpclient', 'urllib', 'urlopen', 'websocket', 'websockets', 'wget'})
	__PROFILE_ASSETS = ('devtoolsactiveport', 'local state', '/cookies', '/login data', '/web data')
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.prohibited_cdp_bypass_commands()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_shell_audit_single_class_modules_and_facade()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def __init__(self, text: str, *, config=None) -> None:
		self.__text = text
		self.__config = config
	# @used-by :meth:`CdpBypassAudit.__has_net_client()`
	# @used-by :meth:`CdpBypassAudit.has_cdp_protocol_target()`
	@staticmethod
	def __contains_word(low: str, needle: str) -> bool:
		r, pos = (False, 0)
		while -1 != (idx := low.find(needle, pos)):
			end = idx + len(needle)
			ok_l = 0 == idx or (not (low[idx - 1].isalnum() or '_' == low[idx - 1]))
			ok_r = end == len(low) or (not (low[end].isalnum() or '_' == low[end]))
			if ok_l and ok_r:
				r = True
				break
			pos = idx + 1
		return r
	# @used-by :meth:`CdpBypassAudit.has_cdp_protocol_target()`
	@staticmethod
	def __has_loopback_cdp_url(low: str) -> bool:
		r = False
		for host in CdpBypassAudit.__LOOPBACK_HOSTS:
			pos = 0
			while -1 != (idx := low.find(host, pos)):
				j = idx + len(host)
				if j < len(low) and ':' == low[j]:
					j += 1
					while j < len(low) and low[j].isdigit():
						j += 1
				tail = low[j:]
				if any((tail.startswith(p) and (len(tail) == len(p) or tail[len(p)] in '/?"\' \t\r\n)') for p in ('/json', '/devtools/page', '/devtools/browser'))):
					r = True
					break
				pos = idx + 1
			if r:
				break
		return r
	# @used-by :meth:`CdpBypassAudit.__matches_bypass()`
	@staticmethod
	def __has_net_client(seg: str) -> bool:
		low = seg.lower()
		return any((CdpBypassAudit.__contains_word(low, tok) for tok in CdpBypassAudit.__NET_CLIENTS))
	# @used-by :meth:`CdpBypassAudit.__matches_bypass()`
	@staticmethod
	def __has_protected_port(seg_low: str, ports: list[int] | tuple[int, ...]) -> bool:
		r = False
		for port in ports:
			ps = str(port)
			for host in CdpBypassAudit.__LOOPBACK_HOSTS:
				needle = f'{host}:{ps}'
				pos = 0
				while -1 != (idx := seg_low.find(needle, pos)):
					end = idx + len(needle)
					if end == len(seg_low) or (not seg_low[end].isdigit()):
						r = True
						break
					pos = idx + 1
				if r:
					break
			if r:
				break
		return r
	# @used-by :meth:`CdpBypassAudit.__is_sanctioned()`
	@staticmethod
	def __is_inline_exec(seg: str) -> bool:
		r = False
		for inv in CommandParser.parse_all(seg):
			if (inv.is_python and 'inline_code' == inv.python_target_kind) or ('node' == inv.executable and any((a in ('-e', '--eval') for a in inv.args))):
				r = True
				break
		return r
	# @used-by :meth:`CdpBypassAudit.__is_sanctioned()`
	def __is_sanctioned_addon(self, seg_norm: str) -> bool:
		try:
			from agent_tools.runtime import sanctioned_addon_code_roots
			roots = sanctioned_addon_code_roots(self.__config)
		except Exception:
			roots = []
		r = False
		for root in roots:
			r_norm = root.as_posix().rstrip('/').casefold()
			if r_norm and (f'{r_norm}/' in seg_norm or seg_norm.endswith(r_norm)):
				r = True
				break
		return r
	# @used-by :meth:`CdpBypassAudit.detect()`
	def __is_sanctioned(self, seg: str, seg_norm: str) -> bool:
		return (not CdpBypassAudit.__is_inline_exec(seg)) and (CommandParser.is_sanctioned_runner(seg) or self.__is_sanctioned_addon(seg_norm))
	# @used-by :meth:`CdpBypassAudit.detect()`
	@staticmethod
	def __matches_bypass(seg: str, seg_norm: str, perim: dict) -> bool:
		if CdpBypassAudit.has_cdp_protocol_target(seg):
			r = True
		elif perim['ports'] and CdpBypassAudit.__has_protected_port(seg.lower(), perim['ports']) and CdpBypassAudit.__has_net_client(seg):
			r = True
		elif any((apf and apf in seg_norm for apf in perim['active_port_files'])):
			r = True
		else:
			r = any((pdir and pdir in seg_norm and any((a in seg_norm for a in CdpBypassAudit.__PROFILE_ASSETS)) for pdir in perim['profile_dirs']))
		return r
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.prohibited_cdp_bypass_commands()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_shell_audit_single_class_modules_and_facade()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def detect(self) -> list[str]:
		r: list[str] = []
		if isinstance(self.__text, str) and self.__text.strip():
			perim = dfh_protected_browser_perimeter(self.__config)
			for seg in ShellSegmenter(self.__text).split():
				seg_norm = seg.replace('\\\\', '/').replace('\\', '/').casefold()
				if (not self.__is_sanctioned(seg, seg_norm)) and CdpBypassAudit.__matches_bypass(seg, seg_norm, perim):
					snippet = ' '.join(seg.strip().split())[:240]
					if snippet not in r:
						r.append(snippet)
		return r
	# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_config_json()`
	# @used-by :func:`agent_tools.shell_audit.has_cdp_protocol_target()`
	# @used-by :meth:`CdpBypassAudit.__matches_bypass()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CdpLoopbackScriptCheck.CdpLoopbackScriptCheck.__check_subagent()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.__prompt_uses_loopback_cdp()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	@staticmethod
	def has_cdp_protocol_target(text: str) -> bool:
		low = str(text or '').lower()
		r = False
		if low:
			has_sub = any((CdpBypassAudit.__contains_word(low, f'/json/{s}') for s in CdpBypassAudit.__CDP_JSON_SUBS)) or '/devtools/page/' in low or '/devtools/browser/' in low
			has_kw = CdpBypassAudit.__contains_word(low, 'devtoolsactiveport') or CdpBypassAudit.__contains_word(low, 'chrome-remote-interface')
			has_mcp = any(('chrome-devtools-mcp' in ln and any((fl in ln for fl in CdpBypassAudit.__MCP_CDP_FLAGS)) for ln in low.splitlines()))
			r = has_sub or has_kw or has_mcp or CdpBypassAudit.__has_loopback_cdp_url(low)
		return r
