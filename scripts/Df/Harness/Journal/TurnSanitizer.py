# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Core.lib.json_io import df_json_dict_load
# 2027-01-02
# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
# https://github.com/dmitry-ai/harness/issues/1684
from Df.Harness.Gc.RecyclableGcService import RecyclableGcService
# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
from Df.Harness.Git.GlobalIgnoreSyncer import GlobalIgnoreSyncer
from Df.Harness.Journal.LivenessProbe import LivenessProbe
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
from Df.Harness.Journal.ReservationPreservationPolicy import ReservationPreservationPolicy
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.journal_core import dfh_resolve_journal_dir
from Df.Harness.lib.journal_integrity_ops import _is_stale_released_conflict, dfh_acknowledged_sequence_gaps
from Df.Harness.lib.journal_records import dfh_completed_request_group_index, dfh_get_existing_step_ids
from Df.Harness.lib.journal_reservations import dfh_is_released_conflict, dfh_iter_turn_reservations, dfh_prune_stale_reservations_batch
from Df.Harness.lib.journal_sync_ops import dfh_rebuild_pending_index
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_project_paths
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import os
import shutil
import time
# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
class TurnSanitizer:
	MIN_TMP_AGE_SECONDS = 300.0
	__DEAD_CONFLICT_STATES = frozenset({LivenessProbe.STATE_IDLE_HAS_COMPLETED, LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.STATE_MISSING_OR_KILLED})
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	__DEAD_OPEN_STATES = frozenset({LivenessProbe.STATE_MISSING_OR_KILLED})
	__LIVENESS_PLATFORMS = frozenset({'antigravity', 'opencode'})
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_turn_sanitize()`
	# @used-by tests/1–20/10.py::T10::t1
	# @used-by tests/1–20/10.py::T10::t2
	# @used-by tests/1–20/10.py::T10::t3
	# @used-by tests/1–20/10.py::T10::t4
	# @used-by tests/1–20/10.py::T10::t5
	# @used-by tests/1–20/10.py::T10::t7
	# @used-by tests/1–20/10.py::T10::t8
	# @used-by tests/1–20/10.py::T10::t9
	# @used-by tests/221–240/236.py::T236::t11
	# @used-by tests/221–240/236.py::T236::t4
	# @used-by tests/221–240/236.py::T236::t9
	# @used-by tests/241–260/259.py::T259::t1
	def __init__(self, project_root: str | Path, *, min_age_hours: float=24.0, apply: bool=False, exclude_cids: Sequence[str]=(), journal_directory: Any=None, now_ts: float | None=None) -> None:
		self.__root = dfh_canonicalize_root_dir(Path(project_root), dfh_load_registry())
		self.__min_age_s = max(0.0, float(min_age_hours) * 3600.0)
		self.__apply = bool(apply)
		self.__excl = {str(c or '').strip().lower() for c in exclude_cids if str(c or '').strip()}
		self.__journal_directory = journal_directory
		self.__now = time.time() if None is now_ts else float(now_ts)
		# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
		self.__committed_cache: dict[Path, set[str]] = {}
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		self.__prune_idle = False
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__step_one_turn()`
	def __abandon_turn(self, turns_dir: Path, tk: str) -> tuple[bool, Path | None]:
		fp = turns_dir / f'{tk}.json'
		r: tuple[bool, Path | None] = (False, None)
		if fp.is_file() and (not os.path.islink(fp)):
			with dfh_locked(turns_dir / f'turn-{tk}.lock'):
				cur = df_json_dict_load(fp)
				# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
				# 2027-01-02
				# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
				# https://github.com/dmitry-ai/harness/issues/1684
				reason = self.__stale_turn_reason(cur) if isinstance(cur, dict) else None
				if None is not reason:
					t_jdir = dfh_resolve_journal_dir(self.__root, cur.get('journal')) if cur.get('journal') else None
					cur.update({'abandoned_at': datetime.fromtimestamp(self.__now, tz=timezone.utc).isoformat(), 'abandoned_reason': reason, 'status': 'abandoned'})
					# 2026-12-31
					# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
					# https://github.com/dmitry-ai/harness/issues/1586
					res_entry = dfh_iter_turn_reservations(t_jdir, include_released=True).get(tk) if None is not t_jdir else None
					ReservationPreservationPolicy.preserve_on_abandon(cur, res_entry)
					dfh_replace_bytes(fp, (json.dumps(cur, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
					RecyclableGcService.on_turn_abandoned(turns_dir, str(cur.get('conversation_id') or '').strip(), tk)
					r = (True, t_jdir)
		return r
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`TurnSanitizer.__liveness_stale_reason()`
	def __all_rids_committed(self, st: Mapping[str, Any]) -> bool:
		reqs = [req for req in (st.get('requests') or ()) if isinstance(req, Mapping)]
		rids = [rid for req in reqs if (rid := str(req.get('id') or '').strip())]
		if (not rids) or len(rids) != len(reqs):
			r = False
		else:
			jdir = dfh_resolve_journal_dir(self.__root, st.get('journal') or self.__journal_directory).resolve()
			if jdir not in self.__committed_cache:
				self.__committed_cache[jdir] = set(dfh_completed_request_group_index(jdir))
			committed = self.__committed_cache[jdir]
			r = all((rid in committed for rid in rids))
		return r
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__sidecar_is_stale()`
	def __child_sidecar_stale(self, obj: dict[str, Any], raw_cid: str) -> bool:
		# 2027-01-02
		# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1684
		raw_plat = obj.get('platform')
		plat = dfh_platform_adapter_name(raw_plat) if raw_plat else ('opencode' if raw_cid.startswith('ses_') else 'antigravity')
		if raw_cid and plat in self.__LIVENESS_PLATFORMS:
			probe_st = {'native_backend': obj.get('native_backend') or obj.get('backend'), 'platform': plat}
			r = LivenessProbe.classify_platform_liveness(probe_st, raw_cid) in self.__DEAD_CONFLICT_STATES
		else:
			r = True
		return r
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`TurnSanitizer.__stale_turn_reason()`
	def __liveness_stale_reason(self, status: str, st: dict[str, Any], cid: str) -> str | None:
		lv = LivenessProbe.classify_platform_liveness(st, cid)
		if 'conflict' == status:
			r: str | None = 'turn_sanitize_stale_conflict' if lv in self.__DEAD_CONFLICT_STATES else None
		elif lv in self.__DEAD_OPEN_STATES:
			r = 'turn_sanitize_stale_open'
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		elif self.__prune_idle and LivenessProbe.STATE_IDLE_NO_COMPLETED == lv:
			r = 'turn_sanitize_pruned_idle'
		elif LivenessProbe.STATE_IDLE_HAS_COMPLETED == lv and self.__all_rids_committed(st):
			r = 'turn_sanitize_already_committed'
		else:
			r = None
		return r
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.run()`
	def __process_active_contexts(self, turns_dir: Path, live_keys: set[str], live_cids: set[str]) -> list[str]:
		# 2027-01-02
		# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1684
		removed: list[str] = []
		pp = dfh_project_paths(self.__root, exact_root=True)
		v3_at = pp.temp_dir / 'active-turns' if getattr(pp, 'is_v3', False) else None
		cands = [*sorted(turns_dir.glob('*-active-context.json')), *(sorted(v3_at.glob('*.json')) if None is not v3_at and v3_at.is_dir() else ())]
		for fp in cands:
			if os.path.islink(fp) or (not fp.is_file()):
				continue
			if self.__sidecar_is_stale(fp, live_keys, live_cids):
				removed.append(fp.name)
				if self.__apply:
					fp.unlink(missing_ok=True)
		return removed
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.run()`
	def __process_expired_sidecars(self, turns_dir: Path, prot_keys: set[str], prot_cids: set[str]) -> list[str]:
		removed: list[str] = []
		cutoff, tmp_cutoff = (self.__now - self.__min_age_s, self.__now - max(self.MIN_TMP_AGE_SECONDS, self.__min_age_s))
		for entry in sorted(turns_dir.iterdir(), key=lambda p: p.name):
			spec = self.__expired_entry_spec(entry, prot_keys, prot_cids, cutoff, tmp_cutoff)
			if None is spec:
				continue
			try:
				expired = entry.stat().st_mtime <= spec[1]
			except OSError:
				expired = False
			if expired:
				removed.append(entry.name)
				if self.__apply:
					self.__remove_sidecar_entry(entry, expect_dir=spec[0])
		return removed
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__process_reservations()`
	def __process_journal_reservations(self, jdir: Path, turns_dir: Path, abandoned: set[str]) -> list[str]:
		# 2026-12-26 "Batch reservation pruning in TurnSanitizer and warm up T10.t2 imports": https://github.com/dmitry-ai/harness/issues/959
		entries = dfh_iter_turn_reservations(jdir, include_released=True)
		r: list[str] = []
		if entries:
			ctx: list[tuple[set[int], set[str], set[int]]] = []
			to_prune: dict[str, dict[str, Any]] = {}
			for tk, entry in sorted(entries.items()):
				if str(entry.get('conversation_id') or '').strip().lower() in self.__excl:
					continue
				if self.__should_prune_reservation(jdir, turns_dir, tk, entry, abandoned, ctx):
					to_prune[tk] = entry
			r = dfh_prune_stale_reservations_batch(jdir, to_prune, include_released=True) if self.__apply and to_prune else sorted(to_prune)
			# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
			# https://github.com/dmitry-ai/harness/issues/1602
			if self.__apply and r and abandoned:
				ReservationPreservationPolicy.acknowledge_pruned_turns(jdir, (tk for tk in r if tk in abandoned), to_prune, 'Auto-acknowledged interior steps from sanitized dead or pruned conversations')
		return r
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.run()`
	def __process_legacy_quota_cache(self, turns_dir: Path) -> bool:
		sc_dir = turns_dir / 'subagent-concurrency'
		fp = sc_dir / 'quota-cache.json'
		hit = False
		if sc_dir.is_dir() and fp.is_file() and (not os.path.islink(fp)):
			has_inst = any((p.is_file() and (not os.path.islink(p)) and 'quota-cache.json' != p.name for p in sc_dir.glob('quota-cache-*.json')))
			try:
				hit = has_inst and fp.stat().st_mtime <= self.__now - self.MIN_TMP_AGE_SECONDS
			except OSError:
				hit = False
		if hit and self.__apply:
			fp.unlink(missing_ok=True)
		return hit
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.run()`
	def __process_reservations(self, jdirs: list[Path], turns_dir: Path, abandoned: set[str]) -> list[str]:
		seen: set[Path] = set()
		pruned: set[str] = set()
		for jdir in jdirs:
			resolved = jdir.resolve()
			if resolved not in seen and resolved.is_dir():
				seen.add(resolved)
				pruned.update(self.__process_journal_reservations(resolved, turns_dir, abandoned))
		return sorted(pruned)
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.run()`
	def __process_turns(self, turns_dir: Path) -> tuple[list[str], set[str], set[str], list[Path]]:
		abandoned, live_keys, live_cids, extra_jdirs = ([], set(), set(), [])
		for fp in sorted(turns_dir.glob('*.json')):
			if fp.name.endswith(AUX_TURN_SUFFIXES) or os.path.islink(fp) or (not fp.is_file()):
				continue
			st = df_json_dict_load(fp)
			if not isinstance(st, dict):
				continue
			self.__step_one_turn(turns_dir, fp, st, abandoned, live_keys, live_cids, extra_jdirs)
		return (abandoned, live_keys, live_cids, extra_jdirs)
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__process_active_contexts()`
	def __sidecar_is_stale(self, fp: Path, live_keys: set[str], live_cids: set[str]) -> bool:
		# 2027-01-02
		# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1684
		obj = df_json_dict_load(fp)
		raw_cid = str((obj or {}).get('conversation_id') or (fp.name[:-len('-active-context.json')] if fp.name.endswith('-active-context.json') else fp.stem)).strip()
		cid = raw_cid.lower()
		if cid in self.__excl or cid in live_cids:
			r = False
		elif isinstance(obj, dict) and 'child' == str(obj.get('role') or '').strip().lower():
			r = self.__child_sidecar_stale(obj, raw_cid)
		elif isinstance(obj, dict) and self.__handoff_target_live(obj):
			r = False
		else:
			tk = str((obj or {}).get('turn_key') or '').strip()
			r = (not tk) or tk not in live_keys
		return r
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`TurnSanitizer.__abandon_turn()`
	# @used-by :meth:`TurnSanitizer.__step_one_turn()`
	def __stale_turn_reason(self, st: dict[str, Any]) -> str | None:
		status, cid = (str(st.get('status') or ''), str(st.get('conversation_id') or '').strip())
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		# 2027-01-02
		# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1684
		plat = dfh_platform_adapter_name(st.get('platform'))
		if status not in ('conflict', 'open') or cid.lower() in self.__excl:
			r: str | None = None
		elif cid and plat in self.__LIVENESS_PLATFORMS:
			r = self.__liveness_stale_reason(status, st, cid)
		elif cid and 'codex' == plat and 'open' == status:
			alive = ReservationPreservationPolicy.is_codex_session_alive(st, cid)
			r = 'turn_sanitize_stale_open' if False is alive else ('turn_sanitize_pruned_idle' if self.__prune_idle and True is alive else None)
		else:
			r = f'turn_sanitize_stale_{status}'
		return r
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__process_turns()`
	def __step_one_turn(self, turns_dir: Path, fp: Path, st: dict[str, Any], abandoned: list[str], live_keys: set[str], live_cids: set[str], extra_jdirs: list[Path]) -> None:
		tk, cid = (str(st.get('key') or fp.stem).strip(), str(st.get('conversation_id') or '').strip().lower())
		# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
		# 2027-01-02
		# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1684
		if None is not self.__stale_turn_reason(st):
			ok, t_jdir = self.__abandon_turn(turns_dir, tk) if self.__apply else (True, dfh_resolve_journal_dir(self.__root, st.get('journal')) if st.get('journal') else None)
			if not ok:
				self.__record_live(tk, cid, live_keys, live_cids)
			else:
				abandoned.append(tk)
				if None is not t_jdir:
					extra_jdirs.append(t_jdir)
		elif st.get('status') in ('conflict', 'open', 'prepared') or cid in self.__excl:
			self.__record_live(tk, cid, live_keys, live_cids)
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_turn_sanitize()`
	# @used-by tests/1–20/10.py::T10::t1
	# @used-by tests/1–20/10.py::T10::t2
	# @used-by tests/1–20/10.py::T10::t3
	# @used-by tests/1–20/10.py::T10::t4
	# @used-by tests/1–20/10.py::T10::t5
	# @used-by tests/1–20/10.py::T10::t7
	# @used-by tests/1–20/10.py::T10::t8
	# @used-by tests/1–20/10.py::T10::t9
	# @used-by tests/221–240/236.py::T236::t11
	# @used-by tests/221–240/236.py::T236::t4
	# @used-by tests/221–240/236.py::T236::t9
	# @used-by tests/241–260/259.py::T259::t1
	def run(self, *, prune_idle: bool=False) -> dict[str, Any]:
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		self.__prune_idle = bool(prune_idle)
		turns_fn = lambda r: dfh_project_paths(r, exact_root=True).turns_dir
		turns_dir, jdir = (turns_fn(self.__root), dfh_resolve_journal_dir(self.__root, self.__journal_directory))
		abandoned, live_keys, live_cids, extra_jdirs = self.__process_turns(turns_dir) if turns_dir.is_dir() else ([], set(), set(), [])
		pruned_res = self.__process_reservations([jdir, *extra_jdirs], turns_dir, set(abandoned))
		removed_ctx = self.__process_active_contexts(turns_dir, live_keys, live_cids) if turns_dir.is_dir() else []
		legacy_q = self.__process_legacy_quota_cache(turns_dir) if turns_dir.is_dir() else False
		expired_sc = self.__process_expired_sidecars(turns_dir, live_keys, live_cids | self.__excl) if turns_dir.is_dir() else []
		# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
		untracked = GlobalIgnoreSyncer.untrack_ignored_ephemeral(self.__root, subdir=turns_dir, apply=self.__apply) if turns_dir.is_dir() else []
		if self.__apply and turns_dir.is_dir():
			dfh_rebuild_pending_index(self.__root, folder_fn=turns_fn, read_fn=df_json_dict_load)
		return {'abandoned_turns': abandoned, 'applied': self.__apply, 'expired_sidecars': expired_sc, 'journal': str(jdir), 'legacy_quota_cache_removed': legacy_q, 'project': str(self.__root), 'pruned_reservations': pruned_res, 'removed_active_contexts': removed_ctx, 'untracked_ignored_files': untracked, 'valid': True}
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__process_expired_sidecars()`
	@classmethod
	def __expired_entry_spec(cls, entry: Path, prot_keys: set[str], prot_cids: set[str], cutoff: float, tmp_cutoff: float) -> tuple[bool, float] | None:
		name = entry.name
		r: tuple[bool, float] | None = None
		if not os.path.islink(entry):
			if name.endswith('-recovery') and entry.is_dir():
				r = (True, cutoff) if name[:-len('-recovery')] not in prot_keys else None
			elif name.endswith('-checkpoint-recovery.json') and entry.is_file():
				r = (False, cutoff) if name[:-len('-checkpoint-recovery.json')] not in prot_keys else None
			elif name.endswith('.tmp') and entry.is_file() and (not cls.__matches_protected_tmp(name, prot_keys | prot_cids)):
				r = (False, tmp_cutoff)
		return r
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__sidecar_is_stale()`
	@staticmethod
	def __handoff_target_live(obj: dict[str, Any]) -> bool:
		h_raw, tk = (str(obj.get('handoff_target_root') or '').strip(), str(obj.get('turn_key') or '').strip())
		r = False
		if h_raw and tk:
			try:
				t_fp = dfh_project_paths(Path(h_raw), exact_root=True).turns_dir / f'{tk}.json'
				if t_fp.is_file() and (not os.path.islink(t_fp)):
					t_st = df_json_dict_load(t_fp)
					r = (not isinstance(t_st, dict)) or t_st.get('status') not in ('abandoned', 'delivered', 'handed_off')
			except (OSError, ValueError):
				r = True
		return r
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__expired_entry_spec()`
	@staticmethod
	def __matches_protected_tmp(name: str, tokens: set[str]) -> bool:
		return any((name.startswith((f'{tok}-', f'{tok}.', f'.{tok}-', f'.{tok}.')) for tok in tokens if tok))
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__step_one_turn()`
	@staticmethod
	def __record_live(tk: str, cid: str, live_keys: set[str], live_cids: set[str]) -> None:
		live_keys.add(tk)
		if cid:
			live_cids.add(cid)
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# @used-by :meth:`TurnSanitizer.__process_expired_sidecars()`
	@staticmethod
	def __remove_sidecar_entry(entry: Path, *, expect_dir: bool) -> None:
		if not os.path.islink(entry):
			if expect_dir and entry.is_dir():
				shutil.rmtree(entry, ignore_errors=True)
			elif (not expect_dir) and entry.is_file():
				try:
					entry.unlink(missing_ok=True)
				except OSError:
					pass
	# 2026-12-26 "Batch reservation pruning in TurnSanitizer and warm up T10.t2 imports": https://github.com/dmitry-ai/harness/issues/959
	# @used-by :meth:`TurnSanitizer.__process_journal_reservations()`
	@staticmethod
	def __should_prune_reservation(jdir: Path, turns_dir: Path, tk: str, entry: dict[str, Any], abandoned: set[str], ctx: list[tuple[set[int], set[str], set[int]]]) -> bool:
		st_p = turns_dir / f'{tk}.json'
		st = df_json_dict_load(st_p) if st_p.is_file() else None
		if tk in abandoned or (not isinstance(st, dict)) or st.get('status') in ('abandoned', 'delivered', 'handed_off'):
			r = True
		elif not dfh_is_released_conflict(entry):
			r = False
		else:
			if not ctx:
				ctx.append((dfh_get_existing_step_ids(jdir), set(dfh_completed_request_group_index(jdir)), dfh_acknowledged_sequence_gaps(jdir)))
			r = _is_stale_released_conflict(st, entry, ctx[0][0], ctx[0][1], ctx[0][2])
		return r
