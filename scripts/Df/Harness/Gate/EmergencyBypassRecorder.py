# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
import os
# 2027-01-01
# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
# https://github.com/dmitry-ai/harness/issues/1646
class EmergencyBypassRecorder:
	GATE_DURATION = 'PER-TEST-DURATION-GATE'
	GATE_HOOK_BYPASS = 'GIT-HOOK-BYPASS'
	GATE_LAND_ESCALATION = 'LAND-TIMEOUT-ESCALATION'
	GATE_MAIN_MUTATION = 'GIT-DIRECT-MAIN-MUTATION'
	GATE_PUSH_BYPASS = 'GIT-PUSH-BYPASS'
	__CID_ENV_KEYS = ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID')
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`EmergencyBypassRecorder.probe_bypass()`
	# @used-by :meth:`EmergencyBypassRecorder.record_for_repo()`
	@classmethod
	def __active_targets(cls, repo_or_root: Path | str | None, conversation_id: str | None) -> tuple[str, list[tuple[Path, dict[str, Any]]]]:
		cid = cls.__resolve_cid(conversation_id)
		tdir = cls.__resolve_turns_dir(repo_or_root) if cid else None
		r: tuple[str, list[tuple[Path, dict[str, Any]]]] = ('', [])
		if None is not tdir:
			from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			try:
				owner, blocked = ActivePolicyProjection.resolve_emergency_owner(tdir, cid)
				if (not blocked) and owner:
					ho_tdir = ActivePolicyProjection.resolve_handoff_turns_dir(tdir, owner)
					dirs = [tdir] + ([ho_tdir] if ho_tdir != tdir.resolve() else [])
					r = (owner, [(d, rec) for d in dirs if isinstance(rec := EmergencyOverrideStore.load_active(d, owner), dict)])
			except (OSError, ValueError):
				r = ('', [])
		return r
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`EmergencyBypassRecorder.probe_bypass()`
	# @used-by :meth:`EmergencyBypassRecorder.record_for_repo()`
	@staticmethod
	def __record_to_dirs(dirs: list[Path], owner: str, gate_name: str) -> None:
		from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
		for tdir in dirs:
			try:
				EmergencyOverrideStore.record_bypassed_gate(tdir, owner, gate_name)
			except (OSError, ValueError):
				pass
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`EmergencyBypassRecorder.__active_targets()`
	@classmethod
	def __resolve_cid(cls, conversation_id: str | None) -> str:
		return str(conversation_id or '').strip() or next((str(os.environ.get(k) or '').strip() for k in cls.__CID_ENV_KEYS if str(os.environ.get(k) or '').strip()), '')
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`EmergencyBypassRecorder.__active_targets()`
	@staticmethod
	def __resolve_turns_dir(repo_or_root: Path | str | None) -> Path | None:
		r: Path | None = None
		if None is not repo_or_root:
			try:
				res = Path(repo_or_root).resolve()
			except OSError:
				res = None
			if None is not res:
				# 2027-01-02
				# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
				# https://github.com/dmitry-ai/harness/issues/1711
				direct = next((c for c in (res / 'ꘖ/Ⰿ/♕/turns', res / 'ꘖ/data/turns', res / '_/ꘖ/data/turns') if c.is_dir() and (not c.is_symlink())), None)
				if None is not direct:
					r = direct
				else:
					from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
					from Df.Harness.Aspect.StageAdapter import StageAdapter
					owner = RepoOwnerResolver.resolve_repo_owner(res, allow_registry_scan=False, standalone_fallback=False)
					r = StageAdapter.turns_dir_for_root(owner or res)
		return r
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__probe_emergency_bypass()`
	@classmethod
	def git_write_gate(cls, subcommand: str) -> str:
		return cls.GATE_PUSH_BYPASS if 'push' == str(subcommand or '').strip().lower() else cls.GATE_HOOK_BYPASS
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__probe_emergency_mutating()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_commit_msg()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_commit()`
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_pre_push()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__probe_emergency_bypass()`
	# @used-by tests/241–260/251.py::T251::t6
	# @used-by tests/241–260/251.py::T251::t7
	@classmethod
	def probe_bypass(cls, repo_or_root: Path | str | None, probe_fn: Callable[[], Any], gate_name: str, *, conversation_id: str | None=None) -> None:
		clean = str(gate_name or '').strip()
		owner, targets = cls.__active_targets(repo_or_root, conversation_id) if clean else ('', [])
		pending = [d for d, rec in targets if clean not in (rec.get('bypassed_gates') or ())]
		if owner and pending:
			try:
				probe_fn()
			except (OSError, RuntimeError, ValueError):
				cls.__record_to_dirs(pending, owner, clean)
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`EmergencyBypassRecorder.record_if_emergency()`
	# @used-by tests/241–260/251.py::T251::t5
	@classmethod
	def record_for_repo(cls, repo_or_root: Path | str | None, gate_name: str, *, conversation_id: str | None=None) -> None:
		clean = str(gate_name or '').strip()
		owner, targets = cls.__active_targets(repo_or_root, conversation_id) if clean else ('', [])
		pending = [d for d, rec in targets if clean not in (rec.get('bypassed_gates') or ())]
		if owner and pending:
			cls.__record_to_dirs(pending, owner, clean)
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__apply_policy_override()`
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__apply_policy_override()`
	# @used-by tests/241–260/251.py::T251::t5
	@classmethod
	def record_if_emergency(cls, policy: Any, repo_or_root: Path | str | None, gate_name: str, *, conversation_id: str | None=None) -> None:
		if None is not policy and policy.is_emergency():
			cls.record_for_repo(repo_or_root, gate_name, conversation_id=conversation_id)
