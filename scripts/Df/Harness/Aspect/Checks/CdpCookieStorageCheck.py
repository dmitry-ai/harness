# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import posixpath
class CdpCookieStorageCheck:
	ASPECT_ID = 'cdp.cookie_storage'
	RULE_REF = 'EXEC-6'
	__DENY_READ = 'EXEC-3 / EXEC-6 / M-4: Direct read_file of protected Chrome profile storage/state is prohibited.'
	__STORAGE_SUFFIXES = ('/local state', '/cookies', '/login data', '/web data')
	__TOOLS = frozenset({'edit_file', 'read_file', 'write_file'})
	# @used-by :meth:`CdpCookieStorageCheck.evaluate()`
	@classmethod
	def __is_protected_storage(cls, raw_p: str) -> bool:
		norm_p = posixpath.normpath(raw_p.replace('\\', '/')).casefold() if raw_p else ''
		r = False
		if norm_p and norm_p.endswith(cls.__STORAGE_SUFFIXES):
			from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
			if not CdpBypassGate.is_inside_harness_code(norm_p):
				from agent_tools.shell_audit import protected_browser_perimeter
				perim = protected_browser_perimeter()
				r = any((pdir and (norm_p == pdir or norm_p.startswith(pdir + '/')) for pdir in perim['profile_dirs']))
		return r
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__cdp_browser_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage and str(ctx.target.tool_name or '') in self.__TOOLS:
			raw_p = str(ctx.target.path or ctx.tool_args.get('Path') or '').strip()
			if CdpCookieStorageCheck.__is_protected_storage(raw_p):
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=self.__DENY_READ),)
		return r