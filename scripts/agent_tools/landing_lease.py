# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.LandingLease import DEFAULT_POLL_SECONDS, DEFAULT_TTL_SECONDS, LandingLease
from Df.Harness.lib.process import dfh_pid_is_alive
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__browser_lease_alive()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__named_lease_alive()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__read_waiter()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.read_live_slots()`
def _pid_is_alive(pid: int) -> bool:
	return dfh_pid_is_alive(pid)
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_land_acquire()`
def acquire_lease(repo: Path | str, owner: str | None=None, *, wait: bool=False, timeout: float=600.0, ttl: float=DEFAULT_TTL_SECONDS, poll_interval: float=DEFAULT_POLL_SECONDS, pid: int | None=None, leases_dir: Path | None=None) -> dict:
	return LandingLease(repo, owner, leases_dir=leases_dir).acquire(wait=wait, timeout=timeout, ttl=ttl, poll_interval=poll_interval, pid=pid)
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_land_status()`
def lease_status(repo: Path | str, *, leases_dir: Path | None=None) -> dict:
	return LandingLease(repo, leases_dir=leases_dir).status()
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_land_release()`
def release_lease(repo: Path | str, owner: str | None=None, *, force: bool=False, leases_dir: Path | None=None) -> dict:
	return LandingLease(repo, owner, leases_dir=leases_dir).release(force=force)
