# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-28
# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
# https://github.com/dmitry-ai/harness/issues/1179
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Deploy.DeployReceiptStore import DeployReceiptStore
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
# 2026-12-28
# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
# https://github.com/dmitry-ai/harness/issues/1179
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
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
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`AbstractDeployOrchestrator.deploy()`
	def __build_pre_checks(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
		# 2026-12-28
		# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
		# https://github.com/dmitry-ai/harness/issues/1179
		if not context.get('emergency_mode'):
			r = self.__evaluate_standard_pre_checks(env_cfg, workspace, context)
		else:
			context['preflight_warnings'] = ['EMERGENCY_MODE_ACTIVE']
			r = ([], {'checked': {}, 'errors': [], 'skipped': True, 'valid': True})
		return r
	# 2026-12-28
	# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
	# https://github.com/dmitry-ai/harness/issues/1179
	# @used-by :meth:`AbstractDeployOrchestrator.__build_pre_checks()`
	def __evaluate_standard_pre_checks(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
		warns: list[str] = []
		if context['skip_provenance']:
			val_errs = self._validate_payload_safety(env_cfg, workspace, context)
			warns.append('PROVENANCE_SKIPPED_BY_USER')
		else:
			val_errs = self._validate_payload(env_cfg, workspace, context)
		if context['skip_upstream_receipts']:
			dag_res: dict[str, Any] = {'checked': {}, 'errors': [], 'skipped': True, 'valid': True}
			warns.append('UPSTREAM_RECEIPTS_SKIPPED_BY_USER')
		else:
			upstreams = self.__registry.upstream_chain(env_cfg['name'])
			dag_res = self.__receipts.verify_upstreams(upstreams, repo_heads=context['repo_heads'], non_git_digests=context['non_git_digests'], payload_sha256=context['payload_sha256'])
		ec_val = {'errors': [], 'ok': True, 'skipped': True, 'warnings': ['EDGE_CACHE_SKIPPED_BY_USER']} if context['skip_edge_cache'] else EdgeCachePurger.validate_config(env_cfg.get('edge_cache'))
		warns.extend(ec_val.get('warnings') or ())
		context['preflight_warnings'] = warns
		return (list(val_errs) + list(dag_res['errors']) + list(ec_val['errors']), dag_res)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__run_locked()`
	def __execute_and_finalize(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, plan: dict[str, Any], context: dict[str, Any], lease: dict[str, Any]) -> tuple[dict[str, Any], bool]:
		exec_res = self._execute_plan(env_cfg, workspace, plan, context)
		if bool(exec_res.get('timed_out')) and 'remote' == env_cfg['kind']:
			r = self.__quarantine_timeout(env_cfg, plan, exec_res, context, lease, str(exec_res.get('stderr') or 'SSH deploy timeout'))
		elif not exec_res.get('ok'):
			# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
			r = self.__handle_exec_failure(env_cfg, workspace, plan, exec_res, context, lease)
		else:
			r = self.__verify_and_finalize(env_cfg, workspace, plan, exec_res, context, lease)
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`AbstractDeployOrchestrator.__verify_and_finalize()`
	def __finalize_failed_verify(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, exec_res: dict[str, Any], context: dict[str, Any]) -> tuple[dict[str, Any] | None, bool, dict[str, Any] | None]:
		if 'remote' == env_cfg['kind'] and bool(exec_res.get('irreversible')):
			q = self.__leases.quarantine(env_cfg['name'], owner=context['owner'], reason=f"Post-deploy verification failed after irreversible execution (phase={exec_res.get('phase') or 'unknown'})", metadata={'phase': exec_res.get('phase'), 'run_id': context['run_id']})
			r: tuple[dict[str, Any] | None, bool, dict[str, Any] | None] = (None, True, q)
		else:
			r = self.__run_rollback_checked(env_cfg, workspace, context)
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`AbstractDeployOrchestrator.__execute_and_finalize()`
	def __handle_exec_failure(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, plan: dict[str, Any], exec_res: dict[str, Any], context: dict[str, Any], lease: dict[str, Any]) -> tuple[dict[str, Any], bool]:
		errs = [str(exec_res.get('error') or exec_res.get('stderr') or f"DEPLOY_EXEC_FAILED: exit_code={exec_res.get('exit_code')}")]
		if 'remote' == env_cfg['kind'] and bool(exec_res.get('irreversible')):
			q = self.__leases.quarantine(env_cfg['name'], owner=context['owner'], reason=f"Irreversible deploy failure at phase {exec_res.get('phase') or 'unknown'}", metadata={'phase': exec_res.get('phase'), 'run_id': context['run_id']})
			r: tuple[dict[str, Any], bool] = ({'env': env_cfg['name'], 'errors': errs, 'exec': exec_res, 'exit_code': 2, 'lease': lease, 'plan': plan, 'quarantine': q, 'quarantined': True, 'retryable': False, 'rollback': None, 'run_id': context['run_id'], 'valid': False}, True)
		elif 'remote' == env_cfg['kind'] and (not plan.get('blocked')) and bool(exec_res.get('mutated', True)):
			rb_res, rb_bad, q = self.__run_rollback_checked(env_cfg, workspace, context)
			r = ({'env': env_cfg['name'], 'errors': errs, 'exec': exec_res, 'exit_code': 2 if rb_bad else 1, 'lease': lease, 'plan': plan, 'quarantine': q, 'quarantined': rb_bad, 'retryable': False, 'rollback': rb_res, 'run_id': context['run_id'], 'valid': False}, rb_bad)
		else:
			r = ({'env': env_cfg['name'], 'errors': errs, 'exec': exec_res, 'exit_code': 1, 'lease': lease, 'plan': plan, 'quarantined': False, 'retryable': False, 'rollback': None, 'run_id': context['run_id'], 'valid': False}, False)
		return r
	# 2026-12-28
	# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
	# https://github.com/dmitry-ai/harness/issues/1179
	# @used-by :meth:`AbstractDeployOrchestrator.deploy()`
	def __is_emergency_active(self, conversation_id: str) -> bool:
		cid = str(conversation_id or '').strip() or next((str(os.environ.get(k) or '').strip() for k in ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID') if str(os.environ.get(k) or '').strip()), '')
		r = False
		if cid:
			env_root = str(os.environ.get(StageAdapter.POLICY_ROOT_ENV) or '').strip()
			roots = [self._project_root, *([Path(env_root).resolve()] if env_root else []), Path.cwd().resolve()]
			if any((None is not EmergencyOverrideStore.load_active(base / '\ua616/data/turns', cid) for base in roots)):
				r = StageAdapter.resolve_live_policy(self._project_root, conversation_id=cid).is_emergency()
		return r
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
	def __run_locked(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any], options: DeployRunOptions) -> dict[str, Any]:
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		# 2026-12-28
		# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
		# https://github.com/dmitry-ai/harness/issues/1179
		leases = self.__leases.for_emergency() if context.get('emergency_mode') else self.__leases
		lease = leases.acquire(env_cfg['name'], owner=context['owner'], env_kind=env_cfg['kind'], wait=options.wait, timeout=options.timeout, ttl=options.ttl)
		if not lease['acquired']:
			r: dict[str, Any] = {'env': env_cfg['name'], 'errors': list(lease.get('errors') or (f"ENV_LEASE_BUSY: {env_cfg['name']}",)), 'exit_code': 2, 'lease': lease, 'quarantined': bool(lease.get('quarantined')), 'retryable': bool(lease.get('retryable')), 'run_id': context['run_id'], 'valid': False}
		else:
			quarantined = False
			try:
				preflight = self._capture_preflight(env_cfg, workspace, context)
				plan = self._build_execution_plan(env_cfg, workspace, preflight, context)
				if options.dry_run:
					# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
					# 2026-12-26 "Sanitize MagentoDeployOrchestrator dry-run preflight sets and bytes for JSON output": https://github.com/dmitry-ai/harness/issues/990
					r = {'dry_run': True, 'env': env_cfg['name'], 'errors': [], 'exit_code': 0, 'lease': lease, 'plan': plan, 'preflight': self.__sanitize_json(preflight), 'quarantined': False, 'retryable': False, 'run_id': context['run_id'], 'valid': True, 'warnings': list(context.get('preflight_warnings') or ())}
				else:
					r, quarantined = self.__execute_and_finalize(env_cfg, workspace, plan, context, lease)
			finally:
				if not quarantined:
					leases.release(env_cfg['name'], owner=context['owner'], env_kind=env_cfg['kind'])
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`AbstractDeployOrchestrator.__finalize_failed_verify()`
	# @used-by :meth:`AbstractDeployOrchestrator.__handle_exec_failure()`
	def __run_rollback_checked(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> tuple[dict[str, Any], bool, dict[str, Any] | None]:
		rb_res = self._rollback(env_cfg, workspace, context['run_id'], context)
		rb_ok = isinstance(rb_res, Mapping) and bool(rb_res.get('ok')) and (not bool(rb_res.get('timed_out')))
		rb_bad = 'remote' == env_cfg['kind'] and (not rb_ok)
		reason = 'Rollback SSH timeout' if isinstance(rb_res, Mapping) and bool(rb_res.get('timed_out')) else 'Remote rollback failed'
		q = self.__leases.quarantine(env_cfg['name'], owner=context['owner'], reason=reason, metadata={'run_id': context['run_id']}) if rb_bad else None
		return (rb_res, rb_bad, q)
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`AbstractDeployOrchestrator.__verify_and_finalize()`
	# @used-by tests/161–180/167.py::T167::t6
	def __run_verify(self, env_cfg: dict[str, Any], context: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
		if context.get('skip_verify'):
			r = ({'checks': [], 'errors': [], 'skipped': True, 'valid': True}, ['VERIFY_SKIPPED_NO_RECEIPT'])
		else:
			v_hdrs = env_cfg.get('verify_headers') or (env_cfg.get('extra') or {}).get('verify_headers')
			v_kw: dict[str, Any] = {'headers': v_hdrs} if isinstance(v_hdrs, Mapping) and v_hdrs else {}
			# 2026-12-30
			# "Verify browser console errors in StorefrontVerifier":
			# https://github.com/dmitry-ai/harness/issues/1320
			ver = self.__verifier.with_env_options(env_cfg) if hasattr(self.__verifier, 'with_env_options') else self.__verifier
			r = (ver.verify(env_cfg.get('verify_urls') or (), asset_urls=env_cfg.get('critical_assets') or (), **v_kw), [])
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`AbstractDeployOrchestrator.__verify_and_finalize()`
	def __run_warm(self, env_cfg: dict[str, Any], cmd_runner: Any, ok: bool) -> dict[str, Any]:
		cmds = env_cfg.get('post_deploy_warm_commands') or ()
		return self.__purger.run_warm_commands(cmds, command_fn=cmd_runner) if ok and cmds else {'commands': [], 'ok': True, 'timed_out': False, 'warnings': []}
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`AbstractDeployOrchestrator.__execute_and_finalize()`
	def __verify_and_finalize(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, plan: dict[str, Any], exec_res: dict[str, Any], context: dict[str, Any], lease: dict[str, Any]) -> tuple[dict[str, Any], bool]:
		cmd_runner = None if self.__purger.has_command_runner else (lambda cmd: self._run_post_deploy_command(env_cfg, cmd))
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		# 2026-12-28
		# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
		# https://github.com/dmitry-ai/harness/issues/1179
		ec_cfg = None if context.get('skip_edge_cache') or context.get('emergency_mode') else env_cfg.get('edge_cache')
		purge_res = self.__purger.purge(ec_cfg, post_deploy_commands=env_cfg.get('post_deploy_commands') or (), command_fn=cmd_runner)
		if 'remote' == env_cfg['kind'] and bool(purge_res.get('timed_out')):
			r = self.__quarantine_timeout(env_cfg, plan, exec_res, context, lease, 'Post-deploy command SSH timeout', purge=purge_res)
		else:
			# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
			ver_res, skip_v_warns = self.__run_verify(env_cfg, context)
			ok = bool(purge_res.get('ok')) and bool(ver_res.get('valid'))
			# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
			rb_res, quarantined, q = (None, False, None) if ok else self.__finalize_failed_verify(env_cfg, workspace, exec_res, context)
			receipt = None if context.get('skip_verify') else self.__receipts.save(env_cfg['name'], repo_heads=context['repo_heads'], non_git_digests=context['non_git_digests'], payload_sha256=context['payload_sha256'], valid=ok, checks=ver_res.get('checks') or (), metadata={'run_id': context['run_id']}, conversation_id=context['conversation_id'], owner=context['owner'])
			warm_res = self.__run_warm(env_cfg, cmd_runner, ok)
			warns = list(context.get('preflight_warnings') or ()) + skip_v_warns + list(purge_res.get('warnings') or ()) + list(warm_res.get('warnings') or ())
			errs = list(purge_res.get('errors') or ()) + list(ver_res.get('errors') or ())
			r = ({'env': env_cfg['name'], 'errors': errs, 'exec': exec_res, 'exit_code': 0 if ok else (2 if quarantined else 1), 'lease': lease, 'plan': plan, 'purge': purge_res, 'quarantine': q, 'quarantined': quarantined, 'receipt': receipt, 'retryable': False, 'rollback': rb_res, 'run_id': context['run_id'], 'valid': ok, 'verification': ver_res, 'warm': warm_res, 'warnings': warns}, quarantined)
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
	# @used-by :meth:`AbstractDeployOrchestrator.__run_rollback_checked()`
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
	# @used-by :meth:`AbstractDeployOrchestrator.__evaluate_standard_pre_checks()`
	# @used-by tests/1–20/7.py::T7::t14
	@abstractmethod
	def _validate_payload(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> list[str]:
		raise NotImplementedError
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`AbstractDeployOrchestrator.__evaluate_standard_pre_checks()`
	def _validate_payload_safety(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> list[str]:
		return []
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.deploy()`
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/1–20/7.py::T7::t9
	# @used-by tests/21–40/30.py::T30::t14
	# @used-by tests/21–40/30.py::T30::t15
	# @used-by tests/21–40/30.py::T30::t2
	# @used-by tests/21–40/30.py::T30::t3
	def deploy(self, env_name: str, payload_dir: Path | str, repo_heads: Mapping[str, str], options: DeployRunOptions | None=None) -> dict[str, Any]:
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		opts = options if None is not options else DeployRunOptions()
		env_cfg = self.__registry.get(env_name)
		workspace = PayloadWorkspace.load(self._project_root, payload_dir)
		eff_run = str(opts.run_id).strip() if opts.run_id else f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
		eff_owner = self.__default_owner(opts.owner, opts.conversation_id, eff_run)
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		context = opts.to_context(eff_owner, eff_run, workspace.payload_sha256(), repo_heads)
		# 2026-12-28
		# "Add Emergency Mode quarantine and pre-check bypasses to Deploy orchestrator and lease":
		# https://github.com/dmitry-ai/harness/issues/1179
		em_active = self.__is_emergency_active(opts.conversation_id)
		context['emergency_mode'] = em_active
		if em_active:
			context['allow_core_mismatch'] = True
		all_pre_errs, dag_res = self.__build_pre_checks(env_cfg, workspace, context)
		if all_pre_errs:
			r: dict[str, Any] = {'dry_run': opts.dry_run, 'env': env_cfg['name'], 'errors': all_pre_errs, 'exit_code': 2, 'quarantined': False, 'retryable': False, 'run_id': eff_run, 'upstream_check': dag_res, 'valid': False}
		else:
			r = self.__run_locked(env_cfg, workspace, context, opts)
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by tests/1–20/15.py::T15::_warm_deploy
	# @used-by tests/1–20/15.py::T15::t18
	# @used-by tests/1–20/17.py::T17::t4
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/21–40/30.py::T30::t15
	@property
	def leases(self) -> DualEnvironmentLease:
		return self.__leases
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/1–20/15.py::T15::_preseed
	# @used-by tests/1–20/17.py::T17::t17
	# @used-by tests/1–20/7.py::T7::t10
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t16
	# @used-by tests/1–20/7.py::T7::t7
	# @used-by tests/1–20/7.py::T7::t8
	# @used-by tests/1–20/7.py::T7::t9
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t14
	# @used-by tests/21–40/30.py::T30::t15
	# @used-by tests/21–40/30.py::T30::t2
	# @used-by tests/21–40/30.py::T30::t3
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/32.py::T32::t9
	# @used-by tests/21–40/40.py::T40::t4
	# @used-by tests/61–80/67.py::T67::t5
	@property
	def receipts(self) -> DeployReceiptStore:
		return self.__receipts
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_deploy_lease()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__attach_post_failure_probe()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by tests/101–120/118.py::T118::t5
	# @used-by tests/161–180/167.py::T167::t6
	# @used-by tests/1–20/7.py::T7::t14
	# @used-by tests/21–40/32.py::T32::t11
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/40.py::T40::t1
	# @used-by tests/21–40/40.py::T40::t11
	# @used-by tests/21–40/40.py::T40::t2
	# @used-by tests/21–40/40.py::T40::t7
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/81–100/95.py::T95::t5
	@property
	def registry(self) -> EnvironmentRegistry:
		return self.__registry
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__execute_detached_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__recover_failed_launch()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._execute_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by tests/1–20/7.py::T7::t14
	@property
	def transport(self) -> SshPosixTransport:
		return self.__transport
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
	# 2026-12-26 "Sanitize MagentoDeployOrchestrator dry-run preflight sets and bytes for JSON output": https://github.com/dmitry-ai/harness/issues/990
	# @used-by :meth:`AbstractDeployOrchestrator.__run_locked()`
	@classmethod
	def __sanitize_json(cls, val: Any) -> Any:
		if isinstance(val, Mapping):
			r: Any = {k: cls.__sanitize_json(v) for k, v in val.items()}
		elif isinstance(val, (bytes, bytearray)):
			r = len(val)
		elif isinstance(val, (set, frozenset)):
			r = sorted((cls.__sanitize_json(v) for v in val), key=str)
		elif isinstance(val, (list, tuple)):
			r = [cls.__sanitize_json(v) for v in val]
		else:
			r = val
		return r