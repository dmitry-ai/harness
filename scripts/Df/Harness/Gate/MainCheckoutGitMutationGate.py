# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token":
# https://github.com/dmitry-ai/harness/issues/840
from __future__ import annotations
class MainCheckoutGitMutationGate:
	NAME = 'EXEC-5-MAIN-CHECKOUT-GIT-GATE'
	PRIORITY = 31
	TOOLS = frozenset({'run_command'})
	# @used-by :func:`agent_tools.gates.main_checkout_git_mutation.check()`
	# @used-by tests/201–220/208.py::T208::t9
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		if 'run_command' == name:
			cmd = str((args or {}).get('CommandLine') or '')
			low = cmd.lower()
			if 'harness_merger_lease_token' in low or 'git' in low:
				from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
				if GitWriteCommandInspector.has_lease_token_injection(cmd):
					r = f'EXEC-5: Injecting or spoofing {GitWriteCommandInspector.LEASE_TOKEN_ENV} in shell commands is prohibited; land worktrees via harness.py worktree-land.'
				elif 'git' in low:
					r = self.__check_mutating_git(cmd, payload)
		return r
	# @used-by :meth:`MainCheckoutGitMutationGate.check()`
	@staticmethod
	def __check_mutating_git(cmd: str, payload: dict | None) -> str | None:
		# 2026-12-31
		# "Expand local shell variables in MainCheckoutGitMutationGate before Git inspection":
		# https://github.com/dmitry-ai/harness/issues/1527
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		r: str | None = None
		muts = [(argv, env_map, cwd_ov) for argv, env_map, cwd_ov in GitWriteCommandInspector.extract_git_invocations(CommandParser.expand_local_vars(cmd)) if GitWriteCommandInspector.is_mutating_argv(argv)]
		if muts:
			from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
			base_cwd = str((payload or {}).get('cwd') or '').strip() or None
			for argv, env_map, cwd_ov in muts:
				eff_cwd = MainCheckoutGitMutationGate.__resolve_effective_cwd(base_cwd, cwd_ov)
				err = MainCheckoutMutationSpecification.check_argv(eff_cwd, argv, is_agent=True, env_map=env_map, from_pretool=True)
				if None is not err:
					r = err
					break
		return r
	# @used-by :meth:`MainCheckoutGitMutationGate.__check_mutating_git()`
	@staticmethod
	def __resolve_effective_cwd(base_cwd: str | None, cwd_ov: str | None) -> str | None:
		if not cwd_ov:
			r = base_cwd
		elif cwd_ov.startswith(('/', '\\')) or (2 <= len(cwd_ov) and cwd_ov[0].isalpha() and ':' == cwd_ov[1]):
			r = cwd_ov
		else:
			r = f"{base_cwd.rstrip('/\\')}/{cwd_ov}" if base_cwd else cwd_ov
		return r