# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31
# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
# https://github.com/dmitry-ai/harness/issues/1524
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class IssueFirstPreToolGate:
	NAME = 'EXEC-5-ISSUE-FIRST-GATE'
	PRIORITY = 100
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	TOOLS = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
	# @used-by :func:`agent_tools.gates.issue_first.check()`
	# @used-by tests/201–220/219.py
	# @used-by tests/201–220/219.py::T219::t1
	# @used-by tests/201–220/219.py::T219::t2
	# @used-by tests/201–220/219.py::T219::t6
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | dict | None:
		# 2026-12-31
		# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
		# https://github.com/dmitry-ai/harness/issues/1524
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		is_shell = ShellCallNormalizer.is_shell_tool(name)
		safe_args, safe_pay = (args or {}, payload or {})
		eff_name = 'run_command' if is_shell else name
		eff_args = ShellCallNormalizer.normalize_args(name, safe_args) if is_shell else safe_args
		err = IssueFirstPreToolEvaluator(eff_name, eff_args, safe_pay).evaluate()
		return {'advisory': {'hint': err, 'rule_id': self.NAME}, 'decision': 'allow', 'reason': f'[HARNESS HINT] ({self.NAME}): {err}'} if is_shell and err else err
