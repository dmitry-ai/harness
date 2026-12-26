# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Gate.BulkSourceReadGate import BulkSourceReadGate
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class BrowserMcpGate:
	NAME = 'M-5-BROWSER-MCP-GATE'
	PRIORITY = 90
	TOOLS = frozenset({'mcp_*', 'invoke_subagent', 'write_file', 'edit_file'})
	__MCP_HINTS = ('browser', 'chrome', 'devtools', 'page', 'playwright')
	__PATH_KEYS = ('AbsolutePath', 'Path', 'TargetFile', 'path')
	__WRITE_HINTS = ('127.0.0.1', 'localhost', '[::1]', '/json/', '/devtools/', 'devtools' + 'activeport', 'chrome-remote-interface', 'chrome-devtools-mcp')
	# 2026-12-23 "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine": https://github.com/dmitry-ai/harness/issues/871
	# @used-by :meth:`BrowserMcpGate.__may_trigger()`
	@classmethod
	def __extract_path_blob(cls, args: dict, payload: dict | None) -> str:
		raw = next((str(args[k]) for k in cls.__PATH_KEYS if args.get(k)), '')
		cwd = str(payload.get('cwd') or '') if isinstance(payload, dict) else ''
		return f'{cwd}/{raw}'.lower() if cwd else raw.lower()
	# 2026-12-23 "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine": https://github.com/dmitry-ai/harness/issues/871
	# @used-by :meth:`BrowserMcpGate.check()`
	@classmethod
	def __may_trigger(cls, name: str, args: dict, payload: dict | None) -> bool:
		if name.startswith('mcp_'):
			low = name.lower()
			r = any((h in low for h in cls.__MCP_HINTS))
		elif 'invoke_subagent' == name:
			r = 'browser' == str(args.get('TypeName') or '').strip().lower()
		elif name in ('edit_file', 'write_file'):
			low_p = cls.__extract_path_blob(args, payload)
			raw_c = args.get('Content') if 'write_file' == name else args.get('Replacement')
			low_c = str(raw_c or '').lower()
			r = 'mcp_config.json' in low_p or (bool(low_c) and any((h in low_c for h in cls.__WRITE_HINTS)))
		else:
			r = False
		return r
	# 2026-12-23 "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine": https://github.com/dmitry-ai/harness/issues/871
	# @used-by :func:`agent_tools.gates.browser_mcp.check()`
	# @used-by tests/21–40/36.py::T36::t14
	# @used-by tests/21–40/36.py::T36::t15
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		safe_args = args if isinstance(args, dict) else {}
		if BrowserMcpGate.__may_trigger(name, safe_args, payload):
			from Df.Harness.Aspect.AspectCatalog import AspectCatalog
			from Df.Harness.Aspect.GateEngine import GateEngine
			from Df.Harness.Aspect.Stage import Stage
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			eff_payload = {**(payload if isinstance(payload, dict) else {}), 'toolCall': {'args': safe_args, 'name': name}}
			# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
			tgt, ctx = StageAdapter.for_pre_tool(eff_payload)
			pol = StageAdapter.resolve_policy_for_pre_tool(eff_payload, target_path=tgt.path or None)
			if not pol.grants_aspect('gate.browser_mcp', tgt.surface):
				viols = GateEngine(AspectCatalog.sub_registry(AspectCatalog.BROWSER_MCP_ASPECT_IDS)).evaluate(Stage.PRE_TOOL, tgt, ctx, pol)['violations']
				r = viols[0].message if viols else None
		return r
	# @used-by :func:`agent_tools.gates.browser_mcp._turn_has_background_mcp_new_page()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.BrowserUserTabCheck.BrowserUserTabCheck.evaluate()`
	@staticmethod
	def turn_has_background_mcp_new_page(payload: dict) -> bool:
		t_raw = (payload or {}).get('transcriptPath') or ''
		r = False
		if t_raw:
			for row in BulkSourceReadGate.recent_segment_rows(Path(t_raw)):
				for call in row.get('tool_calls') or []:
					if isinstance(call, dict):
						cname = str(call.get('name') or '')
						if cname.startswith('mcp_') and cname.endswith('new_page'):
							cargs = BulkSourceReadGate.parse_call_args(call.get('args'))
							if True is cargs.get('background') or bool(cargs.get('isolatedContext')):
								r = True
								break
				if r:
					break
		return r
