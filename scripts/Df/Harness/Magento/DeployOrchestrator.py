# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add serialized Magento build and deploy CLI orchestrator":
# https://github.com/dmitry-ai/harness/issues/781
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from Df.Harness.Magento.DeployConfig import DeployConfig
from Df.Harness.Magento.DeployGuard import DeployGuard
from Df.Harness.Magento.DeployPlanBuilder import DeployPlanBuilder
from Df.Harness.Magento.DeployStateStore import DeployStateStore
import os
import shutil
import ssl
import subprocess
import time
_LOOPBACK_HOSTS = frozenset({'127.0.0.1', '::1', 'localhost', 'localhost.com'})
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_PHP_ERROR_MARKERS = ('Fatal error:', 'Parse error:', 'Uncaught Error', 'Warning</b>:', 'Notice</b>:', 'Exception #0', 'Failed to open stream', '503 Service Temporarily Unavailable')
class DeployOrchestrator:
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_deploy()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_deploy_lease()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_verify_local()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_06_orchestrator_local_cleanup_preserves_htaccess_verify_and_remote_execution()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_15_default_runner_executes_real_local_and_remote_stdin_subprocesses()`
	def __init__(self, project: Path | str, *, runner_fn: Callable[..., Any] | None=None, probe_fn: Callable[[str, float], dict[str, Any]] | None=None, ssh_target: str | None=None, remote_dir: str | None=None, remote_script: str | None=None, local_url: str | None=None, locales: Sequence[str]=(), themes: Sequence[Any]=(), composer_args: Sequence[str]=(), lock_wait_seconds: int | None=None) -> None:
		self.__cfg = DeployConfig.load(project, ssh_target=ssh_target, remote_dir=remote_dir, remote_script=remote_script, local_url=local_url, locales=locales, themes=themes, composer_args=composer_args, lock_wait_seconds=lock_wait_seconds)
		self.__store = DeployStateStore(self.__cfg)
		self.__guard = DeployGuard(self.__cfg, self.__store)
		self.__runner = runner_fn if None is not runner_fn else self.__default_runner
		self.__probe = probe_fn if None is not probe_fn else self.__default_probe
	# @used-by :meth:`DeployOrchestrator.__execute_local_steps()`
	def __clean_local_paths(self, rel_paths: Sequence[str]) -> list[str]:
		base = self.__cfg.magento_root.resolve()
		removed: list[str] = []
		for rel in rel_paths:
			wildcard = rel.endswith('/*')
			target = (base / (rel[:-2] if wildcard else rel)).resolve()
			if not target.is_relative_to(base) or target == base:
				raise ValueError(f'Refusing to clean path outside Magento root: {rel}')
			if wildcard and target.is_dir():
				for child in sorted(target.iterdir(), key=lambda p: p.name):
					if not child.name.startswith('.'):
						self.__rm_entry(child)
						removed.append(child.relative_to(base).as_posix())
			elif (not wildcard) and target.exists():
				self.__rm_entry(target)
				removed.append(target.relative_to(base).as_posix())
		return removed
	# @used-by :meth:`DeployOrchestrator.verify_local()`
	def __collect_verify_targets(self, urls: Sequence[str], asset_urls: Sequence[str]) -> list[str]:
		base = [str(u).strip() for u in urls if str(u).strip()]
		if not base and self.__cfg.local_url:
			base = [self.__cfg.local_url]
		assets = [str(a).strip() for a in asset_urls if str(a).strip()]
		return list(dict.fromkeys([*base, *assets]))
	# @used-by :meth:`DeployOrchestrator.__init__()`
	@classmethod
	def __default_probe(cls, url: str, timeout: float) -> dict[str, Any]:
		host = (urlparse(url).hostname or '').lower()
		ctx = ssl._create_unverified_context() if url.lower().startswith('https://') and host in _LOOPBACK_HOSTS else None
		req = Request(url, headers={'User-Agent': 'Harness-Magento-Verify/1.0'})
		status, body, errors = (0, '', [])
		try:
			with urlopen(req, timeout=timeout, context=ctx) as resp:
				status, body = (int(getattr(resp, 'status', 200)), resp.read(262144).decode('utf-8', errors='replace'))
		except HTTPError as exc:
			status, errors = (int(exc.code), [f'HTTP_STATUS: {url} returned HTTP {exc.code}'])
		except (OSError, URLError) as exc:
			errors = [f'HTTP_CONNECT_ERROR: {url} failed ({exc})']
		errors.extend(cls.__probe_body_errors(url, status, body))
		return {'bytes': len(body.encode('utf-8')), 'errors': errors, 'ok': 200 == status and (not errors), 'status': status, 'url': url}
	# @used-by :meth:`DeployOrchestrator.__init__()`
	@staticmethod
	def __default_runner(argv: list[str], *, cwd: Path | None=None, input_text: str | None=None, timeout: float=600.0) -> subprocess.CompletedProcess[str]:
		kw: dict[str, Any] = {'capture_output': True, 'check': False, 'creationflags': _NO_WINDOW, 'cwd': str(cwd) if None is not cwd else None, 'encoding': 'utf-8', 'errors': 'replace', 'text': True, 'timeout': timeout}
		if None is not input_text:
			r = subprocess.run(argv, input=input_text, **kw)
		else:
			r = subprocess.run(argv, stdin=subprocess.DEVNULL, **kw)
		return r
	# @used-by :meth:`DeployOrchestrator.__run_local_locked()`
	def __execute_local_steps(self, plan: Mapping[str, Any], owner: str, ttl: float, timeout: float, pid: int) -> tuple[bool, list[dict[str, Any]], int]:
		results: list[dict[str, Any]] = []
		ok, last_rc = (True, 0)
		for step in plan.get('steps') or ():
			hb = self.__store.acquire_lease('local', owner=owner, wait=False, ttl=ttl, pid=pid)
			if not hb['acquired']:
				results.append({'error': 'LOCAL_LEASE_LOST: lost local Magento lease during build', 'name': 'lease_heartbeat', 'ok': False})
				ok, last_rc = (False, 2)
				break
			t0 = time.monotonic()
			if 'clean' == step['kind']:
				results.append({'duration_seconds': round(time.monotonic() - t0, 3), 'name': step['name'], 'ok': True, 'removed': self.__clean_local_paths(step['paths'])})
			else:
				ok, last_rc = self.__run_local_cmd_step(step, timeout, results, t0)
				if not ok:
					break
		return (ok, results, last_rc)
	# @used-by :meth:`DeployOrchestrator.__run_local_locked()`
	def __finalize_local_run(self, plan: Mapping[str, Any], lease: Mapping[str, Any], ok: bool, steps: list[dict[str, Any]], rc: int, *, ver_res: dict[str, Any] | None, hold_lease: bool, conversation_id: str, owner: str, explicit_owner: str | None) -> tuple[dict[str, Any], bool]:
		ver_failed = None is not ver_res and (not ver_res['valid'])
		lease_lost = (not ok) and bool(steps) and 'lease_heartbeat' == steps[-1].get('name')
		final_ok = ok and (not ver_failed)
		keep_held = bool(final_ok and hold_lease and (conversation_id or explicit_owner))
		if keep_held and conversation_id and (not explicit_owner):
			self.__store.record_local_hold(conversation_id, owner)
		errs = [] if final_ok else (['LOCAL_LEASE_LOST: lost local Magento lease during build'] if lease_lost else (list(ver_res['errors']) if ver_failed and None is not ver_res else [f'LOCAL_STEP_FAILED: local Magento step exited with code {rc}']))
		exit_code = 0 if final_ok else (2 if ver_failed or lease_lost else 1)
		return ({'env': 'local', 'errors': errs, 'exit_code': exit_code, 'lease': lease, 'lease_held': keep_held, 'plan': plan, 'retryable': False, 'steps': steps, 'valid': final_ok, 'verification': ver_res}, keep_held)
	# @used-by :meth:`DeployOrchestrator.__run_remote_locked()`
	def __finish_remote_ssh(self, plan: Mapping[str, Any], git_state: Mapping[str, Any], modules: Sequence[tuple[str, str]], *, lease: Mapping[str, Any], owner: str, conversation_id: str, timeout: float) -> dict[str, Any]:
		t0 = time.monotonic()
		rc, stdout_t, stderr_t, timed_out = self.__invoke_remote_ssh(plan, timeout)
		ok, retryable = (0 == rc, timed_out or 75 == rc)
		receipt = self.__store.save_remote_deploy_receipt(git_state, mode=str(plan['mode']), modules=modules, composer_mode=str(plan['composer_mode']), exit_code=rc, valid=ok, conversation_id=conversation_id, owner=owner)
		errs = [] if ok else ([f'REMOTE_SSH_TIMEOUT: {stderr_t}'] if timed_out else (['REMOTE_LOCK_BUSY: remote flock timed out with exit code 75'] if 75 == rc else [f'REMOTE_DEPLOY_FAILED: SSH deploy exited with code {rc}; verify remote maintenance status before retrying']))
		return {'duration_seconds': round(time.monotonic() - t0, 3), 'env': 'remote', 'errors': errs, 'exit_code': 0 if ok else (2 if retryable else 1), 'lease': lease, 'maintenance_may_be_active': (not ok) and (75 != rc), 'plan': plan, 'receipt': receipt, 'retryable': retryable, 'stderr_tail': stderr_t, 'stdout_tail': stdout_t, 'timed_out': timed_out, 'valid': ok}
	# @used-by :meth:`DeployOrchestrator.__finish_remote_ssh()`
	def __invoke_remote_ssh(self, plan: Mapping[str, Any], timeout: float) -> tuple[int, str, str, bool]:
		try:
			proc = self.__runner(list(plan['ssh_argv']), cwd=self.__cfg.project_root, input_text=plan['remote_script'] or None, timeout=timeout)
			r = (int(proc.returncode), str(proc.stdout or '')[-4000:], str(proc.stderr or '')[-4000:], False)
		except subprocess.TimeoutExpired as exc:
			r = (124, str(exc.stdout or '')[-4000:], f'SSH command timed out after {timeout}s; remote flock worker may still be finishing', True)
		return r
	# @used-by :meth:`DeployOrchestrator.lease_action()`
	def __lease_acquire(self, env_name: str, *, explicit_owner: str | None, cid: str, wait: bool, timeout: float, ttl: float, poll_interval: float, pid: int | None) -> dict[str, Any]:
		if not (explicit_owner or cid):
			r: dict[str, Any] = {'acquired': False, 'errors': ['LEASE_OWNER_REQUIRED: pass --owner or --conversation to acquire a releasable lease'], 'valid': False}
		elif (not explicit_owner) and self.__store.is_same_conversation_hold(env_name, cid):
			r = {'acquired': False, 'errors': [f'SELF_HOLD_ACTIVE: conversation already holds {env_name} Magento lease; release it before re-acquiring'], 'valid': False}
		else:
			eff_owner = DeployStateStore.execution_owner(cid, explicit_owner=explicit_owner)
			eff_pid = self.__store.resolve_hold_pid(pid)
			r = self.__store.acquire_lease(env_name, owner=eff_owner, wait=wait, timeout=timeout, ttl=ttl, poll_interval=poll_interval, pid=eff_pid)
			if r['acquired'] and (not explicit_owner) and cid:
				self.__store.record_hold(env_name, cid, eff_owner)
		return r
	# @used-by :meth:`DeployOrchestrator.__maybe_release_local()`
	# @used-by :meth:`DeployOrchestrator.lease_action()`
	def __lease_release(self, env_name: str, *, explicit_owner: str | None, cid: str, force: bool) -> dict[str, Any]:
		if explicit_owner:
			r = self.__store.release_lease(env_name, owner=explicit_owner, force=force)
		elif cid:
			r = self.__store.release_hold(env_name, cid, force=force)
		elif force:
			r = self.__store.release_lease(env_name, force=True)
		else:
			r = {'errors': ['LEASE_OWNER_REQUIRED: pass --owner, --conversation, or --force to release a lease'], 'released': False, 'valid': False}
		if (not r.get('released')) and (not self.__store.lease_status(env_name)['free']):
			r = {**r, 'errors': list(r.get('errors') or (f'LEASE_OWNER_MISMATCH: active {env_name} lease is held by another owner',)), 'valid': False}
		return r
	# @used-by :meth:`DeployOrchestrator.verify_local()`
	def __maybe_release_local(self, release_lease: bool, cid: str, owner: str | None, errors: list[str]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if release_lease:
			r = self.__lease_release('local', explicit_owner=owner, cid=cid, force=False)
			if not r.get('valid', True):
				errors.extend(r.get('errors') or ('LEASE_RELEASE_FAILED: failed to release local Magento lease',))
		return r
	# @used-by :meth:`DeployOrchestrator.__default_probe()`
	@staticmethod
	def __probe_body_errors(url: str, status: int, body: str) -> list[str]:
		out: list[str] = []
		if 200 == status:
			hit = next((m for m in _PHP_ERROR_MARKERS if m in body), None)
			if None is not hit:
				out.append(f'PHP_ERROR_MARKER: {url} returned HTTP 200 containing {hit!r}')
			elif not body.strip():
				out.append(f'EMPTY_RESPONSE: {url} returned empty HTTP 200 body')
		return out
	# @used-by :meth:`DeployOrchestrator.__clean_local_paths()`
	@staticmethod
	def __rm_entry(path: Path) -> None:
		if path.is_dir() and (not path.is_symlink()):
			shutil.rmtree(path)
		else:
			path.unlink(missing_ok=True)
	# @used-by :meth:`DeployOrchestrator.__execute_local_steps()`
	def __run_local_cmd_step(self, step: Mapping[str, Any], timeout: float, results: list[dict[str, Any]], t0: float) -> tuple[bool, int]:
		try:
			proc = self.__runner(list(step['argv']), cwd=self.__cfg.magento_root, input_text=None, timeout=timeout)
			rc, out_t, err_t = (int(proc.returncode), str(proc.stdout or '')[-2000:], str(proc.stderr or '')[-2000:])
		except subprocess.TimeoutExpired as exc:
			rc, out_t, err_t = (124, str(exc.stdout or '')[-2000:], f'Timed out after {timeout}s')
		step_ok = 0 == rc
		results.append({'argv': list(step['argv']), 'duration_seconds': round(time.monotonic() - t0, 3), 'exit_code': rc, 'name': step['name'], 'ok': step_ok, 'stderr_tail': err_t, 'stdout_tail': out_t})
		return (step_ok, rc)
	# @used-by :meth:`DeployOrchestrator.deploy()`
	def __run_local_locked(self, plan: Mapping[str, Any], *, owner: str, explicit_owner: str | None, hold_lease: bool, verify: bool, urls: Sequence[str], asset_urls: Sequence[str], conversation_id: str, wait: bool, timeout: float, ttl: float, poll_interval: float) -> dict[str, Any]:
		eff_ttl = max(ttl, timeout + 60.0)
		pid = self.__store.resolve_hold_pid() if hold_lease else os.getpid()
		if (not explicit_owner) and self.__store.is_same_conversation_hold('local', conversation_id):
			r: dict[str, Any] = {'env': 'local', 'errors': ['LOCAL_SELF_HOLD_ACTIVE: conversation already holds local Magento lease; release via magento-verify-local --release-lease or magento-deploy-lease release --env local before rebuilding'], 'exit_code': 2, 'plan': plan, 'retryable': False, 'valid': False}
		elif not (lease := self.__store.acquire_lease('local', owner=owner, wait=wait, timeout=timeout, ttl=eff_ttl, poll_interval=poll_interval, pid=pid))['acquired']:
			r = {'env': 'local', 'errors': [f"LOCAL_LEASE_BUSY: failed to acquire local Magento lease (position={lease.get('position')})"], 'exit_code': 2, 'lease': lease, 'plan': plan, 'retryable': True, 'valid': False}
		else:
			keep_held = False
			try:
				ok, steps, rc = self.__execute_local_steps(plan, owner, eff_ttl, timeout, pid)
				ver_res = self.verify_local(urls=urls, asset_urls=asset_urls, conversation_id=conversation_id, owner=owner) if ok and verify else None
				r, keep_held = self.__finalize_local_run(plan, lease, ok, steps, rc, ver_res=ver_res, hold_lease=hold_lease, conversation_id=conversation_id, owner=owner, explicit_owner=explicit_owner)
			finally:
				if not keep_held:
					self.__store.release_lease('local', owner=owner)
		return r
	# @used-by :meth:`DeployOrchestrator.deploy()`
	def __run_remote_locked(self, plan: Mapping[str, Any], modules: Sequence[tuple[str, str]], *, owner: str, explicit_owner: str | None, conversation_id: str, env: Mapping[str, str] | None, wait: bool, timeout: float, ttl: float, poll_interval: float) -> dict[str, Any]:
		eff_ttl = max(ttl, timeout + 60.0)
		if (not explicit_owner) and self.__store.is_same_conversation_hold('remote', conversation_id):
			r: dict[str, Any] = {'env': 'remote', 'errors': ['REMOTE_SELF_HOLD_ACTIVE: conversation already holds remote Magento lease; release via magento-deploy-lease release --env remote before deploying'], 'exit_code': 2, 'plan': plan, 'retryable': False, 'valid': False}
		elif not (lease := self.__store.acquire_lease('remote', owner=owner, wait=wait, timeout=timeout, ttl=eff_ttl, poll_interval=poll_interval))['acquired']:
			r = {'env': 'remote', 'errors': [f"REMOTE_LEASE_BUSY: failed to acquire remote Magento lease (position={lease.get('position')})"], 'exit_code': 2, 'lease': lease, 'plan': plan, 'retryable': True, 'valid': False}
		else:
			try:
				post_guard = self.__guard.check_remote(conversation_id=conversation_id, env=env)
				if not post_guard['valid']:
					r = {'env': 'remote', 'errors': post_guard['errors'], 'exit_code': 2, 'guard': post_guard, 'lease': lease, 'plan': plan, 'retryable': False, 'valid': False}
				else:
					r = self.__finish_remote_ssh(plan, post_guard['git_state'], modules, lease=lease, owner=owner, conversation_id=conversation_id, timeout=timeout)
			finally:
				self.__store.release_lease('remote', owner=owner)
		return r
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_deploy()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_06_orchestrator_local_cleanup_preserves_htaccess_verify_and_remote_execution()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_15_default_runner_executes_real_local_and_remote_stdin_subprocesses()`
	def deploy(self, *, env_name: str, mode: str='auto', modules: Sequence[str]=(), composer_mode: str='auto', areas: Sequence[str]=(), setup_upgrade: bool=False, keep_generated: bool=False, di_compile: bool=False, skip_static: bool=False, cache_flush: bool=False, verify: bool=False, hold_lease: bool=False, urls: Sequence[str]=(), asset_urls: Sequence[str]=(), allow_replace_git_vendor: bool=False, owner: str | None=None, wait: bool=True, timeout: float=1800.0, ttl: float=1800.0, poll_interval: float=2.0, conversation_id: str | None=None, env: Mapping[str, str] | None=None, dry_run: bool=False, local_url: str | None=None) -> dict[str, Any]:
		parsed_mods = tuple((DeployConfig.parse_module_spec(m) for m in modules))
		builder = DeployPlanBuilder(self.__cfg)
		eff_mode, eff_comp = builder.resolve_effective_modes(env_name, mode, composer_mode, parsed_mods, setup_upgrade=setup_upgrade)
		plan = builder.build_local(mode=eff_mode, modules=parsed_mods, composer_mode=eff_comp, areas=areas, setup_upgrade=setup_upgrade, keep_generated=keep_generated, di_compile=di_compile, skip_static=skip_static, cache_flush=cache_flush) if 'local' == env_name else builder.build_remote(mode=eff_mode, modules=parsed_mods, composer_mode=eff_comp, areas=areas, setup_upgrade=setup_upgrade, keep_generated=keep_generated, skip_static=skip_static, cache_flush=cache_flush)
		guard_res = self.__guard.check_local(composer_mode=eff_comp, modules=parsed_mods, allow_replace_git_vendor=allow_replace_git_vendor, hold_lease=hold_lease, conversation_id=conversation_id, owner=owner, env=env) if 'local' == env_name else self.__guard.check_remote(conversation_id=conversation_id, env=env)
		eff_cid = DeployStateStore.active_conversation_id(conversation_id, env)
		eff_owner = DeployStateStore.execution_owner(eff_cid, explicit_owner=owner, env=env)
		eff_urls = tuple(urls) if urls else ((local_url,) if local_url else ())
		if not guard_res['valid']:
			r: dict[str, Any] = {'dry_run': dry_run, 'env': env_name, 'errors': guard_res['errors'], 'exit_code': 2, 'guard': guard_res, 'plan': plan, 'retryable': False, 'valid': False}
		elif dry_run:
			r = {'dry_run': True, 'env': env_name, 'errors': [], 'exit_code': 0, 'guard': guard_res, 'leases': {'local': self.__store.lease_status('local'), 'remote': self.__store.lease_status('remote')}, 'plan': plan, 'retryable': False, 'valid': True}
		elif 'local' == env_name:
			r = self.__run_local_locked(plan, owner=eff_owner, explicit_owner=owner, hold_lease=hold_lease, verify=verify, urls=eff_urls, asset_urls=asset_urls, conversation_id=eff_cid, wait=wait, timeout=timeout, ttl=ttl, poll_interval=poll_interval)
		else:
			r = self.__run_remote_locked(plan, parsed_mods, owner=eff_owner, explicit_owner=owner, conversation_id=eff_cid, env=env, wait=wait, timeout=timeout, ttl=ttl, poll_interval=poll_interval)
		return r
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_deploy()`
	@staticmethod
	def format_text(res: Mapping[str, Any]) -> str:
		lines = [f"Magento deploy ({res.get('env') or 'status'}): valid={res.get('valid')} dry_run={bool(res.get('dry_run'))} retryable={bool(res.get('retryable'))}"]
		for err in res.get('errors') or ():
			lines.append(f'ERROR: {err}')
		return '\n'.join(lines) + '\n'
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_deploy_lease()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	def lease_action(self, action: str, *, env_name: str='all', owner: str | None=None, wait: bool=False, timeout: float=600.0, ttl: float=600.0, poll_interval: float=2.0, pid: int | None=None, force: bool=False, conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> dict[str, Any]:
		if 'status' == action:
			r = self.status()
		elif env_name not in ('local', 'remote'):
			raise ValueError(f'--env must be local or remote for lease {action}')
		elif 'acquire' == action:
			r = self.__lease_acquire(env_name, explicit_owner=owner, cid=DeployStateStore.active_conversation_id(conversation_id, env), wait=wait, timeout=timeout, ttl=ttl, poll_interval=poll_interval, pid=pid)
		elif 'release' == action:
			r = self.__lease_release(env_name, explicit_owner=owner, cid=DeployStateStore.active_conversation_id(conversation_id, env), force=force)
		else:
			raise ValueError(f'Unknown lease action: {action!r}')
		return r
	# @used-by :meth:`DeployOrchestrator.lease_action()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
	# @uses :meth:`Df.Harness.Magento.DeployConfig.DeployConfig.to_dict()`
	def status(self) -> dict[str, Any]:
		git_state = self.__store.inspect_git_state()
		matched, reason = self.__store.match_local_verify(git_state)
		return {'config': self.__cfg.to_dict(), 'git_state': git_state, 'leases': {'local': self.__store.lease_status('local'), 'remote': self.__store.lease_status('remote')}, 'local_verify': {'matched': matched, 'reason': reason, 'receipt': self.__store.load_local_verify_receipt()}, 'valid': True}
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_verify_local()`
	# @used-by :meth:`DeployOrchestrator.__run_local_locked()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_06_orchestrator_local_cleanup_preserves_htaccess_verify_and_remote_execution()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
	def verify_local(self, *, urls: Sequence[str]=(), asset_urls: Sequence[str]=(), evidence_paths: Sequence[Path | str]=(), http_timeout: float=30.0, owner: str | None=None, release_lease: bool=False, conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> dict[str, Any]:
		targets = self.__collect_verify_targets(urls, asset_urls)
		git_state = self.__store.inspect_git_state()
		errors: list[str] = [] if targets else ['MISSING_LOCAL_URL: specify --url or configure local.url / nginx_vhost_conf']
		if not git_state['clean']:
			errors.append(f"DIRTY_WORKING_TREE: uncommitted changes in {', '.join(git_state['dirty_repos'])}")
		checks = [self.__probe(u, http_timeout) for u in targets]
		for chk in checks:
			errors.extend(chk.get('errors') or ())
		cid = DeployStateStore.active_conversation_id(conversation_id, env)
		ev_strs = [Path(p).resolve().as_posix() for p in evidence_paths]
		receipt = self.__store.save_local_verify_receipt(git_state, local_url=targets[0] if targets else '', checks=checks, conversation_id=cid, owner=owner, evidence_paths=ev_strs) if not errors else None
		rel_res = self.__maybe_release_local(release_lease, cid, owner, errors)
		return {'checks': checks, 'errors': errors, 'exit_code': 0 if not errors else 2, 'git_state': git_state, 'lease_release': rel_res, 'receipt': receipt, 'valid': not errors}
