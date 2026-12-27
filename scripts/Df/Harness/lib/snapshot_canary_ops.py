# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
from Df.Core.Git.SystemGitResolver import SystemGitResolver
# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
from Df.Harness.Runtime.CanaryStructuralBudget import CanaryStructuralBudget
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
from Df.Harness.Runtime.CanaryWorkspaceBuilder import CanaryWorkspaceBuilder
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
import json
import os
import subprocess
import sys
import tempfile
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
CANARY_AUDIT_RUNNER = Path(__file__).resolve().parent / 'canary_audit_runner.py'
CANARY_COMMITTED_FILES = CanaryStructuralBudget.COMMITTED_FILES
CANARY_MAX_SECONDS = CanaryStructuralBudget.DEPRECATED_CANARY_MAX_SECONDS
CANARY_MAX_SUBPROCESSES = CanaryStructuralBudget.MAX_SUBPROCESSES
CANARY_RELEASE_RUNNER = Path(__file__).resolve().parent / 'canary_release_runner.py'
DEFAULT_FALLBACK_SPIKE_THRESHOLD = 5
LARGE_CANARY_MAX_MEDIAN_SECONDS = CanaryStructuralBudget.DEPRECATED_LARGE_MAX_MEDIAN_SECONDS
LARGE_CANARY_RUNS = CanaryStructuralBudget.LARGE_CANARY_RUNS
LARGE_TRANSCRIPT_BYTES = CanaryStructuralBudget.LARGE_TRANSCRIPT_BYTES
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
# @used-by :func:`dfh_run_hook_spec_canary()`
def _evaluate_hook_spec_report(report: dict) -> list[str]:
	from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
	from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
	# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
	from Df.Harness.Gate.NestedWorkspaceCanarySpecification import NestedWorkspaceCanarySpecification
	from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
	errs: list[str] = list(report.get('errors') or ())
	for hname, mods in (report.get('hook_modules') or {}).items():
		errs.extend(HookStartupBudgetSpecification.evaluate_importtime(hname, mods))
	if None is not report.get('canonical_hooks'):
		errs.extend(HookManifestOverlapSpecification.evaluate_manifest(report['canonical_hooks'], report.get('rules_server_gate_source'), source_label='GlobalCustomizationManager.canonical_global_hooks()'))
	if None is not report.get('turn_begin_message'):
		errs.extend(TurnBeginCommandSpecification.evaluate_message(report['turn_begin_message'], expected_turn_key=report.get('probe_turn_key'), expected_conversation_id=report.get('probe_cid')))
	if None is not report.get('nested_workspace_canary'):
		errs.extend(NestedWorkspaceCanarySpecification.evaluate_result(report['nested_workspace_canary']))
	return list(dict.fromkeys(errs))
# @used-by :func:`dfh_inspect_fallback_timeout_spike()`
def _parse_iso_ts(raw: str | None) -> datetime | None:
	r: datetime | None = None
	s = str(raw or '').strip()
	if s:
		try:
			dt = datetime.fromisoformat(f'{s[:-1]}+00:00' if s.endswith('Z') else s)
			r = dt.replace(tzinfo=timezone.utc) if None is dt.tzinfo else dt
		except ValueError:
			r = None
	return r
# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
# @used-by :func:`dfh_run_large_transcript_latency_canary()`
# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
def dfh_canary_barrier_ctx(*, serialize: bool=False):
	if not serialize or not dfh_is_parallel_worker_env():
		r = nullcontext()
	else:
		from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
		r = WorkerSemaphore.exclusive_barrier()
	return r
# @used-by :func:`dfh_evaluate_stage_verdict()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
def dfh_check_fallback_before_promote(store: Path, prior: dict, *, fail_on_fallback_spike: bool=False, spike_threshold: int=DEFAULT_FALLBACK_SPIKE_THRESHOLD) -> tuple[dict, str | None]:
	since_raw = prior.get('updated_at') if isinstance(prior, dict) else None
	since_iso = str(since_raw).strip() or None if None is not since_raw else None
	audit = dfh_inspect_fallback_timeout_spike(store, since_iso=since_iso, threshold=spike_threshold)
	err = f"Fallback TimeoutError spike detected ({audit['new_timeout_count']} >= {audit['threshold']} since {since_iso or 'start'})" if fail_on_fallback_spike and audit['spike_detected'] else None
	return (audit, err)
# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
# @used-by :func:`dfh_finalize_snapshot_promotion()`
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__stage_in_store()`
def dfh_evaluate_stage_verdict(store: Path, prior: dict, sha: str, ok: bool, detail: str, *, fail_on_fallback_spike: bool=False) -> tuple[dict, dict | None]:
	fb_audit, fb_err = dfh_check_fallback_before_promote(store, prior, fail_on_fallback_spike=fail_on_fallback_spike)
	if not ok:
		fail: dict | None = {'commit_sha': sha, 'error': detail or 'Snapshot validation failed', 'fallback_audit': fb_audit, 'promoted': False, 'valid': False}
	elif None is not fb_err:
		fail = {'commit_sha': sha, 'error': fb_err, 'fallback_audit': fb_audit, 'promoted': False, 'valid': False}
	else:
		fail = None
	return (fb_audit, fail)
# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__promote_locked()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
def dfh_finalize_snapshot_promotion(store: Path, prior: dict, sha: str, ok: bool, detail: str, activate_fn, *, fail_on_fallback_spike: bool=False) -> dict:
	fb_audit, fail = dfh_evaluate_stage_verdict(store, prior, sha, ok, detail, fail_on_fallback_spike=fail_on_fallback_spike)
	return fail if None is not fail else {**activate_fn(), 'fallback_audit': fb_audit}
# @used-by :func:`dfh_check_fallback_before_promote()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
def dfh_inspect_fallback_timeout_spike(store: Path, *, since_iso: str | None=None, threshold: int=DEFAULT_FALLBACK_SPIKE_THRESHOLD) -> dict:
	log_file = Path(store) / 'fallback.log'
	since_dt = _parse_iso_ts(since_iso)
	count = 0
	if log_file.is_file():
		for line in log_file.read_text(encoding='utf-8', errors='replace').splitlines():
			if 'TimeoutError' in line:
				line_dt = _parse_iso_ts(line.split(None, 1)[0]) if line.strip() else None
				if None is since_dt or (None is not line_dt and line_dt > since_dt):
					count += 1
	return {'new_timeout_count': count, 'since': since_iso, 'spike_detected': count >= threshold, 'threshold': threshold}
# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
# @used-by :func:`dfh_canary_barrier_ctx()`
def dfh_is_parallel_worker_env() -> bool:
	return '1' == os.environ.get('HARNESS_TEST_IN_WORKER')
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.run()`
# @used-by tests/61–80/72.py::T72::t7
def dfh_run_hook_spec_canary(staging: Path, *, timeout_seconds: float=60.0) -> tuple[bool, str]:
	try:
		# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
		with tempfile.TemporaryDirectory() as td:
			bdr = CanaryWorkspaceBuilder(Path(td))
			spec_f = bdr.write_spec(bdr.build_hook_spec_scenario(Path(staging).resolve()), 'hook-spec.json')
			proc = subprocess.run([sys.executable, '-I', str(CANARY_RELEASE_RUNNER), str(spec_f)], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout_seconds, check=False, creationflags=NO_WINDOW)
		raw = (proc.stdout or '').strip()
		if 0 != proc.returncode or not raw:
			r = (False, (proc.stderr or raw or f'Hook specification canary exited with code {proc.returncode}').strip())
		else:
			report = json.loads(raw)
			errs = _evaluate_hook_spec_report(report)
			# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
			summary = json.dumps({'hook_module_counts': {k: len(v) for k, v in (report.get('hook_modules') or {}).items()}, 'manifest_checked': None is not report.get('canonical_hooks'), 'nested_workspace_checked': None is not report.get('nested_workspace_canary'), 'turn_begin_checked': None is not report.get('turn_begin_message')}, sort_keys=True)
			r = (False, '; '.join(errs)) if errs else (True, summary)
	except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError, ValueError) as exc:
		r = (False, f'Hook specification canary failed: {exc}')
	return r
# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
# @used-by :func:`agent_tools.snapshot_canary._large_canary_via_facade()`
# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.run()`
# @used-by :mod:`agent_tools.snapshot_latency_canary`
# @used-by tests/61–80/72.py::T72::t7
# @used-by tests/61–80/72.py::T72::t9
def dfh_run_large_transcript_latency_canary(staging: Path, *, max_median_seconds: float=LARGE_CANARY_MAX_MEDIAN_SECONDS, runs: int=LARGE_CANARY_RUNS, target_bytes: int=LARGE_TRANSCRIPT_BYTES, hang_timeout_seconds: float=CanaryStructuralBudget.IN_PROBE_HANG_WATCHDOG_SECONDS, serialize: bool=False) -> tuple[bool, str]:
	_ = max_median_seconds
	timeout_s = max(CanaryStructuralBudget.SUBPROCESS_TIMEOUT_SECONDS, float(hang_timeout_seconds) * 3.0)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	budget = CanaryStructuralBudget.build_budget_dict(hang_timeout_seconds=hang_timeout_seconds)
	real_git = SystemGitResolver.resolve() or 'git'
	try:
		# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
		with tempfile.TemporaryDirectory() as td:
			bdr = CanaryWorkspaceBuilder(Path(td), git_bin=real_git)
			spec_f = bdr.write_spec(bdr.build_large_scenario(Path(staging).resolve(), budget, runs=runs, target_bytes=target_bytes), 'large-spec.json')
			with dfh_canary_barrier_ctx(serialize=serialize):
				proc = subprocess.run([sys.executable, '-I', str(CANARY_AUDIT_RUNNER), str(spec_f)], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout_s, check=False, creationflags=NO_WINDOW)
		r = CanaryStructuralBudget.evaluate_probe_output(proc.returncode, proc.stdout, proc.stderr, include_subprocesses=False)
	except subprocess.TimeoutExpired:
		r = (False, f'Large-transcript PreToolUse canary exceeded subprocess timeout ({timeout_s:g}s)')
	except (subprocess.CalledProcessError, OSError) as exc:
		r = (False, f'Large-transcript PreToolUse canary failed: {exc}')
	return r
