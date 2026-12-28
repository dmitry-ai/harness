# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Apps.Magento.Common.MagentoDeployInvocationInspector import MagentoDeployInvocationInspector
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
# 2026-12-28
# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
# https://github.com/dmitry-ai/harness/issues/1158
class MagentoEnvConfigTransferCheck:
	ASPECT_ID = 'magento.env_config_transfer'
	RULE_REF = 'MAGENTO-3'
	__SHELL_TOOLS = frozenset({'bash', 'exec_command', 'run_command', 'shell'})
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by tests/1–20/14.py::T14::t18
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage and str(ctx.target.tool_name or '') in self.__SHELL_TOOLS:
			cmd = str(ctx.tool_args.get('CommandLine') or ctx.tool_args.get('command') or ctx.tool_args.get('cmd') or '').strip()
			if cmd:
				info = MagentoDeployInvocationInspector.inspect_command(cmd, invocations=ctx.parsed_commands() or None)
				hits = tuple(sorted({f for f in info['flags'] if f.startswith('--allow-e')}))
				if hits:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-3: magento-deploy {', '.join(hits)} requires explicit SCOPE-1 user grant ({self.ASPECT_ID})"),)
				elif info['dynamic']:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-3: magento-deploy dynamic or subshell arguments blocked ({self.ASPECT_ID}); pass literal flags'),)
		return r