# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
class ActivePolicyProjection:
	DIGEST_KEY = 'aspect_policy_digest'
	# @used-by :meth:`ActivePolicyProjection.project_digest()`
	@staticmethod
	def __norm_map(raw: Any) -> dict[str, list[str]]:
		out: dict[str, list[str]] = {}
		if isinstance(raw, Mapping):
			for key in sorted(raw):
				aid = str(key or '').strip()
				vals = raw[key]
				if aid and isinstance(vals, (list, tuple, set, frozenset)):
					clean = sorted({str(v).strip() for v in vals if str(v).strip()})
					if clean:
						out[aid] = clean
		return out
	# @used-by :meth:`ActivePolicyProjection.read_digest()`
	# @used-by :meth:`ActivePolicyProjection.sync()`
	@staticmethod
	def __state_sig(path: Path) -> list[int] | None:
		try:
			st = path.stat()
			r: list[int] | None = [st.st_mtime_ns, st.st_size]
		except OSError:
			r = None
		return r
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`ActivePolicyProjection.sync()`
	@staticmethod
	def __sync_single(target_dir: Path, source_turns: Path, cid: str, turn_key: str, digest: dict[str, Any], state_sig: list[int] | None) -> tuple[Path | None, Path | None]:
		ptr = ActiveTurnPointer.read(target_dir, cid)
		written: Path | None = None
		launcher: Path | None = None
		ptr_turns_raw = str(ptr.get('turns_dir') or '').strip() if isinstance(ptr, dict) else ''
		owns_source = (not ptr_turns_raw) or Path(ptr_turns_raw).resolve() == source_turns
		if isinstance(ptr, dict) and turn_key == str(ptr.get('turn_key') or '').strip() and owns_source:
			stamped = {**digest, 'policy_state_sig': state_sig}
			updated = {**ptr, ActivePolicyProjection.DIGEST_KEY: stamped}
			if None is not state_sig:
				updated['state_sig'] = state_sig
			written = ActiveTurnPointer.write(target_dir, cid, updated)
			l_raw = str(ptr.get('launcher_turns_dir') or '').strip()
			launcher = Path(l_raw).resolve() if l_raw else None
		return (written, launcher)
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`ActivePolicyProjection.sync()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_in_begin()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.sync_begin_projection()`
	@staticmethod
	def project_digest(policy_doc: Mapping[str, Any] | None) -> dict[str, Any]:
		doc = policy_doc if isinstance(policy_doc, Mapping) else {}
		eff = doc.get('effective') if isinstance(doc.get('effective'), Mapping) else {}
		raw_step = doc.get('compiled_user_step')
		step = raw_step if isinstance(raw_step, int) and (not isinstance(raw_step, bool)) else None
		raw_presets = doc.get('presets')
		presets = sorted({str(p).strip().lower() for p in raw_presets if isinstance(p, str) and p.strip()}) if isinstance(raw_presets, (list, tuple, set, frozenset)) else []
		return {
			'active_grants': ActivePolicyProjection.__norm_map(eff.get('grants')),
			'active_restrictions': ActivePolicyProjection.__norm_map(eff.get('restrictions')),
			'compiled_clarifications_count': int(doc.get('compiled_clarifications_count') or 0),
			'compiled_user_step': step,
			'pending_retry': bool(doc.get('pending_retry')),
			'policy_sha256': str(doc.get('policy_sha256') or '').strip(),
			'policy_verification_required': bool(doc.get('policy_verification_required')),
			'presets': presets,
		}
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__has_lite_candidate()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_01_compile_turn_policy_circuit_breaker_cache_hit_and_clarification_recompute()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_03_pretool_retry_caps_at_single_attempt_and_keeps_hot_hook_budget_clean()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_03_turn_policy_repository_and_active_pointer_projection_roundtrip()`
	@staticmethod
	def read_digest(turns_dir: Path | str, conversation_id: str, turn_key: str) -> dict[str, Any] | None:
		ptr = ActiveTurnPointer.read(turns_dir, conversation_id)
		tk = str(turn_key or '').strip()
		r: dict[str, Any] | None = None
		if isinstance(ptr, dict) and tk and tk == str(ptr.get('turn_key') or '').strip() and isinstance(ptr.get(ActivePolicyProjection.DIGEST_KEY), dict):
			eff_turns = Path(str(ptr.get('turns_dir') or turns_dir)).resolve()
			cur_sig = ActivePolicyProjection.__state_sig(eff_turns / f'{tk}.json')
			dig = ptr[ActivePolicyProjection.DIGEST_KEY]
			if None is not cur_sig and cur_sig == ptr.get('state_sig') and cur_sig == dig.get('policy_state_sig'):
				r = dict(dig)
		return r
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.sync_begin_projection()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.write_policy()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_09_staged_ast_guards_live_policy_and_ratchet()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_11_payload_uri_args_cmd_turn_fallback_temp_bound_and_owned_owners()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_07_active_policy_projection_ignores_foreign_turns_dir_in_shadow_clone()`
	@staticmethod
	def sync(turns_dir: Path | str, conversation_id: str, turn_key: str, policy_doc: Mapping[str, Any] | None) -> Path | None:
		tdir, cid, tk = (Path(turns_dir).resolve(), str(conversation_id or '').strip(), str(turn_key or '').strip())
		r: Path | None = None
		if cid and tk and tdir.is_dir():
			digest = ActivePolicyProjection.project_digest(policy_doc)
			sig = ActivePolicyProjection.__state_sig(tdir / f'{tk}.json')
			r, launcher = ActivePolicyProjection.__sync_single(tdir, tdir, cid, tk, digest, sig)
			if None is not launcher and launcher.is_dir() and launcher != tdir:
				ActivePolicyProjection.__sync_single(launcher, tdir, cid, tk, digest, sig)
		return r