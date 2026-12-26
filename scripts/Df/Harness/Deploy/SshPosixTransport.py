# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from agent_tools.path_registry import tool_path
import base64
import posixpath
import subprocess
import time
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class SshPosixTransport:
	__DEFAULT_OPTS = ('-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=30', '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=6')
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__init__()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by tests/1–20/15.py::T15::_fake_transport
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/16.py::T16::t3
	# @used-by tests/1–20/16.py::T16::t4
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t8
	# @used-by tests/1–20/17.py::T17::t16
	# @used-by tests/1–20/17.py::T17::t5
	# @used-by tests/1–20/7.py::T7::_make_orchestrator
	# @used-by tests/1–20/7.py::T7::t15
	# @used-by tests/1–20/7.py::T7::t5
	# @used-by tests/21–40/30.py::T30::_make_stub_orch
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	def __init__(self, *, ssh_exe: Path | str | None=None, ssh_options: Sequence[str]=(), runner_fn: Callable[..., Any] | None=None, project_root: Path | str | None=None) -> None:
		# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
		self.__ssh_exe: Path | None = Path(ssh_exe) if None is not ssh_exe else None
		self.__project_root = project_root
		self.__ssh_options = tuple((str(x) for x in ssh_options)) if ssh_options else self.__DEFAULT_OPTS
		self.__runner = runner_fn if None is not runner_fn else self.__default_runner
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.__init__()`
	@staticmethod
	def __default_runner(argv: list[str], *, input_text: str | None=None, timeout: float=600.0) -> subprocess.CompletedProcess[str]:
		kw: dict[str, Any] = {'capture_output': True, 'check': False, 'creationflags': _NO_WINDOW, 'encoding': 'utf-8', 'errors': 'replace', 'text': True, 'timeout': timeout}
		if None is not input_text:
			r = subprocess.run(argv, input=input_text, **kw)
		else:
			r = subprocess.run(argv, stdin=subprocess.DEVNULL, **kw)
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.build_atomic_switch_script()`
	@classmethod
	def __expand_lines(cls, base: str, conf: str, uploads: Mapping[str, bytes], safe_id: str) -> tuple[list[str], list[tuple[str, str]]]:
		lines = [f'cd {cls.posix_quote(base)}', '_DF_TMPS=()', '_df_cleanup() { [ 0 -eq "${#_DF_TMPS[@]}" ] || rm -f "${_DF_TMPS[@]}" 2>/dev/null || true; }', 'trap _df_cleanup EXIT']
		swaps: list[tuple[str, str]] = []
		for rel, content in sorted(uploads.items()):
			target = cls.assert_relative_target(base, rel, conf)
			tmp_p = cls.assert_confined(f'{target}.df_tmp_{safe_id}', base)
			b64 = base64.b64encode(content).decode('ascii')
			lines.append(f'mkdir -p {cls.posix_quote(posixpath.dirname(target))}')
			lines.append(f'_DF_TMPS+=({cls.posix_quote(tmp_p)})')
			lines.append(f"printf '%s' {cls.posix_quote(b64)} | base64 -d > {cls.posix_quote(tmp_p)}")
			swaps.append((tmp_p, target))
		return (lines, swaps)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.run_script()`
	@classmethod
	def __prepend_env_header(cls, script: str, *, deploy_key: str='', env_vars: Mapping[str, str] | None=None, unset_vars: Sequence[str]=()) -> str:
		lines = ['set -euo pipefail']
		for var in unset_vars:
			clean = str(var or '').strip()
			if clean and clean.replace('_', '').isalnum():
				lines.append(f'unset {clean}')
		if deploy_key:
			ssh_cmd = f'ssh -i {cls.posix_quote(deploy_key)} -o IdentitiesOnly=yes -o BatchMode=yes'
			lines.append(f'export GIT_SSH_COMMAND={cls.posix_quote(ssh_cmd)}')
		for k, v in sorted((env_vars or {}).items()):
			if k and k.replace('_', '').isalnum():
				lines.append(f'export {k}={cls.posix_quote(str(v))}')
		clean_body = str(script or '').replace('\r\n', '\n').replace('\r', '\n')
		return '\n'.join((*lines, clean_body)) + '\n'
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__capture_remote_preflight()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__recover_failed_launch()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_maintenance_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__wrap_detached_launcher()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.build()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.pull_snapshot()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._run_post_deploy_command()`
	# @used-by :meth:`SshPosixTransport.__expand_lines()`
	# @used-by :meth:`SshPosixTransport.assert_relative_target()`
	# @used-by :meth:`SshPosixTransport.build_atomic_switch_script()`
	# @used-by :meth:`SshPosixTransport.run_script()`
	# @used-by tests/1–20/7.py::T7::t11
	# @used-by tests/1–20/7.py::T7::t12
	# @used-by tests/1–20/7.py::T7::t5
	@staticmethod
	def assert_confined(remote_path: str, confinement_prefix: str) -> str:
		raw_p = str(remote_path or '').strip().replace('\\', '/')
		raw_c = str(confinement_prefix or '').strip().replace('\\', '/')
		if not raw_p or not raw_c or (not raw_p.startswith('/')) or (not raw_c.startswith('/')):
			raise ValueError(f'Confined POSIX paths must be absolute: path={remote_path!r} prefix={confinement_prefix!r}')
		norm_p = posixpath.normpath('/' + raw_p.lstrip('/'))
		norm_c = posixpath.normpath('/' + raw_c.lstrip('/'))
		if not norm_c.rstrip('/') or (not norm_p.rstrip('/')):
			raise ValueError('confinement_prefix and remote_path cannot be filesystem root "/"')
		if norm_p != norm_c and (not norm_p.startswith(norm_c.rstrip('/') + '/')):
			raise ValueError(f'Remote path {remote_path!r} escapes confinement_prefix {confinement_prefix!r}')
		return norm_p
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__hyva_build_commands()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__pre_open_gate_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.build_restore_script()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__local_confined_hashes()`
	# @used-by :meth:`SshPosixTransport.__expand_lines()`
	# @used-by :meth:`SshPosixTransport.build_atomic_switch_script()`
	# @used-by tests/1–20/7.py::T7::t11
	@classmethod
	def assert_relative_target(cls, base_dir: str, rel_path: str, confinement_prefix: str) -> str:
		base = cls.assert_confined(base_dir, confinement_prefix)
		norm_rel = PayloadWorkspace.normalize_rel_path(rel_path)
		target = cls.assert_confined(posixpath.join(base, norm_rel), base)
		if target == base:
			raise ValueError(f'Target path {rel_path!r} resolves to root_dir itself')
		return cls.assert_confined(target, confinement_prefix)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_step_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__direct_upload_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.build_restore_script()`
	# @used-by tests/1–20/7.py::T7::t11
	# @used-by tests/1–20/7.py::T7::t12
	# @used-by tests/1–20/7.py::T7::t5
	@classmethod
	def build_atomic_switch_script(cls, root_dir: str, confinement_prefix: str, uploads: Mapping[str, bytes], deletes: Sequence[str], *, run_id: str, post_switch_cmds: Sequence[str]=()) -> str:
		base = cls.assert_confined(root_dir, confinement_prefix)
		safe_id = ''.join((ch for ch in str(run_id or 'run') if ch.isalnum() or ch in ('-', '_'))) or 'run'
		lines, swaps = cls.__expand_lines(base, confinement_prefix, uploads, safe_id)
		lines.extend((f'mv -f {cls.posix_quote(tmp_p)} {cls.posix_quote(target)}' for tmp_p, target in swaps))
		lines.append('_DF_TMPS=()')
		lines.extend((str(cmd).strip() for cmd in post_switch_cmds if str(cmd or '').strip()))
		for rel in sorted(deletes):
			target = cls.assert_relative_target(base, rel, confinement_prefix)
			lines.append(f'rm -f {cls.posix_quote(target)}')
		return '(\n' + '\n'.join(lines) + '\n)\n'
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.run_script()`
	# @used-by tests/1–20/17.py::T17::t16
	def build_ssh_argv(self, ssh_target: str, *, extra_options: Sequence[str]=()) -> list[str]:
		target = str(ssh_target or '').strip()
		if not target:
			raise ValueError('ssh_target is required for remote transport')
		# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
		if None is self.__ssh_exe:
			self.__ssh_exe = tool_path('ssh', project_root=self.__project_root)
		opts = tuple(extra_options) if extra_options else self.__ssh_options
		return [self.__ssh_exe.as_posix(), *opts, target, "tr -d '\\r' | bash -s"]
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__capture_remote_preflight()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__recover_failed_launch()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_maintenance_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_invocation()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__hyva_build_commands()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__phase_preamble_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__pre_open_gate_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__scd_commands()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__wrap_detached_launcher()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.build_restore_script()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__build_tar_script()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._run_post_deploy_command()`
	# @used-by :meth:`SshPosixTransport.__expand_lines()`
	# @used-by :meth:`SshPosixTransport.__prepend_env_header()`
	# @used-by :meth:`SshPosixTransport.build_atomic_switch_script()`
	# @used-by :meth:`SshPosixTransport.wrap_flock_script()`
	@staticmethod
	def posix_quote(val: str) -> str:
		text = str(val)
		escaped = text.replace("'", "'\"'\"'")
		return f"'{escaped}'" if text else "''"
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__capture_remote_preflight()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__execute_detached_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__recover_failed_launch()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._execute_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.pull_snapshot()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._run_post_deploy_command()`
	# @used-by tests/1–20/7.py::T7::t15
	# @used-by tests/1–20/7.py::T7::t5
	def run_script(self, ssh_target: str, script: str, *, confinement_prefix: str='', deploy_key: str='', env_vars: Mapping[str, str] | None=None, unset_vars: Sequence[str]=(), ssh_options: Sequence[str]=(), timeout: float=600.0) -> dict[str, Any]:
		if confinement_prefix:
			self.assert_confined(confinement_prefix, confinement_prefix)
		argv = self.build_ssh_argv(ssh_target, extra_options=ssh_options)
		payload = self.__prepend_env_header(script, deploy_key=deploy_key, env_vars=env_vars, unset_vars=unset_vars)
		t0 = time.monotonic()
		try:
			proc = self.__runner(argv, input_text=payload, timeout=timeout)
			rc, out_t, err_t, timed_out = (int(proc.returncode), str(proc.stdout or ''), str(proc.stderr or ''), False)
		except (subprocess.TimeoutExpired, TimeoutError) as exc:
			rc, out_t, err_t, timed_out = (124, str(getattr(exc, 'stdout', '') or ''), f'SSH transport timed out after {timeout}s ({exc})', True)
		return {'argv': argv, 'duration_seconds': round(time.monotonic() - t0, 3), 'exit_code': rc, 'ok': 0 == rc and (not timed_out), 'stderr': err_t, 'stdout': out_t, 'timed_out': timed_out}
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by tests/1–20/7.py::T7::t12
	# @used-by tests/1–20/7.py::T7::t5
	@classmethod
	def wrap_flock_script(cls, lock_file: str, inner_script: str, *, wait_seconds: int=900, cleanup_trap: str='') -> str:
		q_lock = cls.posix_quote(str(lock_file).strip())
		trap_line = f'trap {cls.posix_quote(cleanup_trap)} EXIT' if cleanup_trap else ''
		clean_inner = str(inner_script or '').replace('\r\n', '\n').replace('\r', '\n')
		lines = [f'mkdir -p "$(dirname {q_lock})"', f'exec 9>{q_lock}', f'flock -w {max(1, int(wait_seconds))} 9 || exit 75']
		if trap_line:
			lines.append(trap_line)
		lines.append(f'(\n{clean_inner}\n)')
		return '\n'.join(lines) + '\n'