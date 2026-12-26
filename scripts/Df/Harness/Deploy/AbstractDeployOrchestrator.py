# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Deploy.DeployReceiptStore import DeployReceiptStore
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import os
import uuid
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class AbstractDeployOrchestrator(ABC):
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	# @used-by tests/1–20/7.py::T7::_make_orchestrator
	def __init__(self, project_root: Path | str, *, registry: EnvironmentRegistry | None=None, receipts: DeployReceiptStore | None=None, leases: DualEnvironmentLease | None=None, transport: SshPosixTransport | None=None, verifier: StorefrontVerifier | None=None, purger: EdgeCachePurger | None=None) -> None:
		self._project_root = Path(project_root).resolve()
		base_data = self._project_root / '\ua616/data/deploy'
		self.__registry = registry if None is not registry else EnvironmentRegistry.load(self._project_root)
		self.__receipts = receipts if None is not receipts else DeployReceiptStore(base_data / 'receipts')
		self.__leases = leases if None is not leases else DualEnvironmentLease(base_data / 'leases')
		self.__transport = transport if None is not transport else SshPosixTransport(project_root=self._project_root)
		self.__verifier = verifier if None is not verifier else StorefrontVerifier()
		self.__purger = purger if None is not purger else EdgeCachePurger()
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.deploy()`
	@staticmethod
	def __default_owner(owner: str | None, conversation_id: str, run_id: str) -> str:
		clean = str(owner or '').strip()
		if clean:
			r = clean
		else:
			cid = str(conversation_id or '').strip()
			r = f'{cid[:12]}-{os.getpid()}-{run_id}' if cid else f'pid-{os.getpid()}-{run_id}'
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__run_locked()`
	def __execute_and_finalize(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, plan: dict[str, Any], context: dict[str, Any], lease: dict[str, Any]) -> tuple[dict[str, Any], bool]:
		exec_res = self._execute_plan(env_cfg, workspace, plan, context)
		if bool(exec_res.get('timed_out')) and 'remote' == env_cfg['kind']:
			r = self.__quarantine_timeout(env_cfg, plan, exec_res, context, lease, str(exec_res.get('stderr') or 'SSH deploy timeout'))
		elif not exec_res.get('ok'):
			errs = [str(exec_res.get('error') or exec_res.get('stderr') or f"DEPLOY_EXEC_FAILED: exit_code={exec_res.get('exit_code')}")]
			r = ({'env': env_cfg['name'], 'errors': errs, 'exec': exec_res, 'exit_code': 1, 'lease': lease, 'plan': plan, 'quarantined': False, 'retryable': False, 'run_id': context['run_id'], 'valid': False}, False)
		else:
			r = self.__verify_and_finalize(env_cfg, workspace, plan, exec_res, context, lease)
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__verify_and_finalize()`
	def __maybe_rollback(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any], ok: bool) -> dict[str, Any] | None:
		return None if ok else self._rollback(env_cfg, workspace, context['run_id'], context)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__execute_and_finalize()`
	# @used-by :meth:`AbstractDeployOrchestrator.__verify_and_finalize()`
	def __quarantine_timeout(self, env_cfg: dict[str, Any], plan: dict[str, Any], exec_res: dict[str, Any], context: dict[str, Any], lease: dict[str, Any], reason: str, *, purge: dict[str, Any] | None=None) -> tuple[dict[str, Any], bool]:
		q = self.__leases.quarantine(env_cfg['name'], owner=context['owner'], reason=reason, metadata={'run_id': context['run_id']})
		doc: dict[str, Any] = {'env': env_cfg['name'], 'errors': [f'REMOTE_SSH_TIMEOUT: {reason}'], 'exec': exec_res, 'exit_code': 2, 'lease': lease, 'plan': plan, 'quarantine': q, 'quarantined': True, 'retryable': False, 'run_id': context['run_id'], 'valid': False}
		if None is not purge:
			doc['purge'] = purge
		return (doc, True)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.deploy()`
	def __run_locked(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any], *, dry_run: bool, wait: bool, timeout: float, ttl: float) -> dict[str, Any]:
		lease = self.__leases.acquire(env_cfg['name'], owner=context['owner'], env_kind=env_cfg['kind'], wait=wait, timeout=timeout, ttl=ttl)
		if not lease['acquired']:
			r: dict[str, Any] = {'env': env_cfg['name'], 'errors': list(lease.get('errors') or (f"ENV_LEASE_BUSY: {env_cfg['name']}",)), 'exit_code': 2, 'lease': lease, 'quarantined': bool(lease.get('quarantined')), 'retryable': bool(lease.get('retryable')), 'run_id': context['run_id'], 'valid': False}
		else:
			quarantined = False
			try:
				preflight = self._capture_preflight(env_cfg, workspace, context)
				plan = self._build_execution_plan(env_cfg, workspace, preflight, context)
				if dry_run:
					r = {'dry_run': True, 'env': env_cfg['name'], 'errors': [], 'exit_code': 0, 'lease': lease, 'plan': plan, 'preflight': preflight, 'quarantined': False, 'retryable': False, 'run_id': context['run_id'], 'valid': True}
				else:
					r, quarantined = self.__execute_and_finalize(env_cfg, workspace, plan, context, lease)
			finally:
				if not quarantined:
					self.__leases.release(env_cfg['name'], owner=context['owner'], env_kind=env_cfg['kind'])
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__execute_and_finalize()`
	def __verify_and_finalize(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, plan: dict[str, Any], exec_res: dict[str, Any], context: dict[str, Any], lease: dict[str, Any]) -> tuple[dict[str, Any], bool]:
		cmd_runner = None if self.__purger.has_command_runner else (lambda cmd: self._run_post_deploy_command(env_cfg, cmd))
		purge_res = self.__purger.purge(env_cfg.get('edge_cache'), post_deploy_commands=env_cfg.get('post_deploy_commands') or (), command_fn=cmd_runner)
		if 'remote' == env_cfg['kind'] and bool(purge_res.get('timed_out')):
			r = self.__quarantine_timeout(env_cfg, plan, exec_res, context, lease, 'Post-deploy command SSH timeout', purge=purge_res)
		else:
			ver_res = self.__verifier.verify(env_cfg.get('verify_urls') or (), asset_urls=env_cfg.get('critical_assets') or ())
			ok = bool(purge_res.get('ok')) and bool(ver_res.get('valid'))
			rb_res = self.__maybe_rollback(env_cfg, workspace, context, ok)
			rb_to = 'remote' == env_cfg['kind'] and isinstance(rb_res, Mapping) and bool(rb_res.get('timed_out'))
			q = self.__leases.quarantine(env_cfg['name'], owner=context['owner'], reason='Rollback SSH timeout', metadata={'run_id': context['run_id']}) if rb_to else None
			receipt = self.__receipts.save(env_cfg['name'], repo_heads=context['repo_heads'], non_git_digests=context['non_git_digests'], payload_sha256=context['payload_sha256'], valid=ok, checks=ver_res.get('checks') or (), metadata={'run_id': context['run_id']}, conversation_id=context['conversation_id'], owner=context['owner'])
			errs = list(purge_res.get('errors') or ()) + list(ver_res.get('errors') or ())
			r = ({'env': env_cfg['name'], 'errors': errs, 'exec': exec_res, 'exit_code': 0 if ok else (2 if rb_to else 1), 'lease': lease, 'plan': plan, 'purge': purge_res, 'quarantine': q, 'quarantined': rb_to, 'receipt': receipt, 'retryable': False, 'rollback': rb_res, 'run_id': context['run_id'], 'valid': ok, 'verification': ver_res}, rb_to)
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__run_locked()`
	# @used-by tests/1–20/7.py::T7::t14
	@abstractmethod
	def _build_execution_plan(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, preflight: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
		raise NotImplementedError
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__run_locked()`
	# @used-by tests/1–20/7.py::T7::t14
	@abstractmethod
	def _capture_preflight(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> dict[str, Any]:
		raise NotImplementedError
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__execute_and_finalize()`
	# @used-by tests/1–20/7.py::T7::t14
	@abstractmethod
	def _execute_plan(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, plan: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
		raise NotImplementedError
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__maybe_rollback()`
	# @used-by tests/1–20/7.py::T7::t14
	@abstractmethod
	def _rollback(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, run_id: str, context: dict[str, Any]) -> dict[str, Any]:
		raise NotImplementedError
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__verify_and_finalize()`
	def _run_post_deploy_command(self, env_cfg: dict[str, Any], command: str) -> dict[str, Any]:
		if 'remote' != env_cfg['kind']:
			r: dict[str, Any] = {'error': f'LOCAL_POST_DEPLOY_COMMAND_UNSUPPORTED: {command!r}', 'ok': False, 'timed_out': False}
		else:
			root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
			script = f'cd {SshPosixTransport.posix_quote(root_dir)}\n{command}\n'
			r = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.deploy()`
	# @used-by tests/1–20/7.py::T7::t14
	@abstractmethod
	def _validate_payload(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> list[str]:
		raise NotImplementedError
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.deploy()`
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/1–20/7.py::T7::t9
	def deploy(self, env_name: str, *, payload_dir: Path | str, repo_heads: Mapping[str, str], non_git_digests: Mapping[str, str] | None=None, owner: str | None=None, conversation_id: str='', dry_run: bool=False, wait: bool=False, timeout: float=600.0, ttl: float=1800.0, run_id: str | None=None) -> dict[str, Any]:
		env_cfg = self.__registry.get(env_name)
		workspace = PayloadWorkspace.load(self._project_root, payload_dir)
		eff_run = str(run_id).strip() if run_id else f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
		eff_owner = self.__default_owner(owner, conversation_id, eff_run)
		context: dict[str, Any] = {'conversation_id': str(conversation_id or ''), 'non_git_digests': dict(non_git_digests or {}), 'owner': eff_owner, 'payload_sha256': workspace.payload_sha256(), 'repo_heads': dict(repo_heads), 'run_id': eff_run}
		upstreams = self.__registry.upstream_chain(env_cfg['name'])
		dag_res = self.__receipts.verify_upstreams(upstreams, repo_heads=context['repo_heads'], non_git_digests=context['non_git_digests'], payload_sha256=context['payload_sha256'])
		val_errs = self._validate_payload(env_cfg, workspace, context)
		all_pre_errs = list(dag_res['errors']) + list(val_errs)
		if all_pre_errs:
			r: dict[str, Any] = {'dry_run': dry_run, 'env': env_cfg['name'], 'errors': all_pre_errs, 'exit_code': 2, 'quarantined': False, 'retryable': False, 'run_id': eff_run, 'upstream_check': dag_res, 'valid': False}
		else:
			r = self.__run_locked(env_cfg, workspace, context, dry_run=dry_run, wait=wait, timeout=timeout, ttl=ttl)
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/17.py::T17::t4
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	@property
	def leases(self) -> DualEnvironmentLease:
		return self.__leases
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/17.py::T17::t14
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/1–20/7.py::T7::t9
	@property
	def receipts(self) -> DeployReceiptStore:
		return self.__receipts
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_deploy_lease()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by tests/1–20/7.py::T7::t14
	@property
	def registry(self) -> EnvironmentRegistry:
		return self.__registry
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__capture_remote_preflight()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._execute_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by tests/1–20/7.py::T7::t14
	@property
	def transport(self) -> SshPosixTransport:
		return self.__transport