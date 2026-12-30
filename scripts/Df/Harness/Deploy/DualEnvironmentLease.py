# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Git.LandingLease import DEFAULT_POLL_SECONDS, DEFAULT_TTL_SECONDS, LandingLease
from agent_tools.storage import locked, replace_bytes
import hashlib
import json
import time
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class DualEnvironmentLease:
	__ALLOWED_ENV_CHARS = frozenset('abcdefghijklmnopqrstuvwxyz0123456789._-')
	__ALLOWED_KINDS = frozenset({'local', 'remote'})
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__init__()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by :meth:`DualEnvironmentLease.for_emergency()`
	# @used-by tests/101–120/117.py::T117::t3
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/101–120/118.py::T118::t9
	# @used-by tests/1–20/7.py::T7::t11
	# @used-by tests/1–20/7.py::T7::t3
	def __init__(self, leases_dir: Path | str, *, allow_quarantined: bool=False) -> None:
		self.__dir = Path(leases_dir).resolve()
		# 2026-12-28
		# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
		# https://github.com/dmitry-ai/harness/issues/1179
		self.__allow_quarantined = bool(allow_quarantined)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DualEnvironmentLease.__try_acquire_locked()`
	# @used-by :meth:`DualEnvironmentLease.acquire()`
	# @used-by :meth:`DualEnvironmentLease.clear_quarantine()`
	# @used-by :meth:`DualEnvironmentLease.quarantine()`
	# @used-by :meth:`DualEnvironmentLease.release()`
	def __guard_lock_file(self, env_name: str) -> Path:
		key = self.__env_key(env_name)
		digest = hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]
		p = self.__dir / 'quarantine' / f'{key}-{digest}.guard.lock'
		p.parent.mkdir(parents=True, exist_ok=True)
		return p
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DualEnvironmentLease.__try_acquire_locked()`
	# @used-by :meth:`DualEnvironmentLease.acquire()`
	# @used-by :meth:`DualEnvironmentLease.clear_quarantine()`
	# @used-by :meth:`DualEnvironmentLease.release()`
	# @used-by :meth:`DualEnvironmentLease.status()`
	def __lease_for(self, env_name: str, owner: str | None=None, *, env_kind: str | None=None) -> LandingLease:
		key = self.__env_key(env_name)
		bucket = self.__bucket_for(key, env_kind)
		digest = hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]
		return LandingLease(self.__dir / 'targets' / f'{bucket}-{digest}', owner, leases_dir=self.__dir / bucket)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DualEnvironmentLease.__read_quarantine()`
	# @used-by :meth:`DualEnvironmentLease.clear_quarantine()`
	# @used-by :meth:`DualEnvironmentLease.quarantine()`
	def __quarantine_file(self, env_name: str) -> Path:
		key = self.__env_key(env_name)
		digest = hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]
		return self.__dir / 'quarantine' / f'{key}-{digest}.json'
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DualEnvironmentLease.__try_acquire_locked()`
	# @used-by :meth:`DualEnvironmentLease.release()`
	# @used-by :meth:`DualEnvironmentLease.status()`
	def __read_quarantine(self, env_name: str) -> dict[str, Any] | None:
		qfile = self.__quarantine_file(env_name)
		r: dict[str, Any] | None = None
		if qfile.is_file():
			try:
				doc = json.loads(qfile.read_text(encoding='utf-8'))
				r = doc if isinstance(doc, dict) and 'QUARANTINED' == doc.get('state') else None
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DualEnvironmentLease.acquire()`
	def __try_acquire_locked(self, env_name: str, *, owner: str | None, env_kind: str | None, ttl: float, pid: int | None, keep_queued: bool) -> dict[str, Any]:
		lease = self.__lease_for(env_name, owner, env_kind=env_kind)
		with locked(self.__guard_lock_file(env_name)):
			q = self.__read_quarantine(env_name)
			# 2026-12-28
			# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
			# https://github.com/dmitry-ai/harness/issues/1179
			if None is not q and (not self.__allow_quarantined):
				lease.release()
				r: dict[str, Any] = {'acquired': False, 'env': env_name, 'errors': [f"ENV_LEASE_QUARANTINED: environment {env_name!r} is quarantined ({q.get('reason')}); verify remote worker exited and run clear_quarantine"], 'quarantine': q, 'quarantined': True, 'retryable': False, 'valid': False}
			else:
				res = lease.acquire(wait=False, ttl=ttl, pid=pid)
				if (not keep_queued) and (not res['acquired']):
					lease.release()
				r = {**res, 'env': env_name, 'quarantine': q, 'quarantine_bypassed': None is not q, 'quarantined': False, 'retryable': not res['acquired']}
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__run_locked()`
	# @used-by tests/101–120/117.py::T117::t3
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t11
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t3
	def acquire(self, env_name: str, *, owner: str | None=None, env_kind: str | None=None, wait: bool=False, timeout: float=600.0, ttl: float=DEFAULT_TTL_SECONDS, poll_interval: float=DEFAULT_POLL_SECONDS, pid: int | None=None) -> dict[str, Any]:
		deadline = time.monotonic() + max(0.0, float(timeout))
		res = self.__try_acquire_locked(env_name, owner=owner, env_kind=env_kind, ttl=ttl, pid=pid, keep_queued=wait)
		while wait and (not res['acquired']) and (not res['quarantined']):
			rem = deadline - time.monotonic()
			if 0 >= rem:
				with locked(self.__guard_lock_file(env_name)):
					self.__lease_for(env_name, owner, env_kind=env_kind).release()
				res = {**res, 'timed_out': True}
				break
			time.sleep(min(max(0.005, float(poll_interval)), rem))
			res = self.__try_acquire_locked(env_name, owner=owner, env_kind=env_kind, ttl=ttl, pid=pid, keep_queued=True)
		return res
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__finalize_verified_lease()`
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t3
	# @used-by tests/1–20/7.py::T7::t8
	def clear_quarantine(self, env_name: str, *, reason: str, force: bool=False, env_kind: str | None=None) -> dict[str, Any]:
		clean_reason = str(reason or '').strip()
		if not force or (not clean_reason):
			r: dict[str, Any] = {'cleared': False, 'env': env_name, 'errors': ['QUARANTINE_CLEAR_REQUIRES_FORCE: specify force=True and non-empty verification reason'], 'valid': False}
		else:
			qfile = self.__quarantine_file(env_name)
			with locked(self.__guard_lock_file(env_name)):
				existed = qfile.is_file()
				qfile.unlink(missing_ok=True)
				self.__lease_for(env_name, env_kind=env_kind).release(force=True)
			r = {'cleared': existed, 'env': env_name, 'reason': clean_reason, 'valid': True}
		return r
	# 2026-12-28
	# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
	# https://github.com/dmitry-ai/harness/issues/1179
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__run_locked()`
	# @used-by tests/101–120/117.py::T117::t3
	def for_emergency(self) -> DualEnvironmentLease:
		return DualEnvironmentLease(self.__dir, allow_quarantined=True)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__finalize_failed_verify()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__handle_exec_failure()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__quarantine_timeout()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__run_rollback_checked()`
	# @used-by tests/101–120/117.py::T117::t3
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/101–120/118.py::T118::t9
	# @used-by tests/1–20/15.py::T15::_warm_deploy
	# @used-by tests/1–20/15.py::T15::t18
	# @used-by tests/1–20/17.py::T17::t4
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t3
	def quarantine(self, env_name: str, *, owner: str, reason: str, metadata: Mapping[str, Any] | None=None) -> dict[str, Any]:
		qfile = self.__quarantine_file(env_name)
		doc: dict[str, Any] = {'env': env_name, 'metadata': dict(metadata or {}), 'owner': str(owner or ''), 'quarantined_at': datetime.now(timezone.utc).isoformat(), 'reason': str(reason or 'SSH timeout'), 'schema_version': 1, 'state': 'QUARANTINED'}
		with locked(self.__guard_lock_file(env_name)):
			replace_bytes(qfile, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return doc
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__finalize_verified_lease()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__run_locked()`
	# @used-by tests/101–120/117.py::T117::t3
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t3
	def release(self, env_name: str, *, owner: str | None=None, force: bool=False, env_kind: str | None=None) -> dict[str, Any]:
		with locked(self.__guard_lock_file(env_name)):
			q = self.__read_quarantine(env_name)
			# 2026-12-28
			# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
			# https://github.com/dmitry-ai/harness/issues/1179
			if None is not q and (not self.__allow_quarantined):
				r: dict[str, Any] = {'env': env_name, 'errors': [f"ENV_LEASE_QUARANTINED: refusing to release quarantined environment {env_name!r}; run clear_quarantine with verification reason"], 'quarantine': q, 'quarantined': True, 'released': False, 'valid': False}
			else:
				rel = self.__lease_for(env_name, owner, env_kind=env_kind).release(force=force)
				r = {**rel, 'env': env_name, 'quarantine': q, 'quarantine_bypassed': None is not q, 'quarantined': False}
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__check_lease_preconditions()`
	# @used-by tests/101–120/117.py::T117::t3
	# @used-by tests/101–120/118.py::T118::t9
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/21–40/30.py::T30::t15
	def status(self, env_name: str, *, env_kind: str | None=None) -> dict[str, Any]:
		st = self.__lease_for(env_name, env_kind=env_kind).status()
		q = self.__read_quarantine(env_name)
		return {**st, 'env': env_name, 'free': bool(st.get('free')) and None is q, 'quarantine': q, 'quarantined': None is not q}
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DualEnvironmentLease.__lease_for()`
	@classmethod
	def __bucket_for(cls, key: str, env_kind: str | None) -> str:
		if None is env_kind:
			r = 'local' if 'local' == key else 'remote'
		else:
			norm = str(env_kind).strip().lower()
			if norm not in cls.__ALLOWED_KINDS:
				raise ValueError(f'Invalid env_kind {env_kind!r}; expected local or remote')
			r = norm
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`DualEnvironmentLease.__guard_lock_file()`
	# @used-by :meth:`DualEnvironmentLease.__lease_for()`
	# @used-by :meth:`DualEnvironmentLease.__quarantine_file()`
	@classmethod
	def __env_key(cls, env_name: str) -> str:
		clean = str(env_name or '').strip().lower()
		if not clean or '..' in clean or not all((ch in cls.__ALLOWED_ENV_CHARS for ch in clean)):
			raise ValueError(f'Unsafe environment name for lease operations: {env_name!r}')
		return clean