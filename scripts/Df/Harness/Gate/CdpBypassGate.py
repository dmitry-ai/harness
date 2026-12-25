# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class CdpBypassGate:
	NAME = 'CDP-BYPASS-GATE'
	PRIORITY = 80
	TOOLS = frozenset({'run_command', 'read_file', 'write_file', 'edit_file'})
	__CMD_HINTS = ('127.0.0.1', 'localhost', '[::1]', '/json', '/devtools/', 'devtools' + 'activeport', 'chrome-remote-interface', 'chrome-devtools-mcp', 'local state', 'cookies', 'login data', 'web data', '.lnk', 'createshortcut', 'setarguments(')
	__PATH_HINTS = ('devtools' + 'activeport', 'local state', 'cookies', 'login data', 'web data', 'profile')
	__PATH_KEYS = ('AbsolutePath', 'Path', 'TargetFile', 'path')
	__WRITE_HINTS = ('127.0.0.1', 'localhost', '[::1]', '/json/', '/devtools/', 'devtools' + 'activeport', 'chrome-remote-interface', 'chrome-devtools-mcp')
	# 2026-12-23 "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine": https://github.com/dmitry-ai/harness/issues/871
	# @used-by :meth:`CdpBypassGate.__may_trigger()`
	@classmethod
	def __extract_path_blob(cls, args: dict, payload: dict | None) -> str:
		raw = next((str(args[k]) for k in cls.__PATH_KEYS if args.get(k)), '')
		cwd = str(payload.get('cwd') or '') if isinstance(payload, dict) else ''
		return f'{cwd}/{raw}'.lower() if cwd else raw.lower()
	# 2026-12-23 "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine": https://github.com/dmitry-ai/harness/issues/871
	# @used-by :meth:`CdpBypassGate.__may_trigger()`
	@staticmethod
	def __has_hint(text: str, hints: tuple[str, ...]) -> bool:
		return bool(text) and any((h in text for h in hints))
	# 2026-12-23 "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine": https://github.com/dmitry-ai/harness/issues/871
	# @used-by :meth:`CdpBypassGate.check()`
	@classmethod
	def __may_trigger(cls, name: str, args: dict, payload: dict | None) -> bool:
		r = False
		if 'run_command' == name:
			r = cls.__has_hint(str(args.get('CommandLine') or args.get('command') or '').lower(), cls.__CMD_HINTS)
		elif name in ('edit_file', 'read_file', 'write_file'):
			r = cls.__has_hint(cls.__extract_path_blob(args, payload), cls.__PATH_HINTS)
			if (not r) and name in ('edit_file', 'write_file'):
				raw_c = args.get('Content') if 'write_file' == name else args.get('Replacement')
				r = cls.__has_hint(str(raw_c or '').lower(), cls.__WRITE_HINTS)
		return r
	# 2026-12-23 "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine": https://github.com/dmitry-ai/harness/issues/871
	# @used-by :func:`agent_tools.gates.cdp_bypass.check()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_01_blocks_load_extension_and_disable_switch_in_shortcut_save()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_02_blocks_user_agent_flag_and_max_path_target_overflow()`
	# @used-by :meth:`test_browser_shortcut_audit.BrowserShortcutAuditTests.test_03_allows_readonly_shortcut_inspection_and_short_clean_repair()`
	# @used-by :meth:`test_cdp_browser_gate_switch.CdpBrowserGateSwitchTests.test_01_cdp_bypass_gate_honors_secondary_profile_and_lnk_grants_while_blocking_hard_invariants()`
	# @used-by :meth:`test_cdp_browser_gate_switch.CdpBrowserGateSwitchTests.test_04_prefilters_handle_cwd_alternate_keys_and_skip_non_browser_mcp_imports()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		safe_args = args if isinstance(args, dict) else {}
		if name in CdpBypassGate.TOOLS and CdpBypassGate.__may_trigger(name, safe_args, payload):
			from Df.Harness.Aspect.AspectCatalog import AspectCatalog
			from Df.Harness.Aspect.GateEngine import GateEngine
			from Df.Harness.Aspect.Stage import Stage
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			eff_payload = {**(payload if isinstance(payload, dict) else {}), 'toolCall': {'args': safe_args, 'name': name}}
			tgt, ctx = StageAdapter.for_pre_tool(eff_payload)
			pol = StageAdapter.resolve_policy_for_pre_tool(payload, target_path=tgt.path)
			viols = GateEngine(AspectCatalog.sub_registry(AspectCatalog.CDP_ASPECT_IDS)).evaluate(Stage.PRE_TOOL, tgt, ctx, pol)['violations']
			r = viols[0].message if viols else None
		return r
	# @used-by :func:`agent_tools.gates.cdp_bypass._is_inside_harness_code()`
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
