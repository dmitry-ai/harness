# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Apps.Magento.Common.MagentoCommandClassifier import MagentoCommandClassifier
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class MagentoDeployLockdownCheck:
	ASPECT_ID = 'magento.deploy_lockdown'
	RULE_REF = 'MAGENTO-3'
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	__SHELL_TOOLS = frozenset({'bash', 'exec_command', 'run_command', 'shell'})
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by tests/1–20/14.py::T14::t5
	# @used-by tests/41–60/41.py::T41::t10
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage and str(ctx.target.tool_name or '') in self.__SHELL_TOOLS:
			# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
			cmd = str(ctx.tool_args.get('CommandLine') or ctx.tool_args.get('command') or ctx.tool_args.get('cmd') or '').strip()
			if cmd:
				res = MagentoCommandClassifier.classify(cmd, invocations=ctx.parsed_commands() or None)
				if res['blocked']:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-3: {res['reason']}"),)
		return r