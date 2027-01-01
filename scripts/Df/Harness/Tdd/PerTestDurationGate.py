# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
# 2027-01-01
# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
# https://github.com/dmitry-ai/harness/issues/1646
from Df.Harness.Gate.EmergencyBypassRecorder import EmergencyBypassRecorder
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
from Df.Harness.TestRunner.UnittestDurationRunner import UnittestDurationRunner
# 2026-12-29
# "Enforce fail-closed host worker admission and barriered duration confirmation":
# https://github.com/dmitry-ai/harness/issues/1259
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
import contextlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
class PerTestDurationGate:
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	BARRIER_FN: Callable | None = None
	CANARY_PROBE_SIZE = 10
	HARD_MAX_TEST_SECONDS = 0.100
	# 2026-12-29
	# "Harden PerTestDurationGate isolated confirmation against single-sample jitter":
	# https://github.com/dmitry-ai/harness/issues/1296
	MAX_CONFIRM_ATTEMPTS = 3
	MAX_CONFIRM_CANDIDATES = 25
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	MAX_OVERFLOW_CONFIRM_BATCHES = 2
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`PerTestDurationGate.__run_confirmed_batch()`
	@staticmethod
	def __apply_batch(cands: Sequence[tuple[str, dict[str, float]]], confirmed: dict[str, dict[str, float]], records: dict[str, dict[str, float]], breaches: dict[str, dict[str, float]]) -> int:
		added = 0
		for nid, init_rec in cands:
			c_rec = confirmed.get(nid)
			if isinstance(c_rec, dict) and False is not c_rec.get('passed', True) and PerTestDurationGate.HARD_MAX_TEST_SECONDS >= float(c_rec.get('total') or 0.0):
				records[nid] = c_rec
			else:
				eff_rec = c_rec if isinstance(c_rec, dict) else init_rec
				records[nid] = eff_rec
				breaches[nid] = eff_rec
				added += 1
		return added
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`PerTestDurationGate.evaluate()`
	@staticmethod
	def __apply_policy_override(repo_root: Path, violations: list[str]) -> list[str]:
		r = violations
		if violations:
			from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			pol = StageAdapter.resolve_live_policy(repo_root)
			if pol.is_unrestricted() or any((pol.grants_aspect(aid) for aid in HarnessGateSpecs.aspect_ids_for_duration())):
				# 2027-01-01
				# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
				# https://github.com/dmitry-ai/harness/issues/1646
				EmergencyBypassRecorder.record_if_emergency(pol, repo_root, EmergencyBypassRecorder.GATE_DURATION)
				r = []
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`PerTestDurationGate.__confirm_candidates()`
	# @used-by :meth:`PerTestDurationGate.reconfirm_nodeids()`
	@staticmethod
	def __barrier_ctx(confirm_fn: Callable | None):
		if None is not PerTestDurationGate.BARRIER_FN:
			r = PerTestDurationGate.BARRIER_FN()
		elif None is confirm_fn and (not os.environ.get('PYTEST_CURRENT_TEST')) and '1' != os.environ.get('HARNESS_TEST_IN_WORKER'):
			r = WorkerSemaphore.exclusive_barrier()
		else:
			r = contextlib.nullcontext()
		return r
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`PerTestDurationGate.evaluate()`
	@staticmethod
	def __build_telemetry(records: dict[str, dict[str, float]], breaches: dict[str, dict[str, float]], meta: dict) -> dict:
		slowest = [{'nodeid': k, 'total': v['total']} for k, v in sorted(records.items(), key=lambda kv: (-kv[1]['total'], kv[0]))[:10]]
		t_rels = meta.get('touched_rels') or frozenset()
		t_br = {k: v for k, v in breaches.items() if PerTestDurationGate.__is_touched_nodeid(k, t_rels)}
		u_br = {k: v for k, v in breaches.items() if k not in t_br}
		return {'candidate_count': int(meta.get('candidate_count') or 0), 'confirmed_breaches': breaches, 'hard_max_seconds': PerTestDurationGate.HARD_MAX_TEST_SECONDS, 'host_contention_recovered': bool(meta.get('recovered')), 'max_test_seconds': max((v['total'] for v in records.values()), default=0.0), 'observed_tests': len(records), 'slowest_tests': slowest, 'touched_breaches': t_br, 'unconfirmed_overflow_count': int(meta.get('unconfirmed') or 0), 'untouched_breaches': u_br}
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationGate.evaluate()`
	@staticmethod
	def __changed_files(repo_root: Path, base_ref: str | None, diff_files: Sequence[str] | None) -> tuple[frozenset[str], bool]:
		if None is not diff_files:
			norm = frozenset((str(p).strip().replace('\\', '/').lstrip('./') for p in diff_files if str(p).strip()))
			r = (norm, bool(norm))
		elif base_ref and (Path(repo_root) / '.git').exists():
			proc = RepoGate(repo_root).run_read(['diff', '--name-only', '-z', f'{base_ref}..HEAD'], check=False)
			lines = proc.stdout.decode('utf-8', errors='replace').split('\x00') if 0 == proc.returncode else ()
			norm = frozenset((ln.strip().replace('\\', '/').lstrip('./') for ln in lines if ln.strip()))
			r = (norm, bool(norm))
		else:
			r = (frozenset(), False)
		return r
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationGate.__confirm_candidates()`
	# @used-by :meth:`PerTestDurationGate.reconfirm_nodeids()`
	# @used-by tests/1–20/4.py::T4::t14
	# @used-by tests/1–20/4.py::T4::t6
	# @used-by tests/1–20/4.py::T4::t7
	@staticmethod
	def __confirm_batch(tests_dir: Path, nodeids: Sequence[str]) -> dict[str, dict[str, float]]:
		run_cwd = TestLayoutSpecification.resolve_repo_root(tests_dir)
		with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
			conf_dir = Path(td)
			# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
			has_pytest = None is not importlib.util.find_spec('pytest')
			cmd = [sys.executable, '-m', 'pytest', '-q', '--no-header', '-o', 'addopts=', '-o', f'python_classes={TestLayoutSpecification.PYTEST_CLASSES_GLOB}', '-o', f'python_files={TestLayoutSpecification.PYTEST_FILES_GLOB}', '-o', f'python_functions={TestLayoutSpecification.PYTEST_FUNCTIONS_GLOB}', '-p', 'no:cacheprovider', *list(nodeids)] if has_pytest else UnittestDurationRunner.build_confirm_cmd(tests_dir, nodeids)
			env = {'HARNESS_TEST_NO_FSYNC': '1', **PytestWorkstealRunner.strip_host_env(os.environ), 'HARNESS_TEST_IN_WORKER': '1', 'PYTHONUNBUFFERED': '1', 'PYTHONUTF8': '1', 'GIT_OPTIONAL_LOCKS': '0', PerTestDurationPlugin.SHARDS_DIR_ENV: str(conf_dir)}
			if not has_pytest:
				env['PYTHONPATH'] = UnittestDurationRunner.worker_pythonpath(tests_dir, str(env.get('PYTHONPATH') or ''))
			proc = subprocess.Popen(cmd, cwd=str(run_cwd), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, **ProcessTree.normal_popen_kwargs())
			try:
				# 2026-12-30
				# "Prevent PerTestDurationGate overflow canary false attribution under isolated slowdown":
				# https://github.com/dmitry-ai/harness/issues/1326
				rc = proc.wait(timeout=max(45.0, float(len(nodeids)) * 4.0))
			except subprocess.TimeoutExpired:
				ProcessTree(proc).kill()
				rc = -1
			# 2026-12-29
			# "Enforce fail-closed host worker admission and barriered duration confirmation":
			# https://github.com/dmitry-ai/harness/issues/1259
			finally:
				if None is getattr(proc, 'poll', lambda: 0)():
					ProcessTree(proc).kill()
			r = PerTestDurationGate.load_shards(conf_dir) if 0 == rc else {}
		return r
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# 2026-12-29
	# "Harden PerTestDurationGate isolated confirmation against single-sample jitter":
	# https://github.com/dmitry-ai/harness/issues/1296
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`PerTestDurationGate.evaluate()`
	@staticmethod
	def __confirm_candidates(tests_dir: Path, cands: list[tuple[str, dict[str, float]]], records: dict[str, dict[str, float]], opts: dict) -> tuple[dict[str, dict[str, float]], int]:
		cfn = opts.get('confirm_fn')
		eff_fn = cfn if None is not cfn else PerTestDurationGate.__confirm_batch
		with PerTestDurationGate.__barrier_ctx(cfn):
			if PerTestDurationGate.MAX_CONFIRM_CANDIDATES < len(cands):
				r = PerTestDurationGate.__confirm_overflow(tests_dir, cands, records, {'eff_fn': eff_fn, 'touched_rels': opts.get('touched_rels') or frozenset()})
			else:
				r = (PerTestDurationGate.__run_confirmed_batch(tests_dir, cands, records, eff_fn), 0)
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# 2026-12-29
	# "Harden PerTestDurationGate isolated confirmation against single-sample jitter":
	# https://github.com/dmitry-ai/harness/issues/1296
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`PerTestDurationGate.__confirm_candidates()`
	@staticmethod
	def __confirm_overflow(tests_dir: Path, cands: list[tuple[str, dict[str, float]]], records: dict[str, dict[str, float]], opts: dict) -> tuple[dict[str, dict[str, float]], int]:
		t_rels, eff_fn = (opts['touched_rels'], opts['eff_fn'])
		ordered = [c for c in cands if PerTestDurationGate.__is_touched_nodeid(c[0], t_rels)] + [c for c in cands if not PerTestDurationGate.__is_touched_nodeid(c[0], t_rels)]
		canary, rest = (ordered[:PerTestDurationGate.CANARY_PROBE_SIZE], ordered[PerTestDurationGate.CANARY_PROBE_SIZE:])
		breaches = PerTestDurationGate.__run_confirmed_batch(tests_dir, canary, records, eff_fn)
		if (len(canary) + 1) // 2 <= len(breaches):
			unconfirmed = len(rest)
		else:
			step = PerTestDurationGate.MAX_CONFIRM_CANDIDATES
			lim = min(len(rest), step * PerTestDurationGate.MAX_OVERFLOW_CONFIRM_BATCHES)
			for idx in range(0, lim, step):
				breaches.update(PerTestDurationGate.__run_confirmed_batch(tests_dir, rest[idx:idx + step], records, eff_fn))
			unconfirmed = len(rest) - lim
		return (breaches, unconfirmed)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationGate.evaluate()`
	@staticmethod
	def __format_violation(nid: str, rec: dict[str, float], changed_files: frozenset[str], *, has_diff_context: bool) -> str:
		test_rel = nid.split('::', 1)[0].replace('\\', '/').lstrip('./')
		norm_rel = test_rel if test_rel.startswith('tests/') else f'tests/{test_rel}'
		edited_test = norm_rel in changed_files or test_rel in changed_files
		code = 'SLOW_TEST_ADDED_OR_EDITED' if (edited_test or (not has_diff_context)) else 'PROD_DURATION_REGRESSION'
		return f"PER-TEST-DURATION-GATE ({code}): {nid} took {rec['total']:.4f}s (setup={rec['setup']:.4f}s, call={rec['call']:.4f}s, teardown={rec['teardown']:.4f}s), exceeding hard limit {PerTestDurationGate.HARD_MAX_TEST_SECONDS:.3f}s (0 waivers)"
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`PerTestDurationGate.__build_telemetry()`
	# @used-by :meth:`PerTestDurationGate.__confirm_overflow()`
	@staticmethod
	def __is_touched_nodeid(nid: str, touched_rels: frozenset[str]) -> bool:
		test_rel = nid.split('::', 1)[0].replace('\\', '/').lstrip('./')
		norm_rel = test_rel if test_rel.startswith('tests/') else f'tests/{test_rel}'
		return norm_rel in touched_rels or test_rel in touched_rels
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationGate.load_shards()`
	@staticmethod
	def __parse_record(raw: object) -> dict[str, float] | None:
		r: dict[str, float] | None = None
		if isinstance(raw, dict):
			setup = max(0.0, float(raw.get('setup') or 0.0))
			call = max(0.0, float(raw.get('call') or 0.0))
			td = max(0.0, float(raw.get('teardown') or 0.0))
			raw_tot = max(0.0, float(raw.get('total') or 0.0))
			r = {'call': round(call, 6), 'passed': False is not raw.get('passed', True), 'setup': round(setup, 6), 'teardown': round(td, 6), 'total': round(max(raw_tot, setup + call + td), 6)}
		return r
	# 2026-12-29
	# "Harden PerTestDurationGate isolated confirmation against single-sample jitter":
	# https://github.com/dmitry-ai/harness/issues/1296
	# @used-by :meth:`PerTestDurationGate.__confirm_candidates()`
	# @used-by :meth:`PerTestDurationGate.__confirm_overflow()`
	# @used-by :meth:`PerTestDurationGate.reconfirm_nodeids()`
	@staticmethod
	def __run_confirmed_batch(tests_dir: Path, cands: Sequence[tuple[str, dict[str, float]]], records: dict[str, dict[str, float]], eff_fn: Callable) -> dict[str, dict[str, float]]:
		rem, hard, breaches = (list(cands), {}, {})
		for _ in range(PerTestDurationGate.MAX_CONFIRM_ATTEMPTS):
			step_b: dict[str, dict[str, float]] = {}
			confirmed = eff_fn(tests_dir, [nid for nid, _ in rem]) or {}
			PerTestDurationGate.__apply_batch(rem, confirmed, records, step_b)
			breaches = {**hard, **step_b}
			hard.update({k: v for k, v in step_b.items() if False is v.get('passed', True)})
			rem = [(nid, step_b[nid]) for nid, _ in rem if nid in step_b and nid not in hard]
			# 2026-12-30
			# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
			# https://github.com/dmitry-ai/harness/issues/1398
			if (not rem) or (not confirmed) or PerTestDurationGate.MAX_CONFIRM_CANDIDATES < len(rem):
				break
		return breaches
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`PerTestDurationGate.evaluate()`
	@staticmethod
	def __touched_test_rels(repo_root: Path, changed: frozenset[str], base_ref: str | None) -> frozenset[str]:
		touched = {p for p in changed if p.startswith('tests/') and p.endswith('.py')}
		prod_py = sorted((p for p in changed if p.endswith('.py') and (not p.startswith('tests/'))))
		if prod_py and (repo_root / 'tests').is_dir():
			from Df.Harness.Tdd.DiffCoverage import DiffCoverage
			for mp in DiffCoverage.select_targeted_test_modules(repo_root, prod_py, base_ref=base_ref or 'HEAD', include_working_tree=False):
				if mp.is_relative_to(repo_root):
					touched.add(mp.relative_to(repo_root).as_posix())
		return frozenset(touched)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__apply_duration_gate()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__apply_duration_gate()`
	# @used-by tests/121–140/135.py::T135::t10
	# @used-by tests/121–140/135.py::T135::t6
	# @used-by tests/181–200/182.py::T182::t7
	# @used-by tests/1–20/4.py::T4::t13
	# @used-by tests/1–20/4.py::T4::t14
	# @used-by tests/1–20/4.py::T4::t3
	# @used-by tests/1–20/4.py::T4::t4
	# @used-by tests/1–20/4.py::T4::t5
	# @used-by tests/1–20/4.py::T4::t6
	# @used-by tests/21–40/37.py::T37::t8
	# @used-by tests/241–260/251.py::T251::t1
	@staticmethod
	def evaluate(repo_root: Path, tests_dir: Path, shards_dir: Path | None, *, total_tests: int, base_ref: str | None=None, confirm_fn: Callable | None=None, diff_files: Sequence[str] | None=None) -> tuple[bool, list[str], dict]:
		records = PerTestDurationGate.load_shards(shards_dir)
		breaches, violations, meta = ({}, [], {'candidate_count': 0, 'recovered': False, 'touched_rels': frozenset(), 'unconfirmed': 0})
		if 0 < int(total_tests) and 0 == len(records):
			violations = [f'PER-TEST-DURATION-GATE (MISSING_DURATION_SHARDS): Suite reported {int(total_tests)} tests but 0 per-test duration shards were recorded']
		elif 0 < int(total_tests) and len(records) < int(total_tests):
			violations = [f'PER-TEST-DURATION-GATE (INCOMPLETE_DURATION_SHARDS): Suite reported {int(total_tests)} tests but only {len(records)} per-test duration records were collected']
		else:
			cands = sorted(((nid, rec) for nid, rec in records.items() if PerTestDurationGate.HARD_MAX_TEST_SECONDS < rec['total']), key=lambda kv: (-kv[1]['total'], kv[0]))
			if cands:
				# 2026-12-30
				# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
				# https://github.com/dmitry-ai/harness/issues/1398
				res_root = Path(repo_root).resolve()
				changed, has_ctx = PerTestDurationGate.__changed_files(res_root, base_ref, diff_files)
				t_rels = PerTestDurationGate.__touched_test_rels(res_root, changed, base_ref)
				breaches, unc = PerTestDurationGate.__confirm_candidates(Path(tests_dir).resolve(), cands, records, {'confirm_fn': confirm_fn, 'touched_rels': t_rels})
				meta = {'candidate_count': len(cands), 'recovered': PerTestDurationGate.MAX_CONFIRM_CANDIDATES < len(cands) and (not breaches), 'touched_rels': t_rels, 'unconfirmed': unc}
				violations = [PerTestDurationGate.__format_violation(nid, rec, changed, has_diff_context=has_ctx) for nid, rec in sorted(breaches.items(), key=lambda kv: (-kv[1]['total'], kv[0]))]
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		violations = PerTestDurationGate.__apply_policy_override(Path(repo_root).resolve(), violations)
		return (0 == len(violations), violations, PerTestDurationGate.__build_telemetry(records, breaches, meta))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationGate.__confirm_batch()`
	# @used-by :meth:`PerTestDurationGate.evaluate()`
	# @used-by tests/181–200/182.py::T182::t13
	# @used-by tests/181–200/182.py::T182::t14
	# @used-by tests/1–20/4.py::T4::t1
	# @used-by tests/1–20/4.py::T4::t12
	# @used-by tests/1–20/4.py::T4::t7
	# @used-by tests/1–20/4.py::T4::t8
	# @used-by tests/1–20/4.py::T4::t9
	@staticmethod
	def load_shards(shards_dir: Path | None) -> dict[str, dict[str, float]]:
		out: dict[str, dict[str, float]] = {}
		if None is not shards_dir and Path(shards_dir).is_dir():
			for fp in sorted(Path(shards_dir).glob('*.json')):
				try:
					data = json.loads(fp.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					continue
				if isinstance(data, dict):
					for nid, raw in data.items():
						parsed = PerTestDurationGate.__parse_record(raw)
						if None is not parsed and (nid not in out or parsed['total'] > out[nid]['total']):
							out[str(nid)] = parsed
		return out
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__retry_untouched_breaches()`
	# @used-by tests/181–200/182.py::T182::t8
	@staticmethod
	def reconfirm_nodeids(tests_dir: Path, nodeids: Sequence[str], *, confirm_fn: Callable | None=None) -> dict[str, dict[str, float]]:
		eff_fn = confirm_fn if None is not confirm_fn else PerTestDurationGate.__confirm_batch
		cands = [(str(nid), {'call': PerTestDurationGate.HARD_MAX_TEST_SECONDS, 'setup': 0.0, 'teardown': 0.0, 'total': PerTestDurationGate.HARD_MAX_TEST_SECONDS}) for nid in nodeids if str(nid).strip()]
		if not cands:
			r: dict[str, dict[str, float]] = {}
		else:
			with PerTestDurationGate.__barrier_ctx(confirm_fn):
				r = PerTestDurationGate.__run_confirmed_batch(Path(tests_dir).resolve(), cands, {}, eff_fn)
		return r