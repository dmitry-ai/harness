# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, TextIO
# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
from Df.Harness.Receipt.HermeticTestFirewall import HermeticTestFirewall
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
# 2027-01-01
# "Enable fixture-preserving warm duration retries in shard-mode test runners":
# https://github.com/dmitry-ai/harness/issues/1631
from Df.Harness.Receipt.WarmDurationRetryPolicy import WarmDurationRetryPolicy
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
import argparse
import fnmatch
import importlib.util
import inspect
import io
import os
import sys
import time
import unittest
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
class UnittestDurationRunner:
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	MAX_LOCAL_RETRIES = WarmDurationRetryPolicy.MAX_LOCAL_RETRIES
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`UnittestDurationRunner.run_module()`
	# @used-by :meth:`UnittestDurationRunner.run_nodeids()`
	@staticmethod
	def __bootstrap_conftest(t_root: Path) -> None:
		cf = t_root / 'conftest.py'
		if cf.is_file():
			if str(t_root) not in sys.path:
				sys.path.insert(0, str(t_root))
			if 'conftest' in sys.modules:
				fn = getattr(sys.modules['conftest'], 'configure_test_environment', None)
				if callable(fn):
					fn()
			else:
				spec = importlib.util.spec_from_file_location('conftest', cf)
				if None is not spec and None is not spec.loader:
					mod = importlib.util.module_from_spec(spec)
					sys.modules['conftest'] = mod
					spec.loader.exec_module(mod)
		UnittestDurationRunner.__ensure_numbered_loader()
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__bootstrap_conftest()`
	@staticmethod
	def __ensure_numbered_loader() -> None:
		orig = unittest.TestLoader.getTestCaseNames
		if not getattr(orig, '_df_numbered_patched', False):
			# @used-by :meth:`UnittestDurationRunner.__ensure_numbered_loader()`
			def _get_names(loader: unittest.TestLoader, testCaseClass: type[unittest.TestCase]) -> list[str]:
				return UnittestDurationRunner.__numbered_case_names(loader, testCaseClass, orig)
			_get_names._df_numbered_patched = True
			unittest.TestLoader.getTestCaseNames = _get_names
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.run_module()`
	# @used-by :meth:`UnittestDurationRunner.run_nodeids()`
	@staticmethod
	def __execute_suite(suite: unittest.TestSuite, repo_root: Path, *, failfast: bool, buffer_output: bool, shards_dir: Path | None, worker: str, perf_counter_fn: Callable[[], float] | None, stream: TextIO | None) -> int:
		records: dict[str, dict[str, Any]] = {}
		clock = perf_counter_fn if None is not perf_counter_fn else time.perf_counter
		# 2027-01-01
		# "Enable fixture-preserving warm duration retries in shard-mode test runners":
		# https://github.com/dmitry-ai/harness/issues/1631
		res_cls = UnittestDurationRunner.__make_result_class(repo_root, records, enforce_local=WarmDurationRetryPolicy.should_enforce_local(shards_dir), clock_fn=clock)
		out_stream = stream if None is not stream else (io.StringIO() if None is not perf_counter_fn else sys.stderr)
		res = unittest.TextTestRunner(stream=out_stream, failfast=failfast, buffer=buffer_output, resultclass=res_cls).run(suite)
		PerTestDurationPlugin.write_records_shard(shards_dir, records, worker=worker)
		return 0 if res.wasSuccessful() and 0 < res.testsRun else 1
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.run_module()`
	# @used-by :meth:`UnittestDurationRunner.run_nodeids()`
	@staticmethod
	def __load_module(mod_path: Path) -> Any:
		p = Path(mod_path).resolve()
		name = f'_df_ut_{p.parent.name}_{p.stem}'
		spec = importlib.util.spec_from_file_location(name, p)
		if None is spec or None is spec.loader:
			raise ImportError(f'Unable to load test module: {p}')
		mod = importlib.util.module_from_spec(spec)
		sys.modules[name] = mod
		spec.loader.exec_module(mod)
		return mod
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__execute_suite()`
	@staticmethod
	def __make_result_class(repo_root: Path, records: dict[str, dict[str, Any]], *, enforce_local: bool, clock_fn: Callable[[], float]) -> type[unittest.TextTestResult]:
		return type('_TimedResult', (unittest.TextTestResult,), {
			'__init__': lambda s, st, d, v: UnittestDurationRunner.__on_init(s, st, d, v),
			'addError': lambda s, t, e: UnittestDurationRunner.__on_fail(s, t, e, is_error=True),
			'addFailure': lambda s, t, e: UnittestDurationRunner.__on_fail(s, t, e, is_error=False),
			'addSubTest': lambda s, t, st, e: UnittestDurationRunner.__on_subtest(s, t, st, e),
			'addUnexpectedSuccess': lambda s, t: UnittestDurationRunner.__on_unexpected(s, t),
			'startTest': lambda s, t: UnittestDurationRunner.__on_start(s, t, clock_fn),
			'stopTest': lambda s, t: UnittestDurationRunner.__on_stop(s, t, repo_root, records, enforce_local=enforce_local, clock_fn=clock_fn),
		})
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__on_stop()`
	@staticmethod
	def __nodeid_for(test: unittest.TestCase, repo_root: Path) -> str:
		src_p = Path(inspect.getfile(type(test))).resolve()
		rel = src_p.relative_to(repo_root).as_posix() if src_p.is_relative_to(repo_root) else src_p.name
		return f"{rel}::{type(test).__name__}::{getattr(test, '_testMethodName', '')}"
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__ensure_numbered_loader()`
	@staticmethod
	def __numbered_case_names(loader: unittest.TestLoader, cls: type[unittest.TestCase], orig: Callable) -> list[str]:
		cls_name = getattr(cls, '__name__', '')
		if isinstance(cls, type) and issubclass(cls, unittest.TestCase) and TestLayoutSpecification.is_test_class_name(cls_name):
			found = [n for n in dir(cls) if TestLayoutSpecification.is_test_method_name(n) and callable(getattr(cls, n, None))]
			pats = loader.testNamePatterns
			if pats:
				found = [n for n in found if any((fnmatch.fnmatchcase(f'{cls.__module__}.{cls.__qualname__}.{n}', p) or fnmatch.fnmatchcase(n, p) for p in pats))]
			r = sorted(found, key=lambda n: int(n[1:]))
		else:
			r = list(orig(loader, cls))
		return r
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__make_result_class()`
	@staticmethod
	def __on_fail(res: unittest.TextTestResult, test: unittest.TestCase, err: Any, *, is_error: bool) -> None:
		res._df_failed.add(id(test))
		(unittest.TextTestResult.addError if is_error else unittest.TextTestResult.addFailure)(res, test, err)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__make_result_class()`
	@staticmethod
	def __on_init(res: unittest.TextTestResult, stream: Any, descriptions: bool, verbosity: int) -> None:
		unittest.TextTestResult.__init__(res, stream, descriptions, verbosity)
		res._df_t0 = {}
		res._df_failed = set()
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__make_result_class()`
	@staticmethod
	def __on_start(res: unittest.TextTestResult, test: unittest.TestCase, clock_fn: Callable[[], float]) -> None:
		unittest.TextTestResult.startTest(res, test)
		res._df_t0[id(test)] = float(clock_fn())
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__make_result_class()`
	@staticmethod
	def __on_stop(res: unittest.TextTestResult, test: unittest.TestCase, repo_root: Path, records: dict[str, dict[str, Any]], *, enforce_local: bool, clock_fn: Callable[[], float]) -> None:
		max_s = PerTestDurationPlugin.HARD_MAX_TEST_SECONDS
		dur = round(max(0.0, float(clock_fn()) - res._df_t0.pop(id(test), 0.0)), 6)
		nid = UnittestDurationRunner.__nodeid_for(test, repo_root)
		passed = id(test) not in res._df_failed
		# 2027-01-01
		# "Enable fixture-preserving warm duration retries in shard-mode test runners":
		# https://github.com/dmitry-ai/harness/issues/1631
		if WarmDurationRetryPolicy.should_retry_warm(passed, dur, max_s):
			# 2026-12-30
			# "Implement local warm anti-jitter retries in duration test runners":
			# https://github.com/dmitry-ai/harness/issues/1396
			dur = UnittestDurationRunner.__retry_local_duration(test, clock_fn, dur)
			if enforce_local and max_s < dur:
				passed = False
				res.failures.append((test, f'PER-TEST-DURATION-GATE: {nid} took {dur:.4f}s, exceeding hard limit {max_s:.3f}s (0 waivers)\n'))
				if res.failfast:
					res.stop()
		records[nid] = {'call': dur, 'passed': passed, 'setup': 0.0, 'teardown': 0.0, 'total': dur}
		unittest.TextTestResult.stopTest(res, test)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__make_result_class()`
	@staticmethod
	def __on_subtest(res: unittest.TextTestResult, test: unittest.TestCase, subtest: unittest.TestCase, err: Any) -> None:
		if None is not err:
			res._df_failed.add(id(test))
		unittest.TextTestResult.addSubTest(res, test, subtest, err)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.__make_result_class()`
	@staticmethod
	def __on_unexpected(res: unittest.TextTestResult, test: unittest.TestCase) -> None:
		res._df_failed.add(id(test))
		unittest.TextTestResult.addUnexpectedSuccess(res, test)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`UnittestDurationRunner.run_module()`
	# @used-by :meth:`UnittestDurationRunner.run_nodeids()`
	@staticmethod
	def __resolve_tests_root(tests_dir: Path, repo_root: Path) -> Path:
		return (repo_root / 'tests').resolve() if (repo_root / 'tests').is_dir() else Path(tests_dir).resolve()
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :meth:`UnittestDurationRunner.__on_stop()`
	@staticmethod
	def __retry_local_duration(test: unittest.TestCase, clock_fn: Callable[[], float], best_dur: float) -> float:
		max_s = PerTestDurationPlugin.HARD_MAX_TEST_SECONDS
		meth = str(getattr(test, '_testMethodName', '') or '')
		if meth:
			for _ in range(UnittestDurationRunner.MAX_LOCAL_RETRIES):
				scratch = unittest.TestResult()
				t0 = float(clock_fn())
				type(test)(meth).run(scratch)
				cand = round(max(0.0, float(clock_fn()) - t0), 6)
				# 2027-01-01
				# "Enable fixture-preserving warm duration retries in shard-mode test runners":
				# https://github.com/dmitry-ai/harness/issues/1631
				ok = scratch.wasSuccessful()
				if WarmDurationRetryPolicy.is_better_duration(best_dur, cand, passed=ok):
					best_dur = cand
				if ok and (not WarmDurationRetryPolicy.should_retry_warm(ok, best_dur, max_s)):
					break
		return best_dur
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__confirm_batch()`
	@staticmethod
	def build_confirm_cmd(tests_dir: Path, nodeids: Sequence[str]) -> list[str]:
		cmd = [sys.executable, '-m', 'Df.Harness.TestRunner.UnittestDurationRunner', '--tests-dir', str(Path(tests_dir).resolve()), '--buffer']
		for nid in nodeids:
			cmd.extend(['--nodeid', str(nid)])
		return cmd
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__build_worker_cmd()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_module_proc()`
	@staticmethod
	def build_worker_cmd(module_path: Path, tests_dir: Path, *, failfast: bool, buffer_output: bool) -> list[str]:
		cmd = [sys.executable, '-m', 'Df.Harness.TestRunner.UnittestDurationRunner', '--tests-dir', str(Path(tests_dir).resolve()), '--module', str(Path(module_path).resolve())]
		if failfast:
			cmd.append('--failfast')
		if buffer_output:
			cmd.append('--buffer')
		return cmd
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`Df.Harness.TestRunner.UnittestDurationRunner`
	# @used-by tests/1–20/4.py::T4::t12
	@staticmethod
	def main(argv: Sequence[str] | None=None) -> int:
		p = argparse.ArgumentParser()
		p.add_argument('--tests-dir', required=True)
		p.add_argument('--module')
		p.add_argument('--nodeid', action='append', default=[])
		p.add_argument('--failfast', action='store_true')
		p.add_argument('--buffer', action='store_true')
		ns = p.parse_args(list(argv) if None is not argv else None)
		raw_s = str(os.environ.get(PerTestDurationPlugin.SHARDS_DIR_ENV) or '').strip()
		sdir = Path(raw_s) if raw_s else None
		if ns.nodeid:
			r = UnittestDurationRunner.run_nodeids(Path(ns.tests_dir), ns.nodeid, failfast=ns.failfast, buffer_output=ns.buffer, shards_dir=sdir)
		elif ns.module:
			r = UnittestDurationRunner.run_module(Path(ns.module), Path(ns.tests_dir), failfast=ns.failfast, buffer_output=ns.buffer, shards_dir=sdir)
		else:
			r = 2
		return r
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.main()`
	# @used-by tests/1–20/18.py::T18::t11
	# @used-by tests/1–20/4.py::T4::t8
	# @used-by tests/1–20/4.py::T4::t9
	@staticmethod
	def run_module(module_path: Path, tests_dir: Path, *, failfast: bool=True, buffer_output: bool=True, shards_dir: Path | None=None, perf_counter_fn: Callable[[], float] | None=None, stream: TextIO | None=None) -> int:
		t_dir = Path(tests_dir).resolve()
		repo_root = TestLayoutSpecification.resolve_repo_root(t_dir)
		# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
		t_root = UnittestDurationRunner.__resolve_tests_root(t_dir, repo_root)
		UnittestDurationRunner.__bootstrap_conftest(t_root)
		mod = UnittestDurationRunner.__load_module(module_path)
		suite = unittest.TestLoader().loadTestsFromModule(mod)
		with HermeticTestFirewall.unittest_scope(t_root):
			return UnittestDurationRunner.__execute_suite(suite, repo_root, failfast=failfast, buffer_output=buffer_output, shards_dir=shards_dir, worker=f'ut-{Path(module_path).stem}', perf_counter_fn=perf_counter_fn, stream=stream)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`UnittestDurationRunner.main()`
	# @used-by tests/181–200/182.py::T182::t14
	# @used-by tests/181–200/182.py::T182::t3
	# @used-by tests/181–200/182.py::T182::t4
	# @used-by tests/1–20/18.py::T18::t11
	# @used-by tests/1–20/4.py::T4::t10
	# @used-by tests/1–20/4.py::T4::t8
	@staticmethod
	def run_nodeids(tests_dir: Path, nodeids: Sequence[str], *, failfast: bool=False, buffer_output: bool=True, shards_dir: Path | None=None, perf_counter_fn: Callable[[], float] | None=None, stream: TextIO | None=None) -> int:
		t_dir = Path(tests_dir).resolve()
		repo_root = TestLayoutSpecification.resolve_repo_root(t_dir)
		# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
		t_root = UnittestDurationRunner.__resolve_tests_root(t_dir, repo_root)
		UnittestDurationRunner.__bootstrap_conftest(t_root)
		mods: dict[Path, Any] = {}
		suite = unittest.TestSuite()
		for nid in nodeids:
			parts = str(nid).split('::')
			if 3 == len(parts):
				fp = (repo_root / parts[0]).resolve()
				if fp not in mods:
					mods[fp] = UnittestDurationRunner.__load_module(fp)
				cls = getattr(mods[fp], parts[1], None)
				if isinstance(cls, type) and issubclass(cls, unittest.TestCase):
					suite.addTest(cls(parts[2]))
		with HermeticTestFirewall.unittest_scope(t_root):
			return UnittestDurationRunner.__execute_suite(suite, repo_root, failfast=failfast, buffer_output=buffer_output, shards_dir=shards_dir, worker='ut-confirm', perf_counter_fn=perf_counter_fn, stream=stream)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__confirm_batch()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__spawn_and_wait_module()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_module_proc()`
	# @used-by tests/1–20/4.py::T4::t9
	@staticmethod
	def worker_pythonpath(tests_dir: Path, base_pythonpath: str='') -> str:
		base_pp = TestLayoutSpecification.unittest_pythonpath(tests_dir, base_pythonpath)
		harness_scripts = str(Path(__file__).resolve().parents[3])
		parts = [p for p in base_pp.split(os.pathsep) if p]
		seen = {os.path.normcase(os.path.abspath(p)) for p in parts}
		if os.path.normcase(os.path.abspath(harness_scripts)) not in seen:
			parts.append(harness_scripts)
		return os.pathsep.join(parts)
if '__main__' == __name__:
	raise SystemExit(UnittestDurationRunner.main())