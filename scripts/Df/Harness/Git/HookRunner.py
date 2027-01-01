# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2027-01-01
# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
# https://github.com/dmitry-ai/harness/issues/1646
from Df.Harness.Gate.EmergencyBypassRecorder import EmergencyBypassRecorder
from Df.Harness.Git.AgentContextDetector import AgentContextDetector
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
# 2026-12-31
# "Enforce Git tag immutability across Harness Git enforcement planes":
# https://github.com/dmitry-ai/harness/issues/1529
from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
# 2026-12-30
# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
# https://github.com/dmitry-ai/harness/issues/1427
from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
import sys
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class HookRunner:
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.run_hook()`
	# @used-by tests/101–120/117.py::T117::t1
	# @used-by tests/101–120/117.py::T117::t6
	# @used-by tests/181–200/192.py::T192::t4
	# @used-by tests/21–40/37.py::T37::t15
	# @used-by tests/21–40/37.py::T37::t18
	# @used-by tests/221–240/223.py::T223::t7
	# @used-by tests/241–260/251.py::T251::t3
	# @used-by tests/241–260/257.py::T257::t1
	def __init__(self, gate) -> None:
		self.__gate = gate
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`HookRunner.__run_commit_msg()`
	def __check_commit_msg(self, raw_msg: str, pol) -> None:
		staged = self.__gate.staged_paths()
		unw = self.__gate.filter_unwaived_paths(pol, 'issue_first', staged, extra_surfaces=('shell',))
		if unw or ((not staged) and (not self.__gate.hook_policy_allows(pol, 'issue_first', extra_surfaces=('shell',)))):
			self.__gate.verify_issue_workflow(unw, message=raw_msg, agent_context=True)
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# 2027-01-02
	# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1677
	# @used-by :meth:`HookRunner.__run_pre_commit()`
	def __check_pre_commit(self, pol) -> None:
		staged = self.__gate.staged_paths()
		if staged:
			self.__gate.verify_staged_blob_sizes(staged)
			self.__gate.verify_agent_staged(staged, use_index=True, policy=pol)
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# 2027-01-02
	# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1677
	# @used-by :meth:`HookRunner.__run_pre_push()`
	def __check_pre_push(self, stdin_text: str | None, pol) -> None:
		lines = stdin_text.splitlines() if None is not stdin_text else (sys.stdin.read().splitlines() if not sys.stdin.isatty() else None)
		if (not TagImmutabilitySpecification.is_waived(policy=pol)) and None is not (err := TagImmutabilitySpecification.verify_pre_push_lines(lines)):
			raise ValueError(err)
		self.__gate.verify_push_blob_sizes(stdin_lines=lines)
	# 2026-12-28
	# "Bypass Git hook and push blob-size guards during active Emergency Mode":
	# https://github.com/dmitry-ai/harness/issues/1177
	# 2026-12-31
	# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
	# https://github.com/dmitry-ai/harness/issues/1487
	# @used-by :meth:`HookRunner.__run_commit_msg()`
	# @used-by :meth:`HookRunner.__run_pre_commit()`
	# @used-by :meth:`HookRunner.__run_pre_push()`
	def __live_policy(self):
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		return StageAdapter.resolve_live_policy(self.__gate.root)
	# @used-by :meth:`HookRunner.run()`
	def __run_commit_msg(self, argv: list[str] | tuple[str, ...]) -> None:
		if not argv:
			raise ValueError('commit-msg hook requires message file path argument')
		msg_path = HostPathNormalizer(argv[0]).normalize()
		if not msg_path.is_absolute():
			msg_path = (self.__gate.root / msg_path).resolve()
		raw_msg = msg_path.read_text(encoding='utf-8', errors='replace')
		# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		pol = self.__live_policy()
		if not pol.is_unrestricted_cli():
			self.__check_commit_msg(raw_msg, pol)
		# 2027-01-01
		# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
		# https://github.com/dmitry-ai/harness/issues/1646
		elif pol.is_emergency():
			EmergencyBypassRecorder.probe_bypass(self.__gate.root, lambda: self.__check_commit_msg(raw_msg, pol.empty()), EmergencyBypassRecorder.GATE_HOOK_BYPASS)
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :meth:`HookRunner.run()`
	def __run_post_sync(self, hook_name: str, argv: list[str] | tuple[str, ...]) -> None:
		WorktreeFsyncer.fsync_post_hook(self.__gate.root, hook_name, argv)
	# 2027-01-02
	# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1677
	# @used-by :meth:`HookRunner.run()`
	def __run_pre_commit(self) -> None:
		# 2026-12-28
		# "Bypass Git hook and push blob-size guards during active Emergency Mode":
		# https://github.com/dmitry-ai/harness/issues/1177
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		pol = self.__live_policy()
		if not pol.is_unrestricted_cli():
			self.__check_pre_commit(pol)
		# 2027-01-01
		# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
		# https://github.com/dmitry-ai/harness/issues/1646
		elif pol.is_emergency():
			EmergencyBypassRecorder.probe_bypass(self.__gate.root, lambda: self.__check_pre_commit(pol.empty()), EmergencyBypassRecorder.GATE_HOOK_BYPASS)
	# 2027-01-02
	# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1677
	# @used-by :meth:`HookRunner.run()`
	def __run_pre_push(self, stdin_text: str | None) -> None:
		# 2026-12-28
		# "Bypass Git hook and push blob-size guards during active Emergency Mode":
		# https://github.com/dmitry-ai/harness/issues/1177
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		pol = self.__live_policy()
		if not pol.is_unrestricted_cli():
			self.__check_pre_push(stdin_text, pol)
		# 2027-01-01
		# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
		# https://github.com/dmitry-ai/harness/issues/1646
		elif pol.is_emergency():
			EmergencyBypassRecorder.probe_bypass(self.__gate.root, lambda: self.__check_pre_push(stdin_text, pol.empty()), EmergencyBypassRecorder.GATE_PUSH_BYPASS)
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.run_hook()`
	# @used-by tests/101–120/117.py::T117::t1
	# @used-by tests/101–120/117.py::T117::t6
	# @used-by tests/181–200/192.py::T192::t4
	# @used-by tests/21–40/37.py::T37::t15
	# @used-by tests/21–40/37.py::T37::t18
	# @used-by tests/221–240/223.py::T223::t7
	# @used-by tests/241–260/251.py::T251::t3
	# @used-by tests/241–260/257.py::T257::t1
	def run(self, hook_name: str, argv: list[str] | tuple[str, ...]=(), *, stdin_text: str | None=None, agent_context: bool | None=None) -> int:
		is_agent = AgentContextDetector().detect() if None is agent_context else bool(agent_context)
		r = 0
		try:
			# 2027-01-02
			# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
			# https://github.com/dmitry-ai/harness/issues/1677
			if is_agent and 'pre-commit' == hook_name:
				self.__run_pre_commit()
			elif is_agent and 'commit-msg' == hook_name:
				self.__run_commit_msg(argv)
			elif is_agent and 'pre-push' == hook_name:
				# 2026-12-31
				# "Enforce Git tag immutability across Harness Git enforcement planes":
				# https://github.com/dmitry-ai/harness/issues/1529
				self.__run_pre_push(stdin_text)
			# 2026-12-30
			# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
			# https://github.com/dmitry-ai/harness/issues/1427
			elif hook_name in ('post-merge', 'post-checkout'):
				self.__run_post_sync(hook_name, argv)
		except (OSError, ValueError, RuntimeError) as exc:
			print(f'ERROR (Git hook {hook_name}): {exc}', file=sys.stderr)
			r = 2
		return r
