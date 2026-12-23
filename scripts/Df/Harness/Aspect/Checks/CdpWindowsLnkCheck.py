# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
class CdpWindowsLnkCheck:
	ASPECT_ID = 'cdp.windows_lnk_max_path'
	RULE_REF = 'EXEC-3'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__cdp_browser_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage and 'run_command' == str(ctx.target.tool_name or ''):
			cmd = str(ctx.tool_args.get('CommandLine') or '')
			if cmd:
				from Df.Harness.Git.ShellInspector import ShellInspector
				bad = ShellInspector().prohibited_shortcut_mutation_commands(cmd)
				if bad:
					msg = 'EXEC-3 / MAX_PATH: Unsafe Windows Chrome .lnk shortcut mutation blocked: ' + '; '.join(bad)
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg),)
		return r