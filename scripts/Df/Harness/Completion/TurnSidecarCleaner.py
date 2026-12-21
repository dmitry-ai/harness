# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
import json
import os
import shutil
import time
class TurnSidecarCleaner:
	DEFAULT_TTL_HOURS = 72.0
	__SKIP_STATE_SUFFIXES = ('-active-context.json', '-budget.json', '-checkpoint-recovery.json', '-trace-index.json')
	# @used-by :meth:`TurnSidecarCleaner.cleanup_turn_sidecars()`
	@classmethod
	def __cleanup_turn_tmps(cls, folder: Path, key: str) -> int:
		removed = 0
		try:
			entries = sorted(folder.iterdir(), key=lambda p: p.name)
		except OSError:
			entries = []
		for entry in entries:
			name = entry.name
			if name.endswith('.tmp') and cls.__matches_tmp_key(name, key) and cls.__remove_entry(entry, expect_dir=False):
				removed += 1
		return removed
	# @used-by :meth:`TurnSidecarCleaner.__should_prune_entry()`
	@classmethod
	def __is_open_tmp(cls, name: str, open_keys: set[str]) -> bool:
		return any((cls.__matches_tmp_key(name, k) for k in open_keys))
	# @used-by :meth:`TurnSidecarCleaner.__cleanup_turn_tmps()`
	# @used-by :meth:`TurnSidecarCleaner.__is_open_tmp()`
	@staticmethod
	def __matches_tmp_key(name: str, key: str) -> bool:
		return bool(key) and name.startswith((f'{key}-', f'{key}.', f'.{key}-', f'.{key}.'))
	# @used-by :meth:`TurnSidecarCleaner.prune_expired_sidecars()`
	@classmethod
	def __open_turn_keys(cls, folder: Path) -> set[str]:
		keys: set[str] = set()
		try:
			entries = sorted(folder.iterdir(), key=lambda p: p.name)
		except OSError:
			entries = []
		for entry in entries:
			name = entry.name
			if (not name.endswith('.json')) or any((name.endswith(s) for s in cls.__SKIP_STATE_SUFFIXES)) or os.path.islink(entry) or (not entry.is_file()):
				continue
			try:
				data = json.loads(entry.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and 'open' == data.get('status'):
				keys.add(entry.stem)
				raw_k = str(data.get('key') or '').strip()
				if raw_k:
					keys.add(raw_k)
		return keys
	# @used-by :meth:`TurnSidecarCleaner.__cleanup_turn_tmps()`
	# @used-by :meth:`TurnSidecarCleaner.cleanup_turn_sidecars()`
	# @used-by :meth:`TurnSidecarCleaner.prune_expired_sidecars()`
	@staticmethod
	def __remove_entry(entry: Path, *, expect_dir: bool) -> bool:
		r = False
		if not os.path.islink(entry):
			if expect_dir and entry.is_dir():
				shutil.rmtree(entry, ignore_errors=True)
				r = not entry.exists()
			elif (not expect_dir) and entry.is_file():
				try:
					entry.unlink()
					r = True
				except OSError:
					r = False
		return r
	# @used-by :meth:`TurnSidecarCleaner.prune_expired_sidecars()`
	@classmethod
	def __should_prune_entry(cls, entry: Path, open_keys: set[str], cutoff_ts: float) -> bool:
		name, r = (entry.name, False)
		if not os.path.islink(entry):
			if name.endswith('-recovery') and entry.is_dir():
				cand = name[:-len('-recovery')] not in open_keys
			elif name.endswith('-checkpoint-recovery.json') and entry.is_file():
				cand = name[:-len('-checkpoint-recovery.json')] not in open_keys
			elif name.endswith('.tmp') and entry.is_file():
				cand = not cls.__is_open_tmp(name, open_keys)
			else:
				cand = False
			if cand:
				try:
					r = entry.stat().st_mtime <= cutoff_ts
				except OSError:
					r = False
		return r
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__prune_delivered_checkpoint_recovery()`
	# @used-by :meth:`TurnSidecarCleaner.on_turn_abandoned()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_01_turn_sidecar_cleaner_removes_recovery_checkpoint_and_tmp_and_skips_symlinks()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_10_daemon_quota_client_http_exception_and_sidecar_cleaner_delimiter_and_reconciler_ttl()`
	@classmethod
	def cleanup_turn_sidecars(cls, turns_dir: Path, turn_key: str) -> dict[str, int]:
		folder, key = (Path(turns_dir), str(turn_key or '').strip())
		r = {'checkpoint_files': 0, 'recovery_dirs': 0, 'tmp_files': 0}
		if key and folder.is_dir():
			if cls.__remove_entry(folder / f'{key}-recovery', expect_dir=True):
				r['recovery_dirs'] = 1
			if cls.__remove_entry(folder / f'{key}-checkpoint-recovery.json', expect_dir=False):
				r['checkpoint_files'] = 1
			r['tmp_files'] = cls.__cleanup_turn_tmps(folder, key)
		return r
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__mark_one_turn_abandoned()`
	@classmethod
	def on_turn_abandoned(cls, turns_dir: Path, cid: str, turn_key: str) -> None:
		clean_cid = str(cid or '').strip()
		if clean_cid:
			ActiveTurnPointer.clear_if_turn_key(turns_dir, clean_cid, turn_key)
		cls.cleanup_turn_sidecars(turns_dir, turn_key)
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__prune_delivered_checkpoint_recovery()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_02_turn_sidecar_cleaner_prune_expired_respects_ttl_and_protects_open_turns()`
	@classmethod
	def prune_expired_sidecars(cls, turns_dir: Path, *, ttl_hours: float=72.0, now_ts: float | None=None) -> list[str]:
		folder = Path(turns_dir)
		removed: list[str] = []
		if folder.is_dir():
			cutoff = (time.time() if None is now_ts else float(now_ts)) - float(ttl_hours) * 3600.0
			open_keys = cls.__open_turn_keys(folder)
			try:
				entries = sorted(folder.iterdir(), key=lambda p: p.name)
			except OSError:
				entries = []
			for entry in entries:
				if cls.__should_prune_entry(entry, open_keys, cutoff) and cls.__remove_entry(entry, expect_dir=entry.is_dir()):
					removed.append(entry.name)
		return removed