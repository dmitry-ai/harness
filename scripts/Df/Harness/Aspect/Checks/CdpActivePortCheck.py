# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Decompose CDP and browser MCP guards into atomic AspectCatalog checks": https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import posixpath
class CdpActivePortCheck:
	ASPECT_ID = 'cdp.active_port'
	RULE_REF = 'EXEC-3'
	__AP_NAME = 'devtools' + 'activeport'
	__AP_SUFFIX = '/' + __AP_NAME
	__DENY_READ = 'EXEC-1 / EXEC-3 / M-4: Direct read_file of DevTools' + 'ActivePort is prohibited; use harness.py or df_text.py GuardedCDP.'
	__PERIM_SUFFIXES = (__AP_SUFFIX, '/local state', '/cookies', '/login data', '/web data')
	__TOOLS = frozenset({'edit_file', 'read_file', 'write_file'})
	# @used-by :meth:`CdpActivePortCheck.__is_active_port_path()`
	@staticmethod
	def __in_perimeter_active_ports(norm_p: str) -> bool:
		from agent_tools.shell_audit import protected_browser_perimeter
		perim = protected_browser_perimeter()
		return any((apf and norm_p == posixpath.normpath(apf.replace('\\', '/')).casefold() for apf in perim['active_port_files']))
	# @used-by :meth:`CdpActivePortCheck.evaluate()`
	@classmethod
	def __is_active_port_path(cls, raw_p: str) -> bool:
		norm_p = posixpath.normpath(raw_p.replace('\\', '/')).casefold() if raw_p else ''
		r = False
		if norm_p and cls.__is_candidate_path(norm_p):
			from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
			if not CdpBypassGate.is_inside_harness_code(norm_p):
				r = cls.__AP_NAME == norm_p or norm_p.endswith(cls.__AP_SUFFIX) or cls.__in_perimeter_active_ports(norm_p)
		return r
	# @used-by :meth:`CdpActivePortCheck.__is_active_port_path()`
	@classmethod
	def __is_candidate_path(cls, norm_p: str) -> bool:
		return cls.__AP_NAME == norm_p or norm_p.endswith(cls.__PERIM_SUFFIXES)
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__cdp_browser_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage and str(ctx.target.tool_name or '') in self.__TOOLS:
			raw_p = str(ctx.target.path or ctx.tool_args.get('Path') or '').strip()
			if CdpActivePortCheck.__is_active_port_path(raw_p):
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=self.__DENY_READ),)
		return r
