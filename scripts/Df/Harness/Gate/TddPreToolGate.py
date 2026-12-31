# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31
# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
# https://github.com/dmitry-ai/harness/issues/1528
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class TddPreToolGate:
	NAME = 'EXEC-2-TDD-GATE'
	PRIORITY = 110
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	TOOLS = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
	# @used-by :func:`agent_tools.gates.tdd.check()`
	# @used-by tests/201–220/220.py
	# @used-by tests/201–220/220.py::T220::t1
	# @used-by tests/201–220/220.py::T220::t2
	# @used-by tests/201–220/220.py::T220::t6
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | dict | None:
		# 2026-12-31
		# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
		# https://github.com/dmitry-ai/harness/issues/1528
		from Df.Harness.Tdd.Enforcement import Enforcement
		from Df.Harness.Tdd.ServiceExempt import ServiceExempt
		is_shell = ShellCallNormalizer.is_shell_tool(name)
		safe_args, safe_pay = (args or {}, payload or {})
		eff_name = 'run_command' if is_shell else name
		eff_args = ShellCallNormalizer.normalize_args(name, safe_args) if is_shell else safe_args
		err = None if ServiceExempt().is_exempt(eff_name, eff_args, safe_pay) else Enforcement().evaluate_pre_tool_use(eff_name, eff_args, safe_pay)
		return {'advisory': {'hint': err, 'rule_id': self.NAME}, 'decision': 'allow', 'reason': f'[HARNESS HINT] ({self.NAME}): {err}'} if is_shell and err else err
