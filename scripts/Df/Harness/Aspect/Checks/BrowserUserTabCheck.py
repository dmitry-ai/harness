# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
class BrowserUserTabCheck:
	ASPECT_ID = 'browser.user_tab_guard'
	RULE_REF = 'EXEC-3'
	__DENY_NAV = 'EXEC-3 / M-5: Calling navigate_page/close_page/select_page without first creating an agent-owned background page via new_page(background=true) in this turn is prohibited; user tabs are strictly read-only.'
	__DENY_NEW = 'EXEC-3 / M-5: Browser MCP new_page must set background=true (or isolatedContext) so user browser windows are never focused or hijacked.'
	__MCP_HINTS = ('browser', 'chrome', 'devtools', 'page', 'playwright')
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__cdp_browser_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		msg: str | None = None
		name = str(ctx.target.tool_name or '')
		if Stage.PRE_TOOL == ctx.stage and name.startswith('mcp_') and any((h in name.lower() for h in self.__MCP_HINTS)):
			if name.endswith('new_page') and True is not ctx.tool_args.get('background') and (not ctx.tool_args.get('isolatedContext')):
				msg = self.__DENY_NEW
			elif name.endswith(('navigate_page', 'close_page', 'select_page')):
				from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate
				if not BrowserMcpGate.turn_has_background_mcp_new_page(ctx.payload or {}):
					msg = self.__DENY_NAV
		return (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg),) if None is not msg else ()