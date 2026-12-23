# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import posixpath
import re
class BrowserProfileAccessCheck:
	ASPECT_ID = 'browser.profile_access'
	RULE_REF = 'EXEC-3'
	__DENY_MSG = 'EXEC-3 / SCOPE-1: Accessing secondary Chrome profile files requires explicit SCOPE-1 browser.profile_access authorization.'
	__HARD_SUFFIXES = ('/devtools' + 'activeport', '/local state', '/cookies', '/login data', '/web data')
	__SECONDARY_RE = re.compile(r'/profile\s+\d+/', re.IGNORECASE)
	__TOOLS = frozenset({'edit_file', 'read_file', 'write_file'})
	# @used-by :meth:`BrowserProfileAccessCheck.evaluate()`
	@classmethod
	def __is_secondary_profile_file(cls, raw_p: str) -> bool:
		norm_p = posixpath.normpath(raw_p.replace('\\', '/')).casefold() if raw_p else ''
		r = False
		if norm_p and cls.__SECONDARY_RE.search(norm_p) and (not norm_p.endswith(cls.__HARD_SUFFIXES)):
			from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
			if not CdpBypassGate.is_inside_harness_code(norm_p):
				from agent_tools.shell_audit import protected_browser_perimeter
				perim = protected_browser_perimeter()
				r = any((pdir and norm_p.startswith(pdir + '/') for pdir in perim['profile_dirs']))
		return r
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__cdp_browser_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage and str(ctx.target.tool_name or '') in self.__TOOLS:
			raw_p = str(ctx.target.path or ctx.tool_args.get('Path') or '').strip()
			if self.__is_secondary_profile_file(raw_p):
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=self.__DENY_MSG),)
		return r