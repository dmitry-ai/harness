# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import posixpath
class BrowserMcpConfigCheck:
	ASPECT_ID = 'browser.mcp_config_autoconnect'
	RULE_REF = 'EXEC-3'
	__AUTO_CONN_FLAGS = ('--auto' + 'connect', '--browser' + '-url', '--browser' + 'url')
	__DENY_MSG = 'EXEC-3 / M-5: Configuring chrome-devtools-mcp with --auto' + 'Connect or --browser' + '-url against the user Chrome session is prohibited; bind it to chrome-headless-shell with --headless and --isolated.'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__cdp_browser_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		name = str(ctx.target.tool_name or '')
		if Stage.PRE_TOOL == ctx.stage and name in ('write_file', 'edit_file'):
			raw_p = str(ctx.target.path or ctx.tool_args.get('Path') or '').strip()
			norm_p = posixpath.normpath(raw_p.replace('\\', '/')).lower() if raw_p else ''
			content = ctx.tool_args.get('Content') if 'write_file' == name else ctx.tool_args.get('Replacement')
			if ('mcp_config.json' == norm_p or norm_p.endswith('/mcp_config.json')) and isinstance(content, str):
				low = content.lower()
				if 'chrome-devtools' in low and any((flag in low for flag in self.__AUTO_CONN_FLAGS)):
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=self.__DENY_MSG),)
		return r