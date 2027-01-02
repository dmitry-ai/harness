# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.lib.path_resolve import dfh_var_value
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import hashlib
import json
import time
# 2026-12-29
# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
# https://github.com/dmitry-ai/harness/issues/1286
class ModelQuarantineStore:
	DEFAULT_TTL_S = 300.0
	FILENAME = 'control-plane-quarantine.json'
	MAX_ENTRIES = 64
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.__init__()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__audit_quarantine()`
	# @used-by tests/141–160/144.py::T144::t10
	# @used-by tests/141–160/144.py::T144::t11
	# @used-by tests/141–160/144.py::T144::t2
	# @used-by tests/141–160/144.py::T144::t3
	# @used-by tests/141–160/144.py::T144::t7
	# @used-by tests/141–160/144.py::T144::t8
	# @used-by tests/141–160/146.py::T146::t1
	# @used-by tests/141–160/146.py::T146::t2
	# @used-by tests/141–160/146.py::T146::t6
	# @used-by tests/141–160/146.py::T146::t7
	# @used-by tests/141–160/149.py::T149::t2
	# @used-by tests/141–160/149.py::T149::t3
	# @used-by tests/141–160/149.py::T149::t5
	def __init__(self, store_path: Path | str | None=None) -> None:
		self.__path = Path(store_path).resolve() if None is not store_path else self.__default_store_path()
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ModelQuarantineStore.load_active_quarantine()`
	# @used-by :meth:`ModelQuarantineStore.load_candidates()`
	# @used-by :meth:`ModelQuarantineStore.record_failure()`
	# @used-by :meth:`ModelQuarantineStore.save_candidates()`
	# @used-by :meth:`ModelQuarantineStore.snapshot()`
	def __read_doc(self) -> dict[str, Any]:
		r: dict[str, Any] = {'candidates': {}, 'quarantine': {}, 'schema_version': 1}
		if self.__path.is_file() and (not dfh_is_linked(self.__path)):
			try:
				parsed = json.loads(self.__path.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = {'candidates': dict(parsed.get('candidates') or {}) if isinstance(parsed.get('candidates'), Mapping) else {}, 'quarantine': dict(parsed.get('quarantine') or {}) if isinstance(parsed.get('quarantine'), Mapping) else {}, 'schema_version': 1}
			except (OSError, ValueError):
				pass
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ModelQuarantineStore.record_failure()`
	# @used-by :meth:`ModelQuarantineStore.save_candidates()`
	def __write_doc(self, doc: Mapping[str, Any]) -> None:
		if not dfh_is_linked(self.__path) and (not dfh_is_linked(self.__path.parent)):
			self.__path.parent.mkdir(parents=True, exist_ok=True)
			dfh_replace_bytes(self.__path, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.execute()`
	# @used-by tests/141–160/144.py::T144::t7
	# @used-by tests/141–160/144.py::T144::t8
	def load_active_quarantine(self, key: str, *, now: float | None=None) -> set[str]:
		ts = time.time() if None is now else float(now)
		slot = self.__read_doc()['quarantine'].get(key)
		return {str(mid) for mid, meta in slot.items() if isinstance(meta, Mapping) and ts < self.__safe_float(meta.get('cooldown_until'))} if isinstance(slot, Mapping) else set()
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by tests/141–160/144.py::T144::t10
	# @used-by tests/141–160/144.py::T144::t2
	# @used-by tests/141–160/144.py::T144::t8
	def load_candidates(self, key: str) -> list[str] | None:
		entry = self.__read_doc()['candidates'].get(key)
		raw = entry.get('model_ids') if isinstance(entry, Mapping) else None
		return [str(x) for x in raw] if isinstance(raw, list) else None
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.__run_candidates()`
	# @used-by tests/141–160/149.py::T149::t2
	# @used-by tests/141–160/149.py::T149::t5
	def record_failure(self, key: str, model_id: str, *, opts: Mapping[str, Any] | None=None) -> None:
		o = opts if isinstance(opts, Mapping) else {}
		ts = time.time() if None is o.get('now') else float(o['now'])
		ttl = max(1.0, float(o.get('ttl_seconds', self.DEFAULT_TTL_S)))
		try:
			self.__path.parent.mkdir(parents=True, exist_ok=True)
			with dfh_locked(self.__path.with_suffix('.lock'), timeout=2.0):
				doc = self.__read_doc()
				q_map = doc['quarantine']
				slot = dict(q_map.get(key)) if isinstance(q_map.get(key), Mapping) else {}
				slot[str(model_id)] = {'cooldown_until': ts + ttl, 'reason': str(o.get('reason') or '')[:200], 'recorded_at': ts}
				q_map[key] = slot
				self.__prune_map(q_map)
				self.__write_doc(doc)
		except (OSError, TimeoutError, ValueError):
			pass
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.resolve_candidates()`
	# @used-by tests/141–160/144.py::T144::t2
	# @used-by tests/141–160/144.py::T144::t8
	def save_candidates(self, key: str, model_ids: Sequence[str], *, now: float | None=None) -> None:
		ts = time.time() if None is now else float(now)
		try:
			self.__path.parent.mkdir(parents=True, exist_ok=True)
			with dfh_locked(self.__path.with_suffix('.lock'), timeout=2.0):
				doc = self.__read_doc()
				doc['candidates'][key] = {'model_ids': [str(x) for x in model_ids], 'updated_at': ts}
				self.__prune_map(doc['candidates'])
				self.__write_doc(doc)
		except (OSError, TimeoutError, ValueError):
			pass
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__audit_quarantine()`
	# @used-by tests/141–160/144.py::T144::t10
	# @used-by tests/141–160/144.py::T144::t11
	# @used-by tests/141–160/144.py::T144::t8
	def snapshot(self, *, now: float | None=None) -> dict[str, Any]:
		ts = time.time() if None is now else float(now)
		doc = self.__read_doc()
		active = {k: {mid: dict(meta) for mid, meta in slot.items() if isinstance(meta, Mapping) and ts < self.__safe_float(meta.get('cooldown_until'))} for k, slot in doc['quarantine'].items() if isinstance(slot, Mapping)}
		return {'active_quarantine': {k: v for k, v in active.items() if v}, 'cached_keys': sorted(doc['candidates']), 'store_path': self.__path.as_posix()}
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ModelQuarantineStore.__init__()`
	@classmethod
	def __default_store_path(cls) -> Path:
		# 2027-01-02
		# "Route Harness store paths and ModelQuarantineStore to V3 contours (Slice R1)":
		# https://github.com/dmitry-ai/harness/issues/1697
		base: Path | None = None
		for key in ('HARNESS_TEMP_DIR', 'HARNESS_DATA_DIR'):
			try:
				base = Path(dfh_var_value(key)).resolve()
				break
			except (KeyError, OSError, ValueError):
				continue
		return (base if None is not base else Path(__file__).resolve().parents[4] / 'data') / cls.FILENAME
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ModelQuarantineStore.__prune_map()`
	@classmethod
	def __entry_timestamp(cls, entry: Any) -> float:
		if not isinstance(entry, Mapping):
			r = 0.0
		elif 'updated_at' in entry:
			r = cls.__safe_float(entry.get('updated_at'))
		else:
			r = max((cls.__safe_float(v.get('recorded_at')) for v in entry.values() if isinstance(v, Mapping)), default=0.0)
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ModelQuarantineStore.record_failure()`
	# @used-by :meth:`ModelQuarantineStore.save_candidates()`
	@classmethod
	def __prune_map(cls, bucket: dict[str, Any]) -> None:
		while cls.MAX_ENTRIES < len(bucket):
			oldest = min(bucket, key=lambda k: (cls.__entry_timestamp(bucket[k]), k))
			bucket.pop(oldest, None)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ModelQuarantineStore.__entry_timestamp()`
	# @used-by :meth:`ModelQuarantineStore.load_active_quarantine()`
	# @used-by :meth:`ModelQuarantineStore.snapshot()`
	@staticmethod
	def __safe_float(raw: Any) -> float:
		try:
			r = 0.0 if isinstance(raw, bool) or None is raw else float(raw)
		except (TypeError, ValueError):
			r = 0.0
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.execute()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneGateway.ControlPlaneGateway.resolve_candidates()`
	# @used-by tests/141–160/144.py::T144::t10
	# @used-by tests/141–160/144.py::T144::t2
	# @used-by tests/141–160/144.py::T144::t7
	@staticmethod
	def build_key(instance_key: str, catalog_sha256: str, profile_name: str) -> str:
		return f"{str(instance_key or 'default').strip()}|{str(catalog_sha256 or '').strip()}|{str(profile_name or 'semantic_compiler').strip()}"
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.__build_run_cfg()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.extract()`
	# @used-by tests/141–160/144.py::T144::t2
	# @used-by tests/141–160/144.py::T144::t4
	@staticmethod
	def make_instance_key(*, pid: int | None=None, base_url: str='') -> str:
		if isinstance(pid, int) and (not isinstance(pid, bool)) and 0 < pid:
			r = f'pid:{pid}'
		elif str(base_url or '').strip():
			r = f"url:{hashlib.sha256(str(base_url).strip().lower().encode('utf-8')).hexdigest()[:12]}"
		else:
			r = 'default'
		return r