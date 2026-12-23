# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
class StageAdapter:
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	@staticmethod
	def __extract_path(args: dict[str, Any], cwd: str) -> str:
		raw = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('path') or '').strip()
		if not raw:
			r = ''
		else:
			p = Path(raw)
			r = str((Path(cwd) / p).resolve()) if cwd and (not p.is_absolute()) else raw
		return r
	# @used-by :meth:`StageAdapter.for_git_staged()`
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	@staticmethod
	def __infer_surface(path: str, explicit: str | None) -> str:
		if explicit:
			r = explicit
		elif not path:
			r = 'any'
		else:
			norm = path.replace('\\', '/').lower()
			ext = Path(norm).suffix
			if '.md' == ext:
				r = 'chat_reply' if '/data/scratch/answer-' in norm else 'markdown_file'
			else:
				r = 'code_file' if ext else 'any'
		return r
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	@staticmethod
	def __normalize_args(args: dict[str, Any]) -> dict[str, Any]:
		norm = dict(args)
		if 'CommandLine' not in norm and isinstance(norm.get('command'), str):
			norm['CommandLine'] = norm['command']
		return norm
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	@staticmethod
	def for_answer_prepare(raw_text: str, *, surface: str='chat_reply', path: str='', segment_id: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		ext = Path(path).suffix.lower() if path else '.md'
		tgt = TargetDescriptor(surface=surface, path=path, file_ext=ext, segment_id=segment_id)
		return (tgt, StageContext(stage=Stage.ANSWER_PREPARE, target=tgt, raw_text=raw_text, baseline_text=None, extra=extra, allow_disk_baseline=False, policy=policy))
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	@staticmethod
	def for_git_staged(rel_path: str, staged_text: str, *, baseline_text: str | None=None, repo_root: str='', surface: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		ext = Path(rel_path).suffix.lower()
		tgt = TargetDescriptor(surface=StageAdapter.__infer_surface(rel_path, surface), path=rel_path, file_ext=ext, repo_root=repo_root)
		return (tgt, StageContext(stage=Stage.GIT_STAGED, target=tgt, raw_text=staged_text, baseline_text=baseline_text, extra=extra, allow_disk_baseline=False, policy=policy))
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.check()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_01_failfast_mutator_normalizes_and_denies_via_gate_engine()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_01_file_tools_and_shell_bypasses_into_turns_dir_are_denied()`
	@staticmethod
	def for_pre_tool(payload: dict[str, Any], *, raw_text: str | None=None, baseline_text: str | None=None, surface: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		tc = payload.get('toolCall') if isinstance(payload.get('toolCall'), dict) else {}
		name = str(tc.get('name') or '').strip()
		args = StageAdapter.__normalize_args(tc.get('args') if isinstance(tc.get('args'), dict) else {})
		cwd = str(payload.get('cwd') or '').strip()
		path = StageAdapter.__extract_path(args, cwd)
		ext = Path(path).suffix.lower() if path else ''
		eff_raw = args['Content'] if None is raw_text and 'write_file' == name and isinstance(args.get('Content'), str) else raw_text
		tgt = TargetDescriptor(surface=StageAdapter.__infer_surface(path, surface), path=path, tool_name=name or None, file_ext=ext, repo_root=cwd)
		return (tgt, StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text=eff_raw, baseline_text=baseline_text, tool_args=args, payload=payload, extra=extra, policy=policy))
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	@staticmethod
	def for_turn_stop(state: dict[str, Any], *, raw_text: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		prep = state.get('prepared') if isinstance(state.get('prepared'), dict) else {}
		path = str(prep.get('response_file') or '').strip()
		tgt = TargetDescriptor(surface='chat_reply', path=path, file_ext='.md')
		return (tgt, StageContext(stage=Stage.TURN_STOP, target=tgt, raw_text=raw_text, baseline_text=None, payload=state, extra=extra, allow_disk_baseline=False, policy=policy))
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
	@staticmethod
	def resolve_policy(*, turns_dir: Path | str | None=None, conversation_id: str | None=None, turn_key: str | None=None, policy_doc: Mapping[str, Any] | None=None, digest: Mapping[str, Any] | None=None) -> TurnAspectPolicy:
		if isinstance(digest, Mapping):
			r = TurnAspectPolicy.from_digest(digest)
		elif isinstance(policy_doc, Mapping):
			r = TurnAspectPolicy.from_dict(policy_doc)
		elif None is not turns_dir and str(turn_key or '').strip():
			tk, cid = (str(turn_key).strip(), str(conversation_id or '').strip())
			dig = None
			if cid:
				from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
				dig = ActivePolicyProjection.read_digest(turns_dir, cid, tk)
			if isinstance(dig, Mapping):
				r = TurnAspectPolicy.from_digest(dig)
			else:
				from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
				r = TurnPolicyRepository.read_policy(turns_dir, tk)
		else:
			r = TurnAspectPolicy.empty()
		return r