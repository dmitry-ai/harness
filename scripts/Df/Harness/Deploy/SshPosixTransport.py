# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
# 2026-12-30 "Default Cygwin SSH subprocess HOME from SHELL_HOME in SshPosixTransport":
# https://github.com/dmitry-ai/harness/issues/1370
from agent_tools.path_registry import tool_path, var_value
import base64
# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
import hashlib
import io
# 2026-12-30 "Default Cygwin SSH subprocess HOME from SHELL_HOME in SshPosixTransport":
# https://github.com/dmitry-ai/harness/issues/1370
import os
import posixpath
import subprocess
import tarfile
import threading
import time
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class SshPosixTransport:
	__DEFAULT_OPTS = ('-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=30', '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=6')
	# 2026-12-30 "Enrich Cygwin SSH exit-255 ENOBUFS stderr diagnostics in SshPosixTransport":
	# https://github.com/dmitry-ai/harness/issues/1372
	__ENOBUFS_HINT = 'Cygwin SSH ENOBUFS (wsock_events exhausted): inspect and stop orphaned ssh-agent.exe processes and verify flock-guarded agent startup in SHELL_HOME/.bashrc.'
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoLogPruner.MagentoLogPruner.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__init__()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by tests/101–120/104.py::T104::t6
	# @used-by tests/101–120/117.py::T117::t4
	# @used-by tests/101–120/118.py::T118::t11
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/101–120/118.py::T118::t9
	# @used-by tests/121–140/129.py::T129::t3
	# @used-by tests/1–20/15.py::T15::_fake_transport
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/16.py::T16::_stream_transport
	# @used-by tests/1–20/16.py::T16::t3
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t8
	# @used-by tests/1–20/17.py::T17::t16
	# @used-by tests/1–20/17.py::T17::t5
	# @used-by tests/1–20/7.py::T7::_make_orchestrator
	# @used-by tests/1–20/7.py::T7::t15
	# @used-by tests/1–20/7.py::T7::t17
	# @used-by tests/1–20/7.py::T7::t5
	# @used-by tests/201–220/202.py::T202::t3
	# @used-by tests/21–40/30.py::T30::_make_stub_orch
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/32.py::T32::t13
	# @used-by tests/21–40/32.py::T32::t2
	# @used-by tests/21–40/38.py::T38::t1
	# @used-by tests/21–40/38.py::T38::t2
	# @used-by tests/21–40/38.py::T38::t4
	# @used-by tests/21–40/38.py::T38::t6
	# @used-by tests/21–40/40.py::T40::_sync_orch
	# @used-by tests/21–40/40.py::T40::t2
	# @used-by tests/21–40/40.py::T40::t4
	# @used-by tests/21–40/40.py::T40::t9
	# @used-by tests/41–60/46.py::T46::_transport
	# @used-by tests/41–60/46.py::T46::t11
	def __init__(self, *, ssh_exe: Path | str | None=None, ssh_options: Sequence[str]=(), runner_fn: Callable[..., Any] | None=None, stream_runner_fn: Callable[..., tuple[int, str, bool]] | None=None, project_root: Path | str | None=None) -> None:
		# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
		self.__ssh_exe: Path | None = Path(ssh_exe) if None is not ssh_exe else None
		self.__project_root = project_root
		self.__ssh_options = tuple((str(x) for x in ssh_options)) if ssh_options else self.__DEFAULT_OPTS
		self.__runner = runner_fn if None is not runner_fn else self.__default_runner
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		self.__stream_runner = stream_runner_fn if None is not stream_runner_fn else self.__default_stream_runner
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.run_script()`
	# @used-by :meth:`SshPosixTransport.stream_script_to_file()`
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
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.capture()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__execute_detached_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__recover_failed_launch()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._execute_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__execute_and_verify()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoLogPruner.MagentoLogPruner.prune_logs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.inspect_remote()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._run_post_deploy_command()`
	# @used-by tests/1–20/7.py::T7::t15
	# @used-by tests/1–20/7.py::T7::t17
	# @used-by tests/1–20/7.py::T7::t5
	# @used-by tests/21–40/32.py::T32::t13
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
		# 2026-12-30 "Enrich Cygwin SSH exit-255 ENOBUFS stderr diagnostics in SshPosixTransport":
		# https://github.com/dmitry-ai/harness/issues/1372
		err_t = self.__enrich_stderr(rc, err_t)
		return {'argv': argv, 'duration_seconds': round(time.monotonic() - t0, 3), 'exit_code': rc, 'ok': 0 == rc and (not timed_out), 'stderr': err_t, 'stdout': out_t, 'timed_out': timed_out}
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__stream_and_finalize()`
	# @used-by tests/121–140/129.py::T129::t3
	# @used-by tests/1–20/7.py::T7::t17
	# @used-by tests/21–40/32.py::T32::t13
	# @used-by tests/21–40/32.py::T32::t2
	def stream_script_to_file(self, ssh_target: str, script: str, output_path: Path | str, *, confinement_prefix: str='', deploy_key: str='', env_vars: Mapping[str, str] | None=None, unset_vars: Sequence[str]=(), ssh_options: Sequence[str]=(), timeout: float=600.0, max_bytes: int=536870912, chunk_size: int=65536) -> dict[str, Any]:
		if confinement_prefix:
			self.assert_confined(confinement_prefix, confinement_prefix)
		argv, out, limit = (self.build_ssh_argv(ssh_target, extra_options=ssh_options), Path(output_path).resolve(), max(1, int(max_bytes)))
		payload = self.__prepend_env_header(script, deploy_key=deploy_key, env_vars=env_vars, unset_vars=unset_vars).encode('utf-8')
		out.parent.mkdir(parents=True, exist_ok=True)
		t0, written, limit_hit, err_msg, ok = (time.monotonic(), 0, False, '', False)
		# 2026-12-29
		# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
		# https://github.com/dmitry-ai/harness/issues/1231
		try:
			with out.open('wb') as fh:
				# @used-by :meth:`SshPosixTransport.stream_script_to_file()`
				def _write(chunk: bytes) -> None:
					nonlocal written
					written += len(chunk)
					if limit < written:
						raise OverflowError(f'STREAM_MAX_BYTES_EXCEEDED: {written} > {limit}')
					fh.write(chunk)
				try:
					rc, err_t, timed_out = self.__stream_runner(argv, input_bytes=payload, on_chunk=_write, timeout=timeout, chunk_size=chunk_size) if self.__stream_runner == self.__default_stream_runner else self.__stream_runner(argv, input_bytes=payload, on_chunk=_write, timeout=timeout)
				except OverflowError as exc:
					rc, err_t, timed_out, limit_hit, err_msg = (122, '', False, True, str(exc))
				except (subprocess.TimeoutExpired, TimeoutError) as exc:
					rc, err_t, timed_out = (124, f'SSH stream timed out after {timeout}s ({exc})', True)
			# 2026-12-30 "Enrich Cygwin SSH exit-255 ENOBUFS stderr diagnostics in SshPosixTransport":
			# https://github.com/dmitry-ai/harness/issues/1372
			ok, err_t = (0 == rc and (not timed_out) and (not limit_hit), self.__enrich_stderr(rc, err_t))
		finally:
			if not ok:
				out.unlink(missing_ok=True)
		return {'argv': argv, 'bytes_written': written, 'duration_seconds': round(time.monotonic() - t0, 3), 'error': err_msg or (err_t if not ok else ''), 'exit_code': rc, 'limit_exceeded': limit_hit, 'ok': ok, 'output_path': out.as_posix(), 'stderr': err_t, 'timed_out': timed_out}
	# 2026-12-30 "Default Cygwin SSH subprocess HOME from SHELL_HOME in SshPosixTransport":
	# https://github.com/dmitry-ai/harness/issues/1370
	# @used-by :meth:`SshPosixTransport.__default_runner()`
	# @used-by :meth:`SshPosixTransport.__default_stream_runner()`
	@staticmethod
	def __build_subprocess_env() -> dict[str, str]:
		env = dict(os.environ)
		if not env.get('HOME', '').strip():
			with suppress(KeyError, OSError, ValueError):
				shell_home = str(var_value('SHELL_HOME') or '').strip()
				if shell_home:
					env['HOME'] = shell_home
		return env
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`SshPosixTransport.__finish_stream_proc()`
	@staticmethod
	def __close_stream_pipes(proc: subprocess.Popen[bytes]) -> None:
		for pipe in (proc.stdin, proc.stdout, proc.stderr):
			if None is not pipe:
				with suppress(OSError):
					pipe.close()
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.__init__()`
	@staticmethod
	def __default_runner(argv: list[str], *, input_text: str | None=None, timeout: float=600.0) -> subprocess.CompletedProcess[str]:
		# 2026-12-30 "Default Cygwin SSH subprocess HOME from SHELL_HOME in SshPosixTransport":
		# https://github.com/dmitry-ai/harness/issues/1370
		kw: dict[str, Any] = {'capture_output': True, 'check': False, 'creationflags': _NO_WINDOW, 'encoding': 'utf-8', 'env': SshPosixTransport.__build_subprocess_env(), 'errors': 'replace', 'text': True, 'timeout': timeout}
		if None is not input_text:
			r = subprocess.run(argv, input=input_text, **kw)
		else:
			r = subprocess.run(argv, stdin=subprocess.DEVNULL, **kw)
		return r
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# 2026-12-29
	# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
	# https://github.com/dmitry-ai/harness/issues/1231
	# @used-by :meth:`SshPosixTransport.__init__()`
	# @used-by :meth:`SshPosixTransport.stream_script_to_file()`
	# @used-by tests/121–140/129.py::T129::t3
	# @used-by tests/21–40/32.py::T32::t10
	@classmethod
	def __default_stream_runner(cls, argv: list[str], *, input_bytes: bytes, on_chunk: Callable[[bytes], None], timeout: float=600.0, chunk_size: int=65536) -> tuple[int, str, bool]:
		# 2026-12-30 "Default Cygwin SSH subprocess HOME from SHELL_HOME in SshPosixTransport":
		# https://github.com/dmitry-ai/harness/issues/1370
		proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_NO_WINDOW, env=cls.__build_subprocess_env())
		err_buf, state, io_res = ([], {'timed_out': False}, (None, None, None))
		try:
			io_res = cls.__start_stream_io(proc, input_bytes, err_buf, max(1.0, float(timeout)), state)
			while None is not proc.stdout and (chunk := proc.stdout.read(max(4096, int(chunk_size)))):
				on_chunk(chunk)
		except BaseException:
			with suppress(OSError):
				proc.kill()
			raise
		finally:
			rc = cls.__finish_stream_proc(proc, io_res[0], io_res[1], io_res[2])
		err_txt = b''.join(err_buf).decode('utf-8', errors='replace')
		return (124 if state['timed_out'] else rc, err_txt, bool(state['timed_out']))
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`SshPosixTransport.__start_stream_io()`
	@staticmethod
	def __drain_err_pipe(stderr: Any, err_buf: list[bytes], limit: int=65536) -> None:
		kept = 0
		if None is not stderr:
			with suppress(OSError):
				while chunk := stderr.read(8192):
					if limit > kept:
						take = chunk[:limit - kept]
						err_buf.append(take)
						kept += len(take)
	# 2026-12-30 "Enrich Cygwin SSH exit-255 ENOBUFS stderr diagnostics in SshPosixTransport":
	# https://github.com/dmitry-ai/harness/issues/1372
	# @used-by :meth:`SshPosixTransport.run_script()`
	# @used-by :meth:`SshPosixTransport.stream_script_to_file()`
	@classmethod
	def __enrich_stderr(cls, rc: int, stderr: str) -> str:
		if 255 == rc and 'no buffer space available' in stderr.lower() and cls.__ENOBUFS_HINT not in stderr:
			r = f'{stderr.rstrip()}\n{cls.__ENOBUFS_HINT}' if stderr.strip() else cls.__ENOBUFS_HINT
		else:
			r = stderr
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.build_atomic_switch_script()`
	@classmethod
	def __expand_lines(cls, base: str, conf: str, uploads: Mapping[str, bytes], safe_id: str) -> tuple[list[str], list[tuple[str, str]]]:
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		stage_dir = cls.assert_confined(f'{base}/var/locks/.staging-{safe_id}', base)
		lines = [f'cd {cls.posix_quote(base)}', f'_DF_STAGE={cls.posix_quote(stage_dir)}', '_df_cleanup() { rm -rf "$_DF_STAGE" 2>/dev/null || true; }', 'trap _df_cleanup EXIT']
		swaps: list[tuple[str, str]] = []
		if uploads:
			ordered = sorted(uploads.items(), key=lambda kv: cls.__switch_order(kv[0]))
			items = [(f'f{idx:05d}', cls.assert_relative_target(base, rel, conf), content) for idx, (rel, content) in enumerate(ordered)]
			b64_tar = cls.__pack_stage_tar_b64(items)
			lines.append('rm -rf "$_DF_STAGE" && mkdir -p "$_DF_STAGE"')
			lines.append(f"base64 -d <<'__DF_TAR_{safe_id}__' | tar -xzf - -C \"$_DF_STAGE\"\n{b64_tar}\n__DF_TAR_{safe_id}__")
			for name, target, content in items:
				staged = cls.assert_confined(f'{stage_dir}/{name}', stage_dir)
				digest = hashlib.sha256(content).hexdigest()
				lines.append(f"printf '%s  %s\\n' {cls.posix_quote(digest)} {cls.posix_quote(staged)} | sha256sum -c - >/dev/null")
				lines.append(f'mkdir -p {cls.posix_quote(posixpath.dirname(target))}')
				swaps.append((staged, target))
		return (lines, swaps)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# 2026-12-29
	# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
	# https://github.com/dmitry-ai/harness/issues/1231
	# @used-by :meth:`SshPosixTransport.__default_stream_runner()`
	@classmethod
	def __finish_stream_proc(cls, proc: subprocess.Popen[bytes], t_in: threading.Thread | None, t_err: threading.Thread | None, timer: threading.Timer | None) -> int:
		if None is not timer:
			timer.cancel()
		try:
			rc = int(proc.wait(timeout=5))
		except subprocess.TimeoutExpired:
			with suppress(OSError):
				proc.kill()
			rc = int(proc.wait(timeout=5) or 124)
		for th in (t_in, t_err):
			if None is not th:
				th.join(timeout=2)
		cls.__close_stream_pipes(proc)
		return rc
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`SshPosixTransport.__expand_lines()`
	@staticmethod
	def __pack_stage_tar_b64(items: Sequence[tuple[str, str, bytes]]) -> str:
		buf = io.BytesIO()
		with tarfile.open(fileobj=buf, mode='w:gz', format=tarfile.USTAR_FORMAT) as tf:
			for name, _target, content in items:
				info = tarfile.TarInfo(name=name)
				info.size, info.mtime, info.mode = (len(content), 0, 0o644)
				tf.addfile(info, io.BytesIO(content))
		raw = base64.b64encode(buf.getvalue()).decode('ascii')
		return '\n'.join((raw[i:i + 76] for i in range(0, len(raw), 76)))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`SshPosixTransport.run_script()`
	# @used-by :meth:`SshPosixTransport.stream_script_to_file()`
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
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`SshPosixTransport.__default_stream_runner()`
	@classmethod
	def __start_stream_io(cls, proc: subprocess.Popen[bytes], input_bytes: bytes, err_buf: list[bytes], timeout: float, state: dict[str, bool]) -> tuple[threading.Thread, threading.Thread, threading.Timer]:
		# @used-by :meth:`SshPosixTransport.__start_stream_io()`
		def _feed() -> None:
			if None is not proc.stdin:
				with suppress(OSError):
					proc.stdin.write(input_bytes)
					proc.stdin.close()
		# @used-by :meth:`SshPosixTransport.__start_stream_io()`
		def _on_timeout() -> None:
			state['timed_out'] = True
			with suppress(OSError):
				proc.kill()
		t_in = threading.Thread(target=_feed, daemon=True)
		t_err = threading.Thread(target=cls.__drain_err_pipe, args=(proc.stderr, err_buf), daemon=True)
		timer = threading.Timer(timeout, _on_timeout)
		t_in.start()
		t_err.start()
		timer.start()
		return (t_in, t_err, timer)
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`SshPosixTransport.__expand_lines()`
	@staticmethod
	def __switch_order(rel_path: str) -> tuple[int, str]:
		low = str(rel_path).lower()
		tier = 0 if low.endswith('.php') else (1 if low.endswith(('.phtml', '.xml')) else 2)
		return (tier, rel_path)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.capture()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__recover_failed_launch()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_maintenance_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_snapshot_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__wrap_detached_launcher()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.build()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.build_recovery_script()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoLogPruner.MagentoLogPruner.prune_logs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__stream_and_finalize()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.inspect_remote()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.pull_snapshot()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._run_post_deploy_command()`
	# @used-by :meth:`SshPosixTransport.__expand_lines()`
	# @used-by :meth:`SshPosixTransport.assert_relative_target()`
	# @used-by :meth:`SshPosixTransport.build_atomic_switch_script()`
	# @used-by :meth:`SshPosixTransport.run_script()`
	# @used-by :meth:`SshPosixTransport.stream_script_to_file()`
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
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__pre_open_gate_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.build_restore_script()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoLogPruner.MagentoLogPruner.__validate_one()`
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
	# @used-by tests/21–40/32.py::T32::t1
	@classmethod
	def build_atomic_switch_script(cls, root_dir: str, confinement_prefix: str, uploads: Mapping[str, bytes], deletes: Sequence[str], *, run_id: str, post_switch_cmds: Sequence[str]=()) -> str:
		base = cls.assert_confined(root_dir, confinement_prefix)
		safe_id = ''.join((ch for ch in str(run_id or 'run') if ch.isalnum() or ch in ('-', '_'))) or 'run'
		lines, swaps = cls.__expand_lines(base, confinement_prefix, uploads, safe_id)
		lines.extend((f'mv -f {cls.posix_quote(tmp_p)} {cls.posix_quote(target)}' for tmp_p, target in swaps))
		lines.extend((str(cmd).strip() for cmd in post_switch_cmds if str(cmd or '').strip()))
		for rel in sorted(deletes):
			target = cls.assert_relative_target(base, rel, confinement_prefix)
			lines.append(f'rm -f {cls.posix_quote(target)}')
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		lines.append('rm -rf "$_DF_STAGE" 2>/dev/null || true')
		return '(\n' + '\n'.join(lines) + '\n)\n'
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.capture()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__recover_failed_launch()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__build_maintenance_plan()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_invocation()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_preflight_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_snapshot_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__composer_ssh_prefix()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__exit_handler_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__phase_preamble_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__php_subst()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__pre_open_gate_lines()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__scd_commands()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder.MagentoDeployPlanBuilder.__wrap_detached_launcher()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.build_recovery_script()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.build_restore_script()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoLogPruner.MagentoLogPruner.prune_logs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__build_stream_script()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__php_subshell()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.inspect_remote()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._run_post_deploy_command()`
	# @used-by :meth:`SshPosixTransport.__expand_lines()`
	# @used-by :meth:`SshPosixTransport.__prepend_env_header()`
	# @used-by :meth:`SshPosixTransport.build_atomic_switch_script()`
	# @used-by :meth:`SshPosixTransport.wrap_flock_script()`
	# @used-by tests/41–60/46.py::T46::t6
	@staticmethod
	def posix_quote(val: str) -> str:
		text = str(val)
		escaped = text.replace("'", "'\"'\"'")
		return f"'{escaped}'" if text else "''"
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