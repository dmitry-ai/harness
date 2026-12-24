# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
class TurnPolicyRepository:
	# @used-by :meth:`TurnPolicyRepository.read_policy()`
	@staticmethod
	def __load_state_readonly(path: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if path.is_file() and (not HookWorkspaceLocator.is_link(path)):
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(data, dict):
					r = data
			except (OSError, ValueError):
				r = {}
		return r
	# @used-by :meth:`TurnPolicyRepository.write_policy()`
	@staticmethod
	def __load_state_strict(path: Path) -> dict[str, Any]:
		if HookWorkspaceLocator.is_link(path):
			raise ValueError(f'Symlinked turn state file is prohibited: {path}')
		if not path.exists():
			r: dict[str, Any] = {}
		else:
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
			except (OSError, ValueError) as exc:
				raise ValueError(f'Corrupt or unreadable turn state file {path}: {exc}') from exc
			if not isinstance(data, dict):
				raise ValueError(f'Turn state file must contain a JSON object: {path}')
			r = data
		return r
	# @used-by :meth:`TurnPolicyRepository.read_policy()`
	# @used-by :meth:`TurnPolicyRepository.write_policy()`
	@staticmethod
	def __resolve_state_path(turns_dir: Path, turn_key: str) -> tuple[str, Path]:
		tk = str(turn_key or '').strip()
		if (not tk) or tk in ('.', '..') or any((ch in tk for ch in ('/', '\\', '\x00'))):
			raise ValueError(f'Invalid turn_key for TurnPolicyRepository: {turn_key!r}')
		st_path = turns_dir / f'{tk}.json'
		if st_path.parent.resolve() != turns_dir:
			raise ValueError(f'Turn state path escapes turns_dir: {turn_key!r}')
		return (tk, st_path)
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_03_turn_policy_repository_and_active_pointer_projection_roundtrip()`
	@staticmethod
	def read_policy(turns_dir: Path | str, turn_key: str) -> TurnAspectPolicy:
		_, st_path = TurnPolicyRepository.__resolve_state_path(Path(turns_dir).resolve(), turn_key)
		st = TurnPolicyRepository.__load_state_readonly(st_path)
		raw = st.get('aspect_policy')
		return TurnAspectPolicy.from_dict(raw if isinstance(raw, dict) else None)
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :func:`test_answer_prepare_receipt._prepare_turn()`
	# @used-by :func:`test_cdp_browser_gate_switch._seed_policy_turn()`
	# @used-by :func:`test_composite_answer_consumer_parity._setup_policy_turn()`
	# @used-by :func:`test_markdown_slop_gate_engine._seed_turn_policy()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_03_resolve_answer_policy_and_o1_lazy_markdown_slop_without_substring_filter()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_04_df_analysis_validator_resolves_policy_instances_and_persisted_repo()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_03_markdown_slop_gate_uses_compiled_aspect_policy_and_enforces_rule_file_hard_ban()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_06_r1_fixes_scratch_ownership_stale_pointer_historical_isolation_and_custom_overlay()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_reads_o1_policy_with_zero_transcript_opens()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_03_turn_policy_repository_and_active_pointer_projection_roundtrip()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_04_concurrent_policy_commit_and_answer_prepare_preserve_both_fields()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog()`
	@staticmethod
	def write_policy(turns_dir: Path | str, turn_key: str, policy_doc: Mapping[str, Any], *, conversation_id: str | None=None, lock_timeout: float=15.0, only_if_pending_circuit: str | None=None) -> dict[str, Any]:
		tdir = Path(turns_dir).resolve()
		tk, st_path = TurnPolicyRepository.__resolve_state_path(tdir, turn_key)
		tdir.mkdir(parents=True, exist_ok=True)
		stored = dict(policy_doc)
		with dfh_locked(tdir / f'turn-{tk}.lock', timeout=lock_timeout):
			state = TurnPolicyRepository.__load_state_strict(st_path)
			cur_ap = state.get('aspect_policy')
			can_write = None is only_if_pending_circuit or (isinstance(cur_ap, dict) and bool(cur_ap.get('pending_retry')) and only_if_pending_circuit in (str(cur_ap.get('failed_circuit_key') or ''), str(cur_ap.get('circuit_key') or '')))
			if not can_write:
				stored = dict(cur_ap) if isinstance(cur_ap, dict) else stored
			else:
				state['aspect_policy'] = stored
				dfh_replace_bytes(st_path, (json.dumps(state, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				eff_cid = str(conversation_id or state.get('conversation_id') or '').strip()
				if eff_cid:
					ActivePolicyProjection.sync(tdir, eff_cid, tk, stored)
		return stored