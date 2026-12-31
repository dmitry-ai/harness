# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
# https://github.com/dmitry-ai/harness/issues/1602
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Core.lib.json_io import df_json_dict_load
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.lib.storage import dfh_replace_bytes
import json
# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
# https://github.com/dmitry-ai/harness/issues/1602
class IdleProbeCache:
	CACHE_FILE = 'idle-probe-cache.json'
	TTL_SECONDS = 60.0
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	# @used-by tests/221–240/236.py::T236::t13
	def __init__(self, turns_dir: Path, now_ts: float) -> None:
		self.__turns_dir = turns_dir
		self.__cache_path = turns_dir.parent / 'caches' / self.CACHE_FILE
		self.__now_ts = float(now_ts)
		self.__entries, self.__dirty = self.__read_live(turns_dir, self.__cache_path, self.__now_ts)
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	def apply_outcome(self, turn_key: str, hit: Mapping[str, Any] | None, miss: Mapping[str, Any] | None) -> None:
		if None is not hit:
			self.invalidate(turn_key)
		elif None is not miss:
			self.record_miss(miss)
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	# @used-by tests/221–240/236.py::T236::t13
	def flush(self) -> None:
		if self.__dirty:
			try:
				if not self.__entries:
					self.__cache_path.unlink(missing_ok=True)
				elif self.__turns_dir.is_dir():
					self.__cache_path.parent.mkdir(parents=True, exist_ok=True)
					raw = (json.dumps({'entries': self.__entries, 'version': 1}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8')
					dfh_replace_bytes(self.__cache_path, raw)
			except OSError:
				pass
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`IdleProbeCache.apply_outcome()`
	# @used-by :meth:`IdleProbeCache.record_miss()`
	def invalidate(self, turn_key: str) -> None:
		if turn_key and None is not self.__entries.pop(turn_key, None):
			self.__dirty = True
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	def is_fresh(self, turn_key: str) -> bool:
		rec = self.__entries.get(turn_key)
		r = False
		if isinstance(rec, dict) and self.__now_ts - float(rec.get('probed_at') or 0.0) < self.TTL_SECONDS:
			st_sig = self.__stat_sig(self.__turns_dir / f'{turn_key}.json')
			if None is not st_sig and rec.get('state_sig') == st_sig:
				cdb = str(rec.get('conv_db') or '').strip()
				r = (not cdb) or self.__stat_sig(Path(cdb)) == rec.get('conv_sig')
		return r
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`IdleProbeCache.apply_outcome()`
	# @used-by tests/221–240/236.py::T236::t13
	def record_miss(self, miss: Mapping[str, Any]) -> None:
		tk = str(miss.get('turn_key') or '')
		if LivenessProbe.STATE_IDLE_NO_COMPLETED != miss.get('reason'):
			self.invalidate(tk)
		elif tk and None is not (st_sig := self.__stat_sig(st_p := self.__turns_dir / f'{tk}.json')):
			cid = str(miss.get('conversation_id') or '').strip()
			rec: dict[str, Any] = {'probed_at': self.__now_ts, 'state_sig': st_sig}
			st = df_json_dict_load(st_p)
			be = str(st.get('native_backend') or '').strip() if isinstance(st, dict) else ''
			if be and cid and (cdb := Path(be) / 'conversations' / f'{cid}.db').is_file():
				rec['conv_db'], rec['conv_sig'] = (str(cdb), self.__stat_sig(cdb))
			self.__entries[tk] = rec
			self.__dirty = True
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`IdleProbeCache.__init__()`
	@classmethod
	def __read_live(cls, turns_dir: Path, cache_path: Path, now_ts: float) -> tuple[dict[str, Any], bool]:
		kept: dict[str, Any] = {}
		evicted = False
		if cache_path.is_file():
			raw = df_json_dict_load(cache_path)
			entries = raw.get('entries') if isinstance(raw, dict) and isinstance(raw.get('entries'), dict) else {}
			for tk, rec in entries.items():
				if isinstance(tk, str) and tk and isinstance(rec, dict) and now_ts - float(rec.get('probed_at') or 0.0) < cls.TTL_SECONDS and (turns_dir / f'{tk}.json').is_file():
					kept[tk] = rec
				else:
					evicted = True
		return (kept, evicted)
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`IdleProbeCache.is_fresh()`
	# @used-by :meth:`IdleProbeCache.record_miss()`
	@staticmethod
	def __stat_sig(path: Path) -> list[int] | None:
		try:
			st = path.stat()
			r: list[int] | None = [int(st.st_mtime_ns), int(st.st_size)]
		except OSError:
			r = None
		return r