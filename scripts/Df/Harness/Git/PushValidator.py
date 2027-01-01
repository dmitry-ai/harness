# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2027-01-01
# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
# https://github.com/dmitry-ai/harness/issues/1646
from Df.Harness.Gate.EmergencyBypassRecorder import EmergencyBypassRecorder
from Df.Harness.Git.AgentContextDetector import AgentContextDetector
from Df.Harness.Git.CommitArgsParser import CommitArgsParser
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
# 2026-12-31 "Fail fast on ineligible commit target issues before staged scans":
# https://github.com/dmitry-ai/harness/issues/1572
from Df.Harness.Git.IssueWorkflowVerifier import IssueWorkflowVerifier
# 2026-12-31
# "Enforce Git tag immutability across Harness Git enforcement planes":
# https://github.com/dmitry-ai/harness/issues/1529
from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class PushValidator:
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_write_invocation()`
	# @used-by tests/101–120/117.py::T117::t2
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/241–260/251.py::T251::t4
	# @used-by tests/61–80/76.py::T76::t9
	def __init__(self, gate) -> None:
		self.__gate = gate
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`PushValidator.validate()`
	def __enforce_standard(self, cmd_name: str, norm: list[str], cwd: Path | None, ctx: tuple[bool, object]) -> None:
		from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
		is_agent, pol = ctx
		if not self.__gate.hook_policy_allows(pol, 'main_checkout_git_mutation', extra_surfaces=('shell',)):
			MainCheckoutMutationSpecification.verify_or_raise(norm, subcommand=cmd_name, cwd=cwd, is_agent=is_agent, fallback_repo_root=self.__gate.root, policy=pol)
		if cmd_name in TagImmutabilitySpecification.VERIFIED_WRITE_SUBCOMMANDS:
			if cmd_name not in ('tag', 'update-ref'):
				self.__gate.ensure_hooks()
			self.__validate_write_subcommand(cmd_name, norm, cwd, is_agent, pol)
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`PushValidator.validate()`
	def __probe_emergency_bypass(self, cmd_name: str, norm: list[str], cwd: Path | None, ctx: tuple[bool, object]) -> None:
		from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
		is_agent, empty = ctx
		EmergencyBypassRecorder.probe_bypass(self.__gate.root, lambda: MainCheckoutMutationSpecification.verify_or_raise(norm, subcommand=cmd_name, cwd=cwd, is_agent=is_agent, fallback_repo_root=self.__gate.root, policy=empty), EmergencyBypassRecorder.GATE_MAIN_MUTATION)
		if cmd_name in TagImmutabilitySpecification.VERIFIED_WRITE_SUBCOMMANDS:
			EmergencyBypassRecorder.probe_bypass(self.__gate.root, lambda: self.__validate_write_subcommand(cmd_name, norm, cwd, is_agent, empty), EmergencyBypassRecorder.git_write_gate(cmd_name))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`PushValidator.validate()`
	def __resolve_agent_policy(self, is_agent: bool, policy=None):
		r = policy
		if None is r and is_agent:
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			r = StageAdapter.resolve_live_policy(self.__gate.root)
		return r
	# @used-by :meth:`PushValidator.__verify_commit()`
	def __resolve_commit_specs(self, pathspecs: list[str]) -> list[str]:
		clean: list[str] = []
		for sp in pathspecs:
			s = sp[len(':(literal)'):] if sp.startswith(':(literal)') else sp
			p = (self.__gate.root / HostPathNormalizer(s).normalize()).resolve()
			if p.is_relative_to(self.__gate.root):
				clean.append(p.relative_to(self.__gate.root).as_posix())
		if not clean:
			try:
				clean = self.__gate.staged_paths()
			except RuntimeError:
				clean = []
		return clean
	# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`PushValidator.__enforce_standard()`
	# @used-by :meth:`PushValidator.__probe_emergency_bypass()`
	def __validate_write_subcommand(self, cmd_name: str, argv: list[str] | tuple[str, ...], cwd: Path | None, is_agent: bool, pol=None) -> None:
		enforce_gw = is_agent and (not self.__gate.hook_policy_allows(pol, 'git_write', extra_surfaces=('shell',)))
		if is_agent and cmd_name in ('push', 'tag', 'update-ref'):
			self.__verify_tag_immutability(cmd_name, argv, pol)
		if 'commit' == cmd_name:
			self.__verify_commit(argv, cwd, is_agent, pol)
		elif 'push' == cmd_name:
			# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
			# https://github.com/dmitry-ai/harness/issues/1557
			enforce_nv = enforce_gw or (is_agent and (not TagImmutabilitySpecification.is_waived(policy=pol)))
			if enforce_nv and '--no-verify' in argv:
				raise ValueError('EXEC-5 violation: git push --no-verify is prohibited for agents')
			# 2026-12-28
			# "Bypass Git push and commit blob-size guards in PushValidator during active Emergency Mode":
			# https://github.com/dmitry-ai/harness/issues/1178
			# 2026-12-31
			# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
			# https://github.com/dmitry-ai/harness/issues/1487
			self.__gate.verify_push_blob_sizes()
		elif enforce_gw and 'filter-branch' == cmd_name:
			raise ValueError('EXEC-5 violation: git filter-branch is prohibited for agents')
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`PushValidator.__validate_write_subcommand()`
	def __verify_commit(self, argv: list[str] | tuple[str, ...], cwd: Path | None, is_agent: bool, pol=None) -> None:
		_, msg, msg_file, no_verify, all_flag, pathspecs = CommitArgsParser(argv).parse()
		clean = self.__resolve_commit_specs(pathspecs) if (self.__gate.root / '.git').exists() else []
		if is_agent:
			msg = self.__verify_commit_agent_args(msg, msg_file, no_verify, all_flag, cwd, clean, pol)
		# 2026-12-28
		# "Bypass Git push and commit blob-size guards in PushValidator during active Emergency Mode":
		# https://github.com/dmitry-ai/harness/issues/1178
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		if clean:
			self.__gate.verify_staged_blob_sizes(clean)
			if is_agent:
				self.__gate.verify_agent_staged(clean, message=msg, use_index=not bool(pathspecs), policy=pol)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`PushValidator.__verify_commit()`
	def __verify_commit_agent_args(self, msg: str | None, msg_file: str | None, no_verify: bool, all_flag: bool, cwd: Path | None, clean: list[str], pol) -> str | None:
		if not self.__gate.hook_policy_allows(pol, 'git_write', extra_surfaces=('shell',)):
			if no_verify:
				raise ValueError('EXEC-5 violation: git commit --no-verify/-n is prohibited for agents')
			if all_flag:
				raise ValueError('EXEC-5 violation: git commit -a/--all is prohibited for agents; stage and commit only an explicit file list')
		eff_msg = self.__read_commit_msg(msg, msg_file, cwd)
		# 2026-12-08 "Move commit-message issue URL policy to OS-argv boundary behind CommitMessagePolicySpecification": https://github.com/dmitry-ai/harness/issues/621
		unw_issue = self.__gate.filter_unwaived_paths(pol, 'issue_first', clean, extra_surfaces=('shell',))
		if unw_issue or ((not clean) and (not self.__gate.hook_policy_allows(pol, 'issue_first', extra_surfaces=('shell',)))):
			# 2026-12-31 "Fail fast on ineligible commit target issues before staged scans":
			# https://github.com/dmitry-ai/harness/issues/1572
			IssueWorkflowVerifier(self.__gate).verify_commit_target_fast(eff_msg)
		return eff_msg
	# 2026-12-31
	# "Enforce Git tag immutability across Harness Git enforcement planes":
	# https://github.com/dmitry-ai/harness/issues/1529
	# @used-by :meth:`PushValidator.__validate_write_subcommand()`
	def __verify_tag_immutability(self, cmd_name: str, argv: list[str] | tuple[str, ...], pol=None) -> None:
		if not TagImmutabilitySpecification.is_waived(policy=pol):
			# 2026-12-31 "Scope git.tag_immutability strictly to published remote tags":
			# https://github.com/dmitry-ai/harness/issues/1557
			if None is not (err := TagImmutabilitySpecification.argv_violation(argv, subcommand=cmd_name, repo=self.__gate.root)):
				raise ValueError(err)
			if 'tag' == cmd_name:
				from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
				sub_idx, _ = GitWriteCommandInspector.parse_git_argv(argv)
				rest = argv[sub_idx + 1:] if None is not sub_idx else ()
				if None is not (tag_err := TagImmutabilitySpecification.verify_local_tag_mutation(self.__gate.root, rest)):
					raise ValueError(tag_err)
	# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_write_invocation()`
	# @used-by tests/101–120/117.py::T117::t2
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/241–260/251.py::T251::t4
	# @used-by tests/61–80/76.py::T76::t9
	def validate(self, argv: list[str] | tuple[str, ...], *, subcommand: str | None=None, cwd: Path | None=None, agent_context: bool | None=None, policy=None) -> None:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		norm = GitWriteCommandInspector.normalize_git_argv(argv)
		sub_idx, _ = GitWriteCommandInspector.parse_git_argv(norm)
		cmd_name = subcommand if None is not subcommand else (norm[sub_idx].lower() if None is not sub_idx else None)
		if cmd_name in GitWriteCommandInspector.ROUTED_MUTATING_SUBCOMMANDS:
			is_agent = AgentContextDetector().detect() if None is agent_context else bool(agent_context)
			# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
			pol = self.__resolve_agent_policy(is_agent, policy)
			# 2026-12-31
			# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
			# https://github.com/dmitry-ai/harness/issues/1487
			if not (None is not pol and pol.is_unrestricted_cli()):
				self.__enforce_standard(cmd_name, norm, cwd, (is_agent, pol))
			elif pol.is_emergency():
				self.__probe_emergency_bypass(cmd_name, norm, cwd, (is_agent, pol.empty()))
	# @used-by :meth:`PushValidator.__verify_commit_agent_args()`
	@staticmethod
	def __read_commit_msg(msg: str | None, msg_file: str | None, cwd: Path | None) -> str | None:
		r = msg
		if None is r and msg_file and '-' != msg_file:
			mf = HostPathNormalizer(msg_file).normalize()
			if not mf.is_absolute():
				mf = (HostPathNormalizer(cwd or Path.cwd()).normalize() / mf).resolve()
			if mf.is_file():
				r = mf.read_text(encoding='utf-8', errors='replace')
		return r
