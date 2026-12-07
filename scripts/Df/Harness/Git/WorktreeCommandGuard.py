# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Git.GitGlobalOptsScanner import GitGlobalOptsScanner
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class WorktreeCommandGuard:
	__DELETE_EXES = frozenset({'del', 'erase', 'rd', 'remove-item', 'ri', 'rm', 'rmdir'})
	__WT_MARKERS = ('.git/worktrees', '\ua616/data/worktrees')
	# @used-by :func:`agent_tools.worktree_guard.prohibited_worktree_remove_commands()`
	# @used-by :func:`agent_tools.worktree_guard.prohibited_worktree_shell_deletions()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_flow_guard_and_land()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_git_experiment_doc5_timesheet_and_shadow_consumers()`
	def __init__(self, command_line: str) -> None:
		self.__cmd = str(command_line or '')
	# @used-by :meth:`WorktreeCommandGuard.check()`
	def __has_managed_delete(self) -> bool:
		r = False
		if WorktreeCommandGuard.__has_wt_marker(self.__cmd):
			bindings = CommandParser.extract_local_bindings(self.__cmd)
			bound = {f'${k.casefold()}' for k, v in bindings['local'].items() if WorktreeCommandGuard.__has_wt_marker(v)}
			for inv in CommandParser.parse_all(self.__cmd):
				if WorktreeCommandGuard.__is_delete_inv(inv):
					joined = ' '.join((inv.raw_segment, *inv.args, inv.python_target))
					if WorktreeCommandGuard.__has_wt_marker(joined) or any((v in joined.casefold() for v in bound)):
						r = True
						break
		return r
	# @used-by :meth:`WorktreeCommandGuard.check()`
	def __has_raw_wt_remove(self) -> bool:
		r = False
		for inv in CommandParser.parse_all(self.__cmd):
			if 'git' == inv.executable and 'harness.py' not in inv.raw_segment.casefold():
				sub_idx, _, _ = GitGlobalOptsScanner(list(inv.args)).scan()
				if None is not sub_idx and 'worktree' == inv.args[sub_idx].lower() and sub_idx + 1 < len(inv.args) and 'remove' == inv.args[sub_idx + 1].lower():
					r = True
					break
		return r
	# @used-by :meth:`WorktreeCommandGuard.__has_managed_delete()`
	@staticmethod
	def __has_wt_marker(text: str) -> bool:
		norm = str(text or '').replace('\\', '/').lower()
		return any((m in norm for m in WorktreeCommandGuard.__WT_MARKERS))
	# @used-by :meth:`WorktreeCommandGuard.__has_managed_delete()`
	@staticmethod
	def __is_delete_inv(inv: ParsedInvocation) -> bool:
		is_shell_del = inv.executable in WorktreeCommandGuard.__DELETE_EXES and bool(inv.args)
		is_py_del = inv.is_python and 'inline_code' == inv.python_target_kind and 'rmtree' in inv.python_target.lower()
		return is_shell_del or is_py_del or ('rmtree' in inv.raw_segment.lower())
	# @used-by :func:`agent_tools.worktree_guard.prohibited_worktree_remove_commands()`
	# @used-by :func:`agent_tools.worktree_guard.prohibited_worktree_shell_deletions()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_flow_guard_and_land()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_git_experiment_doc5_timesheet_and_shadow_consumers()`
	def check(self, *, mode: str='remove') -> list[str]:
		r: list[str] = []
		if 'delete' == mode:
			if self.__has_managed_delete():
				r.append('EXEC-5: Direct shell/Python deletion of managed worktrees under `\ua616/data/worktrees/` is prohibited; use `harness.py worktree-cleanup` so locked worktrees are diagnosed rather than silently suppressed.')
		elif self.__has_raw_wt_remove():
			r.append('EXEC-5: Direct `git worktree remove` is prohibited; use `harness.py worktree-land` or `harness.py worktree-cleanup` so locked worktrees fail closed with lock-holder diagnostics.')
		return r
