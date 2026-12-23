# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class CdpBypassGate:
	NAME = 'CDP-BYPASS-GATE'
	PRIORITY = 80
	TOOLS = frozenset({'run_command', 'read_file', 'write_file', 'edit_file'})
	__CDP_CONTENT_HINTS = ('127.0.0.1', 'localhost', '[::1]', '/json/', '/devtools/', 'devtools' + 'activeport', 'chrome-remote-interface', 'chrome-devtools-mcp')
	__PROFILE_STORAGE_SUFFIXES = ('/local state', '/cookies', '/login data', '/web data')
	__SENSITIVE_READ_SUFFIXES = ('/devtools' + 'activeport', *__PROFILE_STORAGE_SUFFIXES)
	# @used-by :meth:`CdpBypassGate.check()`
	@staticmethod
	def __check_read_perimeter(raw_p: str) -> str | None:
		r = None
		norm_p = raw_p.replace('\\', '/').casefold() if raw_p else ''
		if norm_p and norm_p.endswith(CdpBypassGate.__SENSITIVE_READ_SUFFIXES) and (not CdpBypassGate.is_inside_harness_code(raw_p)):
			from agent_tools.shell_audit import protected_browser_perimeter
			perim = protected_browser_perimeter()
			ap_suffix = '/devtools' + 'activeport'
			if norm_p.endswith(ap_suffix) or norm_p in perim['active_port_files']:
				r = 'EXEC-1 / EXEC-3 / M-4: Direct read_file of DevTools' + 'ActivePort is prohibited; use harness.py or df_text.py GuardedCDP.'
			elif any((pdir and (norm_p == pdir or norm_p.startswith(pdir + '/')) and norm_p.endswith(CdpBypassGate.__PROFILE_STORAGE_SUFFIXES) for pdir in perim['profile_dirs'])):
				r = 'EXEC-3 / EXEC-6 / M-4: Direct read_file of protected Chrome profile storage/state is prohibited.'
		return r
	# 2026-12-14 "Add BrowserShortcutAudit Specification to CdpBypassGate to block unsafe Windows shortcut mutations": https://github.com/dmitry-ai/harness/issues/737
	# @used-by :meth:`CdpBypassGate.check()`
	@staticmethod
	def __check_run_command(cmd: str) -> str | None:
		from Df.Harness.Git.ShellInspector import ShellInspector
		from agent_tools.shell_audit import prohibited_cdp_bypass_commands
		bad_cdp = prohibited_cdp_bypass_commands(cmd)
		if bad_cdp:
			r: str | None = 'EXEC-1 / EXEC-3 / M-4: Direct loopback CDP / browser profile access bypassing harness.py or df_text.py GuardedCDP is prohibited: ' + '; '.join(bad_cdp)
		else:
			bad_lnk = ShellInspector().prohibited_shortcut_mutation_commands(cmd)
			r = 'EXEC-3 / MAX_PATH: Unsafe Windows Chrome .lnk shortcut mutation blocked: ' + '; '.join(bad_lnk) if bad_lnk else None
		return r
	# @used-by :meth:`CdpBypassGate.check()`
	@staticmethod
	def __check_write_content(raw_p: str, content: object) -> str | None:
		r = None
		if raw_p and isinstance(content, str) and content:
			low = content.lower()
			if any((h in low for h in CdpBypassGate.__CDP_CONTENT_HINTS)):
				from agent_tools.shell_audit import has_cdp_protocol_target, is_code_file
				if is_code_file(raw_p) and has_cdp_protocol_target(content) and (not CdpBypassGate.is_inside_sanctioned_code(raw_p)):
					r = 'EXEC-1 / EXEC-3 / M-4: Writing external scripts that directly access loopback CDP endpoints outside sanctioned Harness code is prohibited; use harness.py or df_text.py.'
		return r
	# @used-by :func:`agent_tools.gates.cdp_bypass._is_inside_harness_code()`
	# @used-by :meth:`CdpBypassGate.__check_read_perimeter()`
	# @used-by :meth:`CdpBypassGate.is_inside_sanctioned_code()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.BrowserProfileAccessCheck.BrowserProfileAccessCheck.__is_secondary_profile_file()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CdpActivePortCheck.CdpActivePortCheck.__is_active_port_path()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CdpCookieStorageCheck.CdpCookieStorageCheck.__is_protected_storage()`
	@staticmethod
	def is_inside_harness_code(raw_path: str) -> bool:
		r = False
		if raw_path:
			from agent_tools.git_gate import GitRepoGate
			from agent_tools.runtime import PRIMARY
			try:
				resolved = Path(raw_path).resolve()
				prim = PRIMARY.resolve()
				if resolved.is_relative_to(prim):
					r = True
				else:
					for anc in (resolved, *resolved.parents):
						if (anc / '.git').exists():
							r = GitRepoGate(anc).main_repo() == prim
							break
			except OSError:
				r = False
		return r
	# @used-by :func:`agent_tools.gates.cdp_bypass._is_inside_sanctioned_code()`
	# @used-by :meth:`CdpBypassGate.__check_write_content()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.CdpLoopbackScriptCheck.CdpLoopbackScriptCheck.__check_write()`
	@staticmethod
	def is_inside_sanctioned_code(raw_path: str) -> bool:
		r = CdpBypassGate.is_inside_harness_code(raw_path)
		if (not r) and raw_path:
			from agent_tools.runtime import sanctioned_addon_code_roots
			try:
				resolved = Path(raw_path).resolve()
				r = any((resolved.is_relative_to(root) for root in sanctioned_addon_code_roots()))
			except OSError:
				r = False
		return r
	# @used-by :func:`agent_tools.gates.cdp_bypass.check()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_01_blocks_load_extension_and_disable_switch_in_shortcut_save()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_02_blocks_user_agent_flag_and_max_path_target_overflow()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_03_allows_readonly_shortcut_inspection_and_short_clean_repair()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if 'run_command' == name:
			r = CdpBypassGate.__check_run_command(args.get('CommandLine') or '')
		elif 'read_file' == name:
			r = CdpBypassGate.__check_read_perimeter((args.get('Path') or '').strip())
		elif name in ('write_file', 'edit_file'):
			raw_p = (args.get('Path') or '').strip()
			content = args.get('Content') if 'write_file' == name else args.get('Replacement')
			r = CdpBypassGate.__check_write_content(raw_p, content)
		return r
