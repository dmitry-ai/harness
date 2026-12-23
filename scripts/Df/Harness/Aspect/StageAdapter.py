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
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	__RULE_FILE_MARKERS = ('/\ua616/kb/', '/rules/', '/skills/', '/references/', '/platforms/')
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
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# @used-by :meth:`StageAdapter.for_git_staged()`
	# @used-by :meth:`StageAdapter.for_pre_tool()`
	@classmethod
	def __infer_surface(cls, path: str, explicit: str | None) -> str:
		if explicit:
			r = explicit
		elif not path:
			r = 'any'
		else:
			norm = '/' + path.replace('\\', '/').lower().lstrip('/')
			ext = Path(norm).suffix
			if '.md' == ext:
				if '/data/scratch/answer-' in norm:
					r = 'chat_reply'
				elif any((m in norm for m in cls.__RULE_FILE_MARKERS)):
					r = 'rule_file'
				else:
					r = 'markdown_file'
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
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# @used-by :meth:`StageAdapter.allows_aspect_for_turn()`
	@staticmethod
	def __resolve_policy_inputs(*, root: Path | str | None, turns_dir: Path | str | None, conversation_id: str | None, turn_key: str | None, turn_state: Mapping[str, Any] | None, payload: Mapping[str, Any] | None) -> tuple[Path | str | None, str | None, str | None, Mapping[str, Any] | None]:
		pol_doc = turn_state.get('aspect_policy') if isinstance(turn_state, Mapping) and isinstance(turn_state.get('aspect_policy'), Mapping) else None
		tdir = turns_dir
		cid = conversation_id or (str(turn_state.get('conversation_id') or '').strip() if isinstance(turn_state, Mapping) else '') or None
		tk = turn_key or (str(turn_state.get('key') or '').strip() if isinstance(turn_state, Mapping) else '') or None
		if None is tdir and None is not root:
			from Df.Harness.lib import journal as dfh_journal
			tdir = dfh_journal.dfh_turns_dir(Path(root), explicit_only=True)
		if None is pol_doc and (None is tdir or (not tk)) and isinstance(payload, Mapping):
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			binding = ActiveTurnPointer.resolve_turn_context(payload)
			if isinstance(binding, Mapping):
				tdir, cid, tk = (binding.get('turns_dir'), str(binding.get('session_id') or '').strip() or cid, str(binding.get('turn_key') or '').strip() or tk)
		return (tdir, cid, tk, pol_doc)
	# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog()`
	@classmethod
	def allows_aspect_for_turn(cls, aspect_id: str, surface: str, *, root: Path | str | None=None, turns_dir: Path | str | None=None, conversation_id: str | None=None, turn_key: str | None=None, turn_state: Mapping[str, Any] | None=None, payload: Mapping[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> bool:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		spec = AspectCatalog.default_registry().get(aspect_id)
		r = False
		if None is not spec and ('any' in spec.allowed_surfaces or surface in spec.allowed_surfaces):
			if None is not policy:
				eff_pol = policy
			else:
				tdir, cid, tk, pol_doc = cls.__resolve_policy_inputs(root=root, turns_dir=turns_dir, conversation_id=conversation_id, turn_key=turn_key, turn_state=turn_state, payload=payload)
				eff_pol = cls.resolve_policy(turns_dir=tdir, conversation_id=cid, turn_key=tk, policy_doc=pol_doc)
			r = not eff_pol.is_active(spec, TargetDescriptor(surface=surface))
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	@staticmethod
	def for_answer_prepare(raw_text: str, *, surface: str='chat_reply', path: str='', segment_id: str | None=None, extra: dict[str, Any] | None=None, policy: TurnAspectPolicy | None=None) -> tuple[TargetDescriptor, StageContext]:
		ext = Path(path).suffix.lower() if path else '.md'
		tgt = TargetDescriptor(surface=surface, path=path, file_ext=ext, segment_id=segment_id)
		return (tgt, StageContext(stage=Stage.ANSWER_PREPARE, target=tgt, raw_text=raw_text, baseline_text=None, extra=extra, allow_disk_baseline=False, policy=policy))
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root()`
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
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root()`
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
	# @used-by :meth:`StageAdapter.allows_aspect_for_turn()`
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