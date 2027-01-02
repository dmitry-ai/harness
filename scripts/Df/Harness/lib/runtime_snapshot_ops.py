# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Runtime.CanaryProbe import CanaryProbe
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
from Df.Harness.Runtime.CanaryWorkspaceBuilder import CanaryWorkspaceBuilder
from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
from Df.Harness.lib.path_resolve import dfh_tool_path, dfh_var_value
from Df.Harness.lib.runtime_launcher_templates import dfh_git_hook_shell_wrapper
# 2027-01-02
# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1692
from Df.Harness.lib.storage import dfh_local_dir_for, dfh_replace_bytes
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
ARCHIVE_TARGETS = ('apps', 'scripts', 'paths.json', 'runtime.json')
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
CANARY_RELEASE_RUNNER = Path(__file__).resolve().parent / 'canary_release_runner.py'
# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
DEFAULT_KEEP_RELEASES = 2
# 2026-12-30
# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
# https://github.com/dmitry-ai/harness/issues/1427
GIT_HOOK_NAMES = ('pre-commit', 'commit-msg', 'pre-push', 'post-merge', 'post-checkout')
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
REQUIRED_ENTRYPOINTS = ('check_markdown_slop.py', 'check_rules_and_server_gate.py', 'check_pre_invocation.py', 'check_stop_gate.py', 'git_shim.py')
# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
# @used-by :func:`dfh_safe_extract_tar()`
def _is_excluded_archive_member(name: str) -> bool:
	norm = str(name or '').replace('\\', '/').lstrip('./')
	return 'scripts/shim' == norm or norm.startswith('scripts/shim/')
# 2026-12-30
# "Fsync extracted runtime snapshot release files in dfh_safe_extract_tar":
# https://github.com/dmitry-ai/harness/issues/1435
# @used-by :func:`dfh_safe_extract_tar()`
def _write_synced_bytes(target: Path, payload: bytes) -> None:
	skip = False
	if '1' == os.environ.get('HARNESS_TEST_NO_FSYNC'):
		try:
			skip = target.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			skip = False
	with target.open('wb') as fh:
		fh.write(payload)
		fh.flush()
		if not skip:
			os.fsync(fh.fileno())
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.__getattr__()`
# @used-by :func:`dfh_finalize_native_install()`
# @used-by :mod:`agent_tools.runtime_snapshot`
def dfh_check_runtime_snapshot(primary: str | Path, *, store_dir: str | Path | None=None) -> dict:
	prim_p = Path(primary).resolve()
	store = dfh_runtime_store_dir(prim_p, store_dir=store_dir)
	ptr = dfh_read_pointer(store)
	cur, prev = (ptr.get('current'), ptr.get('previous'))
	cur_ok = bool(cur and (store / 'releases' / str(cur) / 'scripts').is_dir())
	head = dfh_git_read(prim_p, 'rev-parse', 'HEAD').stdout.decode('utf-8', errors='replace').strip() if dfh_has_git_head(prim_p) else None
	return {'active': cur_ok, 'current': cur, 'head': head, 'previous': prev, 'stale': bool(cur and head and cur != head), 'store_dir': store.as_posix(), 'valid': (not ptr) or cur_ok}
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__activate_release()`
# @used-by tests/181–200/192.py::T192::t6
def dfh_deploy_git_hooks(store: Path, primary: Path) -> Path:
	gh_dir = store / 'git_hooks'
	gh_dir.mkdir(parents=True, exist_ok=True)
	dfh_replace_bytes(gh_dir / 'harness_git_hook_launcher.py', LauncherRenderer(primary, store_dir=store, kind='git_hook').run().encode('utf-8'))
	for hname in GIT_HOOK_NAMES:
		hp = gh_dir / hname
		dfh_replace_bytes(hp, dfh_git_hook_shell_wrapper(hname).encode('utf-8'))
		try:
			hp.chmod(hp.stat().st_mode | 0o755)
		except OSError:
			pass
	return gh_dir
# @used-by :func:`dfh_ensure_repo_git_hooks()`
# @used-by :mod:`agent_tools.runtime_snapshot`
def dfh_effective_git_hooks_dir(fallback_dir: str | Path | None=None, *, store_dir: str | Path | None=None, primary: str | Path | None=None) -> Path:
	env_store = os.environ.get('HARNESS_RUNTIME_STORE')
	if None is not store_dir:
		store = Path(store_dir).resolve()
	elif env_store and env_store.strip():
		store = Path(env_store.strip()).resolve()
	else:
		store = dfh_runtime_store_dir(primary)
	cand = store / 'git_hooks'
	if (cand / 'harness_git_hook_launcher.py').is_file() and (cand / 'pre-commit').is_file():
		r = cand.resolve()
	elif None is not fallback_dir:
		r = Path(fallback_dir).resolve()
	else:
		r = dfh_tool_path('git_hooks_dir').resolve()
	return r
# @used-by :meth:`Df.Harness.Git.HookInstaller.HookInstaller.install()`
# @used-by :mod:`agent_tools.runtime_snapshot`
def dfh_ensure_repo_git_hooks(repo_root: Path, main_repo: Path, fallback_dir: Path) -> Path | None:
	r: Path | None = None
	hooks_dir = dfh_effective_git_hooks_dir(fallback_dir)
	if (repo_root / '.git').exists() and hooks_dir.is_dir():
		try:
			for hname in GIT_HOOK_NAMES:
				hp = hooks_dir / hname
				if hp.is_file():
					hp.chmod(hp.stat().st_mode | 0o755)
			dfh_set_local_hooks_path(main_repo, hooks_dir)
			r = hooks_dir
		except OSError:
			r = None
	return r
# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__stage_and_check()`
def dfh_export_git_archive(repo: Path, staging: Path, *, commit_ref: str='HEAD') -> str:
	ref = str(commit_ref or 'HEAD').strip() or 'HEAD'
	sha = dfh_git_read(repo, 'rev-parse', '--verify', ref).stdout.decode('utf-8', errors='replace').strip()
	present = [t for t in ARCHIVE_TARGETS if t in set(dfh_git_read(repo, 'ls-tree', '--name-only', ref).stdout.decode('utf-8', errors='replace').splitlines())]
	if 'scripts' not in present:
		raise ValueError(f'{ref} in {repo} has no tracked scripts/ directory')
	arc_proc = dfh_git_read(repo, 'archive', '--format=tar', ref, '--', *present)
	staging.mkdir(parents=True, exist_ok=True)
	with tarfile.open(fileobj=io.BytesIO(arc_proc.stdout), mode='r:') as tf:
		dfh_safe_extract_tar(tf, staging)
	return sha
# @used-by :func:`agent_tools.runtime_snapshot.finalize_native_install()`
def dfh_finalize_native_install(result: dict, primary: Path, *, check: bool, promote_fn: Any=None) -> dict:
	if check:
		snap = dfh_check_runtime_snapshot(primary)
		result['runtime_snapshot'] = snap
		if not snap['valid']:
			result['valid'] = False
			result['issues'].append({'file': str(Path(snap['store_dir']) / 'current.json'), 'message': 'Active runtime snapshot pointer references a missing release directory'})
	elif result.get('valid'):
		from Df.Harness.Runtime.SnapshotPromoter import SnapshotPromoter
		snap = promote_fn(primary) if None is not promote_fn else SnapshotPromoter(primary).run()
		result['runtime_snapshot'] = snap
		if not snap.get('valid'):
			result['valid'] = False
			result['issues'].append({'file': str(primary), 'message': f"Runtime snapshot promotion failed: {snap.get('error', 'unknown error')}"})
	return result
# @used-by :func:`dfh_check_runtime_snapshot()`
# @used-by :func:`dfh_export_git_archive()`
# @used-by :func:`dfh_has_git_head()`
def dfh_git_read(repo: Path, *args: str) -> subprocess.CompletedProcess:
	env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=30, check=False, creationflags=NO_WINDOW)
	if 0 != proc.returncode:
		joined = ' '.join(args)
		raise RuntimeError(proc.stderr.decode('utf-8', errors='replace').strip() or f'git {joined} failed')
	return proc
# @used-by :func:`dfh_check_runtime_snapshot()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.run()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.stage_and_validate()`
def dfh_has_git_head(repo: Path) -> bool:
	r = False
	if (repo / '.git').exists():
		try:
			dfh_git_read(repo, 'rev-parse', '--verify', 'HEAD')
			r = True
		except (OSError, RuntimeError, subprocess.SubprocessError):
			r = False
	return r
# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__is_governed_rel()`
# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__evaluate_main_checkout()`
# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__is_intermediary_rel()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__is_protected_main_checkout()`
# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__stage_snapshot_before_merge()`
# @used-by :mod:`agent_tools.runtime_snapshot`
# @used-by tests/41–60/42.py
# @used-by tests/41–60/53.py
def dfh_is_harness_code_repo(repo: str | Path) -> bool:
	p = Path(repo).resolve()
	return (p / 'paths.json').is_file() and (p / 'runtime.json').is_file() and (p / 'scripts/check_rules_and_server_gate.py').is_file()
# @used-by :func:`dfh_check_runtime_snapshot()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__activate_release()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__promote_locked()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__stage_in_store()`
def dfh_read_pointer(store: Path) -> dict:
	ptr_file = store / 'current.json'
	r: dict = {}
	if ptr_file.is_file():
		try:
			parsed = json.loads(ptr_file.read_text(encoding='utf-8-sig'))
			if isinstance(parsed, dict):
				r = parsed
		except (OSError, ValueError):
			r = {}
	return r
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__activate_release()`
def dfh_rotate_releases(releases_dir: Path, keep: int, protected: set[str]) -> list[str]:
	pruned: list[str] = []
	if releases_dir.is_dir():
		dirs = sorted((p for p in releases_dir.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime_ns, reverse=True)
		kept = set(protected)
		for cand in dirs:
			if len(kept) < max(1, int(keep)):
				kept.add(cand.name)
		for cand in dirs:
			if cand.name not in kept:
				shutil.rmtree(cand, ignore_errors=True)
				pruned.append(cand.name)
	return pruned
# @used-by :func:`dfh_check_runtime_snapshot()`
# @used-by :func:`dfh_effective_git_hooks_dir()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.run()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.stage_and_validate()`
# @used-by :mod:`agent_tools.runtime_snapshot`
# @used-by tests/241–260/260.py::T260::t11
def dfh_runtime_store_dir(primary: str | Path | None=None, *, store_dir: str | Path | None=None) -> Path:
	if None is not store_dir:
		r = Path(store_dir).resolve()
	else:
		prim_p = Path(primary).resolve() if None is not primary else Path(dfh_var_value('HARNESS_CODE')).resolve()
		# 2027-01-02
		# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
		# https://github.com/dmitry-ai/harness/issues/1692
		r = (dfh_local_dir_for(prim_p) / 'runtime-snapshots').resolve()
	return r
# @used-by :func:`dfh_export_git_archive()`
# @used-by tests/181–200/192.py::T192::t12
def dfh_safe_extract_tar(tf: tarfile.TarFile, dest: Path) -> None:
	base = dest.resolve()
	for member in tf.getmembers():
		# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
		if _is_excluded_archive_member(member.name):
			continue
		target = (base / member.name).resolve()
		if not target.is_relative_to(base):
			raise ValueError(f'Unsafe archive member path: {member.name}')
		if member.isdir():
			target.mkdir(parents=True, exist_ok=True)
		elif member.isfile():
			target.parent.mkdir(parents=True, exist_ok=True)
			src = tf.extractfile(member)
			if None is not src:
				# 2026-12-30
				# "Fsync extracted runtime snapshot release files in dfh_safe_extract_tar":
				# https://github.com/dmitry-ai/harness/issues/1435
				with src:
					_write_synced_bytes(target, src.read())
# @used-by :func:`dfh_ensure_repo_git_hooks()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__activate_release()`
def dfh_set_local_hooks_path(main_repo: Path, hooks_dir: Path) -> None:
	from agent_tools.shell_audit import normalize_host_path
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(main_repo), 'config', '--local', '--get', 'core.hooksPath'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=NO_WINDOW)
	current = (proc.stdout or '').strip()
	if (not current) or normalize_host_path(current).resolve() != hooks_dir.resolve():
		subprocess.run(['git', '-C', str(main_repo), 'config', '--local', 'core.hooksPath', str(hooks_dir)], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=False, creationflags=NO_WINDOW)
# @used-by :func:`agent_tools.runtime_snapshot._validate_staged_release()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__stage_and_check()`
# @used-by tests/61–80/72.py::T72::t7
def dfh_validate_staged_release(staging: Path, canonical_primary: Path, entrypoints: tuple[str, ...], *, run_canary: bool=True, canary_fn: Any=None) -> tuple[bool, str]:
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	try:
		with tempfile.TemporaryDirectory() as td:
			bdr = CanaryWorkspaceBuilder(Path(td))
			spec_f = bdr.write_spec(bdr.build_release_validation_spec(staging, canonical_primary, entrypoints), 'validate-spec.json')
			proc = subprocess.run([sys.executable, '-I', str(CANARY_RELEASE_RUNNER), str(spec_f)], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60, check=False, creationflags=NO_WINDOW)
		detail = (proc.stderr or proc.stdout or '').strip()
		if 0 != proc.returncode:
			r = (False, detail)
		elif not run_canary:
			r = (True, '')
		else:
			r = canary_fn(staging) if None is not canary_fn else CanaryProbe(staging).run()
	except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
		r = (False, f'Staged release validation failed: {exc}')
	return r
