# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.lib.lite_lease import dfh_resolve_effective_turns_dir, dfh_resolve_turn_lite_lease
class LiteRecoveryCoordinator:
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.check_dispatch_allowed()`
	@staticmethod
	def check_dispatch_recovery(scope_key: str, circ: dict[str, Any], pkg_sha: str, entry: dict[str, Any]) -> str | None:
		st = circ.get('state')
		if 'HALF_OPEN' == st:
			ok = pkg_sha == circ.get('recovery_package_sha256') and entry.get('state') in (ReviewPackageState.FROZEN, ReviewPackageState.DISPATCHED)
			r: str | None = None if ok else LiteRecoveryCoordinator.format_half_open_guidance(scope_key, circ, action='dispatch')
		elif 'TRIPPED_LOCKED' == st:
			r = LiteRecoveryCoordinator.format_tripped_guidance(scope_key, circ, action='dispatch')
		else:
			r = None
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.check_prepare_allowed()`
	@staticmethod
	def check_prepare_recovery(index: dict[str, Any], scope_key: str, circ: dict[str, Any], pkg_sha: str | None, *, project_root: Path | str | None=None, parent_id: str | None=None, bound_lite_turn_key: str | None=None, max_rej: int=2, max_ab: int=2) -> str | None:
		st = circ.get('state')
		if 'HALF_OPEN' == st:
			ok = bool(pkg_sha) and pkg_sha == circ.get('recovery_package_sha256') and ReviewPackageState.is_active_recovery(index, str(pkg_sha))
			r: str | None = None if ok else LiteRecoveryCoordinator.format_half_open_guidance(scope_key, circ, action='prepare')
		elif 'TRIPPED_LOCKED' == st:
			tk = LiteRecoveryCoordinator.find_eligible_turn_key(project_root, parent_id, index, scope_key, bound_lite_turn_key=bound_lite_turn_key)
			if None is tk:
				r = LiteRecoveryCoordinator.format_tripped_guidance(scope_key, circ, max_rej=max_rej, max_ab=max_ab, action='prepare')
			elif not ReviewPackageState.can_enter_recovery(index, pkg_sha):
				short = str(pkg_sha or '')[:16]
				r = f'ARCH-THRASH-GATE: Package "{short}" cannot enter HALF_OPEN lite recovery for scope "{scope_key}" because it is already terminal or dispatched; prepare a revised new package.'
			else:
				r = None
		else:
			r = None
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.tripped_write_message()`
	@staticmethod
	def check_write_recovery(index: dict[str, Any], scopes: Sequence[dict[str, Any]], parent_id: str | None, rel_path: str, *, project_root: Path | str | None=None, bound_lite_turn_key: str | None=None) -> str | None:
		r: str | None = None
		for circ in scopes:
			sk = str(circ.get('scope_key') or '')
			st = circ.get('state')
			if 'HALF_OPEN' == st:
				r = LiteRecoveryCoordinator.format_half_open_guidance(sk, circ, action='write')
				break
			if 'TRIPPED_LOCKED' == st and None is LiteRecoveryCoordinator.find_eligible_turn_key(project_root, parent_id, index, sk, bound_lite_turn_key=bound_lite_turn_key):
				r = LiteRecoveryCoordinator.format_tripped_guidance(sk, circ, action='write', rel_path=rel_path)
				break
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.begin_lite_recovery()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.complete_cached_recovery()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.record_verdict()`
	@staticmethod
	def consumed_extra(prev: dict[str, Any] | None, extra_tk: str | None=None) -> dict[str, Any]:
		keys = LiteRecoveryCoordinator.consumed_turn_keys(prev)
		tk = str(extra_tk or '').strip()
		if tk and tk not in keys:
			keys.append(tk)
		return {'consumed_lite_turn_keys': keys} if keys else {}
	# @used-by :meth:`LiteRecoveryCoordinator.consumed_extra()`
	# @used-by :meth:`LiteRecoveryCoordinator.is_turn_key_eligible()`
	@staticmethod
	def consumed_turn_keys(circ: dict[str, Any] | None) -> list[str]:
		raw = circ.get('consumed_lite_turn_keys') if isinstance(circ, dict) else None
		return list(dict.fromkeys((str(k).strip() for k in (raw or ()) if str(k).strip())))
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	# @used-by :meth:`LiteRecoveryCoordinator.check_prepare_recovery()`
	# @used-by :meth:`LiteRecoveryCoordinator.check_write_recovery()`
	@staticmethod
	def find_eligible_turn_key(project_root: Path | str | None, parent_id: str | None, index: dict[str, Any], scope_key: str, *, bound_lite_turn_key: str | None=None) -> str | None:
		r: str | None = None
		if None is not bound_lite_turn_key:
			tk = str(bound_lite_turn_key).strip()
			if LiteRecoveryCoordinator.is_turn_key_eligible(index, scope_key, tk):
				r = tk
		elif None is not project_root and parent_id:
			eff_dir, latest = dfh_resolve_effective_turns_dir(project_root, parent_id)
			if isinstance(latest, dict) and 'open' == latest.get('status'):
				tk = str(latest.get('key') or '').strip()
				if LiteRecoveryCoordinator.is_turn_key_eligible(index, scope_key, tk):
					if None is not dfh_resolve_turn_lite_lease(eff_dir, parent_id, tk, allow_prepared=False, require_on_disk_turn=True):
						r = tk
		return r
	# @used-by :meth:`LiteRecoveryCoordinator.check_dispatch_recovery()`
	# @used-by :meth:`LiteRecoveryCoordinator.check_prepare_recovery()`
	# @used-by :meth:`LiteRecoveryCoordinator.check_write_recovery()`
	@staticmethod
	def format_half_open_guidance(scope_key: str, circ: dict[str, Any], *, action: str='prepare') -> str:
		pinned = str(circ.get('recovery_package_sha256') or '')[:16]
		if 'dispatch' == action:
			r = f'ARCH-THRASH-GATE: Scope "{scope_key}" is in HALF_OPEN recovery pinned to package {pinned}; dispatch only that pinned frozen recovery package and record its verdict.'
		elif 'write' == action:
			r = f'ARCH-THRASH-GATE: Editing is blocked while scope "{scope_key}" is in HALF_OPEN recovery pinned to package {pinned}; record the pinned recovery audit verdict before further edits.'
		else:
			r = f'ARCH-THRASH-GATE: Scope "{scope_key}" is in HALF_OPEN recovery pinned to package {pinned}; only idempotent re-prepare of that active recovery package is allowed until its verdict is recorded.'
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	# @used-by :meth:`LiteRecoveryCoordinator.check_dispatch_recovery()`
	# @used-by :meth:`LiteRecoveryCoordinator.check_prepare_recovery()`
	# @used-by :meth:`LiteRecoveryCoordinator.check_write_recovery()`
	@staticmethod
	def format_tripped_guidance(scope_key: str, circ: dict[str, Any], *, max_rej: int=2, max_ab: int=2, action: str='prepare', rel_path: str='') -> str:
		reason = str(circ.get('tripped_reason') or '')
		if 'write' == action:
			r = f'ARCH-THRASH-GATE: Editing "{rel_path}" is blocked because ThrashCircuitState == TRIPPED_LOCKED for scope "{scope_key}"; redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.'
		elif 'dispatch' == action:
			r = f'ARCH-THRASH-GATE: Cannot dispatch arch-auditor for scope "{scope_key}" while ThrashCircuitState == TRIPPED_LOCKED; run arch-abort-dispatch if a prior dispatch crashed, redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.'
		elif 'consecutive_aborted_dispatches' == reason:
			cnt = int(circ.get('consecutive_aborts') or (max_ab + 1))
			r = f'ARCH-THRASH-GATE: ThrashCircuitState == TRIPPED_LOCKED for scope "{scope_key}" after {cnt} consecutive aborted dispatches; stop retrying, redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.'
		elif 'half_open_recovery_aborted' == reason:
			r = f'ARCH-THRASH-GATE: ThrashCircuitState == TRIPPED_LOCKED for scope "{scope_key}" after HALF_OPEN recovery dispatch was aborted; stop retrying, save continuation.md and finalize with --blocked-report, or start a fresh turn.'
		else:
			cnt = int(circ.get('consecutive_rejections') or max_rej)
			r = f'ARCH-THRASH-GATE: ThrashCircuitState == TRIPPED_LOCKED for scope "{scope_key}" after {cnt} consecutive needs_changes verdicts; stop retrying, redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.'
		return r
	# @used-by :meth:`LiteRecoveryCoordinator.find_eligible_turn_key()`
	@staticmethod
	def is_turn_key_eligible(index: dict[str, Any], scope_key: str, turn_key: str | None) -> bool:
		tk = str(turn_key or '').strip()
		circuits = index.get('thrash_circuits') if isinstance(index, dict) else None
		circ = circuits.get(scope_key) if isinstance(circuits, dict) else None
		return bool(tk) and tk not in LiteRecoveryCoordinator.consumed_turn_keys(circ)
