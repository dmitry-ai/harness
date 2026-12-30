# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
# 2026-12-28
# "Add bounded-flock idempotent magento-deploy recover command":
# https://github.com/dmitry-ai/harness/issues/1186
from Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer import MagentoEmergencyRecoverer
# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
from Df.Apps.Magento.Deploy.PayloadProvenanceValidator import PayloadProvenanceValidator
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
# 2026-12-28
# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
# https://github.com/dmitry-ai/harness/issues/1140
from Df.Apps.Magento.Sync.CoreBaselineStager import CoreBaselineStager
from Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer import GitignoreRegistrySynchronizer
# 2026-12-27
# "Add confined remote log pruning to magento-sync":
# https://github.com/dmitry-ai/harness/issues/1116
from Df.Apps.Magento.Sync.MagentoLogPruner import MagentoLogPruner
from Df.Apps.Magento.Sync.MagentoSnapshotReconciler import MagentoSnapshotReconciler
# 2026-12-29
# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
# https://github.com/dmitry-ai/harness/issues/1201
from Df.Apps.Magento.Sync.SnapshotPullRequest import SnapshotPullRequest
# 2026-12-30
# "Verify local Magento sales_sequence_profile suffix against port":
# https://github.com/dmitry-ai/harness/issues/1321
from Df.Apps.Magento.Verify.LocalSequenceSuffixVerifier import LocalSequenceSuffixVerifier
# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
from Df.Apps.Magento.Verify.MagentoLocalVhostCheck import MagentoLocalVhostCheck
from Df.Core.lib.git import df_git_read_text
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import shutil
import uuid
# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
class MagentoCliAdapter:
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.collect_repo_heads()`
	@classmethod
	def __collect_candidate_repos(cls, proj: Path, store_root: Path | str | None) -> tuple[Path, ...]:
		cands: list[Path] = []
		try:
			from agent_tools.path_registry import project_paths
			cands.extend((Path(p).resolve() for p in project_paths(proj).code_repos))
		except (FileNotFoundError, OSError, ValueError):
			pass
		store = cls.__resolve_store_root(proj, store_root, None)
		cands.append(store)
		try:
			cfg = MagentoProjectConfig.load(proj)
			cands.extend(((store / 'vendor' / pkg).resolve() for pkg in cfg.owned_modules))
		except (FileNotFoundError, OSError, ValueError):
			pass
		uniq = {p.as_posix(): p for p in cands if (p / '.git').exists()}
		return tuple((uniq[k] for k in sorted(uniq)))
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`MagentoCliAdapter.__run_verify_http()`
	@staticmethod
	def __env_verify_headers(ec: Mapping[str, Any]) -> Mapping[str, str] | None:
		raw = ec.get('verify_headers') or (ec.get('extra') or {}).get('verify_headers')
		return raw if isinstance(raw, Mapping) else None
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`MagentoCliAdapter.exec_verify_local()`
	@classmethod
	def __evaluate_local_preflight(cls, args: Any, ec: Mapping[str, Any], store_root: Path | str | None) -> dict[str, Any]:
		vhost = cls.__evaluate_local_vhost(args.project, ec, store_root)
		seq = LocalSequenceSuffixVerifier.evaluate(ec, store_root=store_root, urls=tuple(getattr(args, 'url', None) or ()))
		return {'checks': [*vhost['checks'], *seq['checks']], 'errors': [*vhost['errors'], *seq['errors']], 'sequence_suffix_check': seq, 'valid': bool(vhost['valid'] and seq['valid']), 'vhost_check': vhost}
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoCliAdapter.__evaluate_local_preflight()`
	@staticmethod
	def __evaluate_local_vhost(project_root: Path | str, ec: Mapping[str, Any], store_root: Path | str | None) -> dict[str, Any]:
		if 'local' != str(ec.get('kind') or 'local').strip().lower():
			r: dict[str, Any] = {'checks': [], 'errors': [], 'expected_root': '', 'skipped': True, 'valid': True}
		else:
			r = MagentoLocalVhostCheck.evaluate(project_root, ec, store_root=store_root)
		return r
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoCliAdapter.exec_deploy()`
	@classmethod
	def __exec_deploy_recover(cls, args: Any, *, recoverer_factory: Callable[..., Any] | None=None) -> dict[str, Any]:
		env_name = str(getattr(args, 'env', '') or '').strip()
		if not env_name:
			r: dict[str, Any] = {'errors': ['MISSING_ENV: --env is required for magento-deploy recover'], 'exit_code': 2, 'valid': False}
		else:
			rec = recoverer_factory(args.project) if None is not recoverer_factory else MagentoEmergencyRecoverer(args.project)
			r = rec.recover(env_name, force=bool(getattr(args, 'force', False)), reason=str(getattr(args, 'reason', '') or ''))
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.exec_deploy()`
	@classmethod
	def __exec_deploy_run(cls, args: Any, *, orchestrator_factory: Callable[..., Any] | None=None, head_reader: Callable[[Path], str] | None=None) -> dict[str, Any]:
		env_name = str(getattr(args, 'env', '') or '').strip()
		if not env_name:
			r: dict[str, Any] = {'errors': ['MISSING_ENV: --env is required for magento-deploy run'], 'exit_code': 2, 'valid': False}
		else:
			store_arg = getattr(args, 'store_root', None)
			orch = orchestrator_factory(args.project) if None is not orchestrator_factory else MagentoDeployOrchestrator(args.project, store_root=store_arg)
			pdir, ephem, err = cls.__resolve_run_payload(args, orch)
			if None is not err or None is pdir:
				r = {'errors': [err or 'MISSING_PAYLOAD'], 'exit_code': 2, 'valid': False}
			else:
				try:
					heads = cls.collect_repo_heads(args.project, store_root=store_arg, head_reader=head_reader)
					# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
					ng = cls.collect_non_git_digests(args.project, pdir, config=orch.config if hasattr(orch, 'config') else None)
					# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
					# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
					# 2026-12-27
					# "Encapsulate deploy options in Value Objects with per-path env config gating":
					# https://github.com/dmitry-ai/harness/issues/1092
					r = orch.deploy(env_name, payload_dir=pdir, repo_heads=heads, options=DeployRunOptions.from_cli_args(args, non_git_digests=ng))
				finally:
					if None is not ephem:
						shutil.rmtree(ephem, ignore_errors=True)
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.exec_deploy()`
	@classmethod
	def __exec_deploy_stage(cls, args: Any, *, orchestrator_factory: Callable[..., Any] | None=None) -> dict[str, Any]:
		store_arg = getattr(args, 'store_root', None)
		orch = orchestrator_factory(args.project) if None is not orchestrator_factory else MagentoDeployOrchestrator(args.project, store_root=store_arg)
		store = cls.__resolve_store_root(args.project, store_arg, orch)
		try:
			files = cls.__read_staged_files(store, tuple(getattr(args, 'file', None) or ()))
			pdir = orch.stage_payload(files, delete_paths=tuple(getattr(args, 'delete', None) or ()), run_id=getattr(args, 'run_id', None))
			ws = PayloadWorkspace.load(args.project, pdir)
			r: dict[str, Any] = {'delete_paths': ws.delete_paths, 'exit_code': 0, 'payload_dir': pdir.as_posix(), 'payload_sha256': ws.payload_sha256(), 'upload_paths': ws.upload_paths, 'valid': True}
		except (FileNotFoundError, OSError, ValueError) as exc:
			r = {'errors': [str(exc)], 'exit_code': 2, 'valid': False}
		return r
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`MagentoCliAdapter.exec_sync()`
	@staticmethod
	def __exec_stage_baseline(args: Any, store: Any, m2v: Any) -> dict[str, Any]:
		stager = CoreBaselineStager.for_project(args.project, store_root=store, local_versions_root=m2v)
		return stager.stage_baseline(tuple(getattr(args, 'file', None) or ()), sort_gitignore=bool(getattr(args, 'sort_gitignore', False)))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`MagentoCliAdapter.exec_sync()`
	@staticmethod
	def __exec_sync_remote(args: Any, action: str, rec: Any, env_name: str) -> dict[str, Any]:
		if 'audit-drift' == action:
			r: dict[str, Any] = rec.audit_drift(env_name, extra_paths=tuple(getattr(args, 'path', None) or ()))
		elif 'inspect-remote' == action:
			# 2026-12-29
			# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
			# https://github.com/dmitry-ai/harness/issues/1201
			r = rec.inspect_remote(env_name, policy=SnapshotPullRequest.from_cli_args(args).to_policy())
		# 2026-12-27
		# "Add confined remote log pruning to magento-sync":
		# https://github.com/dmitry-ai/harness/issues/1116
		elif 'prune-logs' == action:
			r = rec.prune_logs(env_name, tuple(getattr(args, 'path', None) or ()), dry_run=bool(getattr(args, 'dry_run', False)))
		else:
			# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
			# 2026-12-29
			# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
			# https://github.com/dmitry-ai/harness/issues/1201
			r = rec.pull_snapshot(env_name, SnapshotPullRequest.from_cli_args(args))
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.__resolve_store_root()`
	@staticmethod
	def __fallback_paths_store(proj: Path) -> Path:
		r = proj
		try:
			from agent_tools.path_registry import project_paths
			pp = project_paths(proj)
			raw = str(pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or '').strip()
			if raw and '${' not in raw:
				r = Path(raw).resolve()
		except (FileNotFoundError, OSError, ValueError):
			pass
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`MagentoCliAdapter.__resolve_run_payload()`
	@staticmethod
	def __read_staged_files(store_root: Path, rel_paths: Sequence[str]) -> dict[str, bytes]:
		base = store_root.resolve()
		out: dict[str, bytes] = {}
		for raw in rel_paths:
			rel = PayloadWorkspace.normalize_rel_path(raw)
			fp = base / rel
			if fp.is_symlink() or (not fp.is_file()) or (not fp.resolve().is_relative_to(base)):
				raise FileNotFoundError(f'Missing or unsafe staged file under {base}: {raw!r}')
			out[rel] = fp.read_bytes()
		return out
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.__exec_deploy_run()`
	@classmethod
	def __resolve_run_payload(cls, args: Any, orch: Any) -> tuple[Path | None, Path | None, str | None]:
		pdir_arg = getattr(args, 'payload_dir', None)
		files_arg, del_arg = (tuple(getattr(args, 'file', None) or ()), tuple(getattr(args, 'delete', None) or ()))
		if None is not pdir_arg:
			r: tuple[Path | None, Path | None, str | None] = (Path(pdir_arg).resolve(), None, None)
		elif files_arg or del_arg:
			try:
				store = cls.__resolve_store_root(args.project, getattr(args, 'store_root', None), orch)
				staged = orch.stage_payload(cls.__read_staged_files(store, files_arg), delete_paths=del_arg, run_id=getattr(args, 'run_id', None))
				r = (staged, None, None)
			except (FileNotFoundError, OSError, ValueError) as exc:
				r = (None, None, str(exc))
		elif bool(getattr(args, 'dry_run', False)):
			ephem = Path(args.project).resolve() / '\ua616/data/deploy/dry-run-stage' / f'dry-{uuid.uuid4().hex[:8]}'
			PayloadWorkspace.stage_files(ephem, {}, delete_paths=())
			r = (ephem, ephem, None)
		else:
			r = (None, None, 'MISSING_PAYLOAD: specify --payload-dir or --file/--delete for live magento-deploy run')
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.__collect_candidate_repos()`
	# @used-by :meth:`MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`MagentoCliAdapter.__resolve_run_payload()`
	@classmethod
	def __resolve_store_root(cls, project_root: Path | str, explicit: Path | str | None, orch: Any) -> Path:
		proj = Path(project_root).resolve()
		if None is not explicit:
			r = Path(explicit).resolve()
		else:
			found: Path | None = None
			try:
				reg = orch.registry if None is not orch else EnvironmentRegistry.load(proj)
				if 'local' in reg.env_names() and reg.get('local').get('root_dir'):
					found = Path(reg.get('local')['root_dir']).resolve()
			except (FileNotFoundError, OSError, ValueError):
				found = None
			r = found if None is not found else cls.__fallback_paths_store(proj)
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoCliAdapter.exec_verify_local()`
	@classmethod
	def __run_verify_http(cls, args: Any, orch: Any, ver_obj: Any, ctx: Mapping[str, Any]) -> dict[str, Any]:
		urls, assets, timeout = (tuple(getattr(args, 'url', None) or ()), tuple(getattr(args, 'asset_url', None) or ()), float(getattr(args, 'http_timeout', 30.0) or 30.0))
		ec, env_name = (ctx['ec'], ctx['env_name'])
		if urls or assets or 30.0 != timeout:
			# 2026-12-30
			# "Verify browser console errors in StorefrontVerifier":
			# https://github.com/dmitry-ai/harness/issues/1320
			eff_ver = ver_obj.with_env_options(ec) if hasattr(ver_obj, 'with_env_options') else ver_obj
			ver = eff_ver.verify(urls or ec.get('verify_urls') or (), asset_urls=assets or ec.get('critical_assets') or (), timeout=timeout, headers=cls.__env_verify_headers(ec))
			rec = orch.receipts.save(ec['name'], repo_heads=ctx['heads'], non_git_digests=ctx['ng'], payload_sha256=ctx['p_sha'], valid=bool(ver['valid']), checks=ver['checks'], conversation_id=str(getattr(args, 'conversation', '') or ''), owner=str(getattr(args, 'owner', '') or ''))
			# 2026-12-30
			# "Verify local Magento sales_sequence_profile suffix against port":
			# https://github.com/dmitry-ai/harness/issues/1321
			r: dict[str, Any] = {'env': env_name, 'errors': list(ver.get('errors') or ()), 'exit_code': 0 if ver['valid'] else 2, 'receipt': rec, 'sequence_suffix_check': ctx['sequence_suffix_check'], 'valid': bool(ver['valid']), 'verification': ver, 'vhost_check': ctx['vhost_check']}
		else:
			res = orch.verify_local(env_name=env_name, repo_heads=ctx['heads'], non_git_digests=ctx['ng'], payload_sha256=ctx['p_sha'], owner=getattr(args, 'owner', None), conversation_id=str(getattr(args, 'conversation', '') or ''))
			ver_errs = list((res.get('verification') or {}).get('errors') or ())
			# 2026-12-30
			# "Verify local Magento sales_sequence_profile suffix against port":
			# https://github.com/dmitry-ai/harness/issues/1321
			r = {**res, 'env': env_name, 'errors': ver_errs, 'exit_code': 0 if res.get('valid') else 2, 'sequence_suffix_check': ctx['sequence_suffix_check'], 'vhost_check': ctx['vhost_check']}
		return r
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`MagentoCliAdapter.__exec_deploy_run()`
	# @used-by :meth:`MagentoCliAdapter.exec_verify_local()`
	# @used-by tests/21–40/32.py::T32::t10
	@staticmethod
	def collect_non_git_digests(project_root: Path | str, payload_dir: Path | str | None, *, config: Any=None) -> dict[str, str]:
		r: dict[str, str] = {}
		if None is not payload_dir:
			ws = PayloadWorkspace.load(project_root, payload_dir)
			cfg = config if None is not config else MagentoProjectConfig.load(project_root)
			r = PayloadProvenanceValidator.compute_non_git_digests(ws, cfg)
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.__exec_deploy_run()`
	# @used-by :meth:`MagentoCliAdapter.exec_verify_local()`
	# @used-by tests/1–20/17.py::T17::t15
	@classmethod
	def collect_repo_heads(cls, project_root: Path | str, *, store_root: Path | str | None=None, head_reader: Callable[[Path], str] | None=None) -> dict[str, str]:
		proj = Path(project_root).resolve()
		reader = head_reader if None is not head_reader else (lambda rep: str(df_git_read_text(rep, 'rev-parse', 'HEAD') or '').strip())
		heads: dict[str, str] = {}
		for repo in cls.__collect_candidate_repos(proj, store_root):
			sha = str(reader(repo) or '').strip()
			if sha:
				heads[repo.as_posix()] = sha
		return heads
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by tests/101–120/118.py::T118::t10
	# @used-by tests/1–20/17.py::T17::t11
	# @used-by tests/1–20/17.py::T17::t13
	# @used-by tests/1–20/17.py::T17::t14
	# @used-by tests/1–20/17.py::T17::t15
	# @used-by tests/1–20/17.py::T17::t17
	# @used-by tests/1–20/17.py::T17::t3
	# @used-by tests/21–40/32.py::T32::t8
	# @used-by tests/21–40/32.py::T32::t9
	# @used-by tests/21–40/40.py::T40::t5
	@classmethod
	def exec_deploy(cls, args: Any, *, orchestrator_factory: Callable[..., Any] | None=None, head_reader: Callable[[Path], str] | None=None, recoverer_factory: Callable[..., Any] | None=None) -> dict[str, Any]:
		action = str(getattr(args, 'action', '') or '').strip().lower()
		if 'stage' == action:
			r = cls.__exec_deploy_stage(args, orchestrator_factory=orchestrator_factory)
		elif 'run' == action:
			r = cls.__exec_deploy_run(args, orchestrator_factory=orchestrator_factory, head_reader=head_reader)
		elif 'verify-local' == action:
			r = cls.exec_verify_local(args, orchestrator_factory=orchestrator_factory, head_reader=head_reader)
		# 2026-12-28
		# "Add bounded-flock idempotent magento-deploy recover command":
		# https://github.com/dmitry-ai/harness/issues/1186
		elif 'recover' == action:
			r = cls.__exec_deploy_recover(args, recoverer_factory=recoverer_factory)
		else:
			raise ValueError(f'Unknown magento-deploy action: {args.action!r}')
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by unused
	@classmethod
	def exec_deploy_lease(cls, args: Any, *, orchestrator_factory: Callable[..., Any] | None=None) -> dict[str, Any]:
		orch = orchestrator_factory(args.project) if None is not orchestrator_factory else MagentoDeployOrchestrator(args.project)
		action = str(getattr(args, 'action', '') or '').strip().lower()
		env_name = str(getattr(args, 'env', '') or '').strip()
		if 'status' == action and ((not env_name) or 'all' == env_name.lower()):
			r: dict[str, Any] = {'action': 'status', 'envs': {name: orch.lease_action('status', name)['lease'] for name in orch.registry.env_names()}, 'valid': True}
		elif (not env_name) or 'all' == env_name.lower():
			r = {'action': action, 'errors': [f'MISSING_ENV: --env <name> is required for magento-deploy-lease {action}'], 'valid': False}
		else:
			r = orch.lease_action(action, env_name, owner=str(getattr(args, 'owner', '') or ''), force=bool(getattr(args, 'force', False)), reason=str(getattr(args, 'reason', '') or ''))
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by unused
	@classmethod
	def exec_module_release_check(cls, args: Any, *, spec_factory: Callable[[], Any] | None=None) -> dict[str, Any]:
		spec = spec_factory() if None is not spec_factory else ModuleReleaseSpecification()
		return spec.evaluate_target(args.target, module_filters=args.module or (), offline=bool(args.offline))
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by tests/101–120/104.py::T104::t11
	# @used-by tests/1–20/16.py::T16::t13
	# @used-by tests/21–40/38.py::T38::t4
	# @used-by tests/41–60/46.py::T46::t5
	# @used-by tests/41–60/46.py::T46::t9
	@classmethod
	def exec_sync(cls, args: Any, *, synchronizer_factory: Callable[..., Any] | None=None, reconciler_factory: Callable[..., Any] | None=None, pruner_factory: Callable[..., Any] | None=None) -> dict[str, Any]:
		action = str(getattr(args, 'action', '') or '').strip().lower()
		store, m2v = (getattr(args, 'store_root', None), getattr(args, 'm2_versions_root', None))
		if 'reconcile-gitignore' == action:
			sync = synchronizer_factory(args.project, store_root=store, local_versions_root=m2v) if None is not synchronizer_factory else GitignoreRegistrySynchronizer.for_project(args.project, store_root=store, local_versions_root=m2v)
			# 2026-12-28
			# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
			# https://github.com/dmitry-ai/harness/issues/1140
			r: dict[str, Any] = sync.sync(check=True)
		elif 'stage-core-baseline' == action:
			r = cls.__exec_stage_baseline(args, store, m2v)
		# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
		# 2026-12-27
		# "Add confined remote log pruning to magento-sync":
		# https://github.com/dmitry-ai/harness/issues/1116
		elif action in ('audit-drift', 'inspect-remote', 'prune-logs', 'pull-snapshot'):
			env_name = str(getattr(args, 'env', '') or '').strip()
			if not env_name:
				r = {'action': action, 'errors': [f'MISSING_ENV: --env is required for magento-sync {action}'], 'valid': False}
			else:
				rec = (pruner_factory or MagentoLogPruner)(args.project) if 'prune-logs' == action else (reconciler_factory or MagentoSnapshotReconciler)(args.project, store_root=store, local_versions_root=m2v)
				r = cls.__exec_sync_remote(args, action, rec, env_name)
		else:
			raise ValueError(f'Unknown magento-sync action: {args.action!r}')
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`MagentoCliAdapter.exec_deploy()`
	# @used-by tests/161–180/163.py::T163::t5
	# @used-by tests/161–180/163.py::T163::t6
	# @used-by tests/161–180/167.py::T167::t6
	# @used-by tests/1–20/17.py::T17::t13
	# @used-by tests/1–20/17.py::T17::t14
	# @used-by tests/21–40/32.py::T32::t12
	# @used-by tests/21–40/32.py::T32::t8
	# @used-by tests/61–80/67.py::T67::t5
	# @used-by tests/61–80/67.py::T67::t6
	@classmethod
	def exec_verify_local(cls, args: Any, *, orchestrator_factory: Callable[..., Any] | None=None, verifier_factory: Callable[[], Any] | None=None, head_reader: Callable[[Path], str] | None=None) -> dict[str, Any]:
		store_arg = getattr(args, 'store_root', None)
		ver_obj = verifier_factory() if None is not verifier_factory else StorefrontVerifier()
		orch = orchestrator_factory(args.project) if None is not orchestrator_factory else MagentoDeployOrchestrator(args.project, store_root=store_arg, verifier=ver_obj)
		env_name = str(getattr(args, 'env', '') or 'local').strip()
		heads = cls.collect_repo_heads(args.project, store_root=store_arg, head_reader=head_reader)
		pdir = getattr(args, 'payload_dir', None)
		p_sha = PayloadWorkspace.load(args.project, pdir).payload_sha256() if None is not pdir else ''
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		ng = cls.collect_non_git_digests(args.project, pdir, config=orch.config if hasattr(orch, 'config') else None)
		# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
		# 2026-12-30
		# "Verify local Magento sales_sequence_profile suffix against port":
		# https://github.com/dmitry-ai/harness/issues/1321
		ec = orch.registry.get(env_name)
		pre = cls.__evaluate_local_preflight(args, ec, store_arg)
		if pre['valid']:
			r = cls.__run_verify_http(args, orch, ver_obj, {'ec': ec, 'env_name': env_name, 'heads': heads, 'ng': ng, 'p_sha': p_sha, 'sequence_suffix_check': pre['sequence_suffix_check'], 'vhost_check': pre['vhost_check']})
		else:
			rec = orch.receipts.save(ec['name'], repo_heads=heads, non_git_digests=ng, payload_sha256=p_sha, valid=False, checks=pre['checks'], conversation_id=str(getattr(args, 'conversation', '') or ''), owner=str(getattr(args, 'owner', '') or ''))
			r = {'env': env_name, 'errors': list(pre['errors']), 'exit_code': 2, 'receipt': rec, 'sequence_suffix_check': pre['sequence_suffix_check'], 'valid': False, 'verification': {'checks': [], 'errors': [], 'valid': False}, 'vhost_check': pre['vhost_check']}
		return r
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by tests/1–20/17.py::T17::t13
	@staticmethod
	def format_deploy_text(res: Mapping[str, Any], _args: Any=None) -> str:
		parts = [f"magento valid={res.get('valid')}", f"env={res.get('env') or '-'}", f"dry_run={bool(res.get('dry_run'))}"]
		plan = res.get('plan')
		if isinstance(plan, Mapping) and plan.get('strategy'):
			parts.append(f"strategy={plan['strategy']}")
		if 'in_sync' in res:
			parts.append(f"in_sync={res['in_sync']}")
		if 'extracted_files' in res:
			parts.append(f"extracted_files={res['extracted_files']}")
		lines = [' '.join(parts)]
		lines.extend((f'- ERROR: {err}' for err in res.get('errors') or ()))
		return '\n'.join(lines) + '\n'
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by unused
	@staticmethod
	def format_module_release_text(res: dict[str, Any], _args: Any=None) -> str:
		return ModuleReleaseSpecification.format_text(res)