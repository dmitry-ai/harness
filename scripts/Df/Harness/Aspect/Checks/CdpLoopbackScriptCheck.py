# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
class CdpLoopbackScriptCheck:
	ASPECT_ID = 'cdp.loopback_script'
	RULE_REF = 'EXEC-1'
	__CDP_CONTENT_HINTS = ('127.0.0.1', 'localhost', '[::1]', '/json/', '/devtools/', 'devtools' + 'activeport', 'chrome-remote-interface', 'chrome-devtools-mcp')
	__DENY_SUB = 'EXEC-3 / M-5: Instructing browser subagent to attach to loopback CDP endpoints is prohibited.'
	__DENY_WRITE = 'EXEC-1 / EXEC-3 / M-4: Writing external scripts that directly access loopback CDP endpoints outside sanctioned Harness code is prohibited; use harness.py or df_text.py.'
	# @used-by :meth:`CdpLoopbackScriptCheck.evaluate()`
	@staticmethod
	def __check_cmd(cmd: str) -> str | None:
		from agent_tools.shell_audit import prohibited_cdp_bypass_commands
		bad = prohibited_cdp_bypass_commands(cmd)
		return 'EXEC-1 / EXEC-3 / M-4: Direct loopback CDP / browser profile access bypassing harness.py or df_text.py GuardedCDP is prohibited: ' + '; '.join(bad) if bad else None
	# @used-by :meth:`CdpLoopbackScriptCheck.evaluate()`
	@classmethod
	def __check_subagent(cls, args: dict) -> str | None:
		r: str | None = None
		if 'browser' == str(args.get('TypeName') or '').strip().lower():
			from Df.Harness.Git.CdpBypassAudit import CdpBypassAudit
			if CdpBypassAudit.has_cdp_protocol_target(str(args.get('Prompt') or '')):
				r = cls.__DENY_SUB
		return r
	# @used-by :meth:`CdpLoopbackScriptCheck.evaluate()`
	@classmethod
	def __check_write(cls, raw_p: str, content: object) -> str | None:
		r: str | None = None
		if raw_p and isinstance(content, str) and content and any((h in content.lower() for h in cls.__CDP_CONTENT_HINTS)):
			from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
			from agent_tools.shell_audit import has_cdp_protocol_target, is_code_file
			if is_code_file(raw_p) and has_cdp_protocol_target(content) and (not CdpBypassGate.is_inside_sanctioned_code(raw_p)):
				r = cls.__DENY_WRITE
		return r
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__cdp_browser_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		msg: str | None = None
		if Stage.PRE_TOOL == ctx.stage:
			name = str(ctx.target.tool_name or '')
			if 'run_command' == name:
				msg = self.__check_cmd(str(ctx.tool_args.get('CommandLine') or ''))
			elif name in ('write_file', 'edit_file'):
				raw_p = str(ctx.target.path or ctx.tool_args.get('Path') or '').strip()
				content = ctx.tool_args.get('Content') if 'write_file' == name else ctx.tool_args.get('Replacement')
				msg = self.__check_write(raw_p, content)
			elif 'invoke_subagent' == name:
				msg = self.__check_subagent(ctx.tool_args)
		return (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg),) if None is not msg else ()