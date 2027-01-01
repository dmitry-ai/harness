# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2027-01-01
# "Enable fixture-preserving warm duration retries in shard-mode test runners":
# https://github.com/dmitry-ai/harness/issues/1631
from Df.Harness.Receipt.WarmDurationRetryPolicy import WarmDurationRetryPolicy
import json
import os
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
import sys
import uuid
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
class PerTestDurationPlugin:
	HARD_MAX_TEST_SECONDS = 0.100
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	MAX_LOCAL_RETRIES = WarmDurationRetryPolicy.MAX_LOCAL_RETRIES
	SHARDS_DIR_ENV = 'HARNESS_DURATION_SHARDS_DIR'
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationPlugin.from_env()`
	# @used-by tests/181–200/182.py::T182::t1
	# @used-by tests/181–200/182.py::T182::t13
	# @used-by tests/181–200/182.py::T182::t2
	# @used-by tests/1–20/4.py::T4::t1
	# @used-by tests/1–20/4.py::T4::t11
	# @used-by tests/1–20/4.py::T4::t2
	def __init__(self, *, shards_dir: Path | None=None, max_seconds: float=HARD_MAX_TEST_SECONDS) -> None:
		# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
		PerTestDurationPlugin.__ensure_pytest_hookimpl()
		self.__shards_dir = Path(shards_dir).resolve() if None is not shards_dir else None
		self.__max_seconds = float(max_seconds)
		self.__records: dict[str, dict[str, float]] = {}
		self.__failed_nodes: set[str] = set()
		# 2026-12-30
		# "Implement local warm anti-jitter retries in duration test runners":
		# https://github.com/dmitry-ai/harness/issues/1396
		self.__defer_nid: str | None = None
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationPlugin.__finalize_local_reports()`
	# @used-by :meth:`PerTestDurationPlugin.record_report()`
	def __enforce_local_report(self, rep: Any, nid: str, when: str, entry: dict[str, float]) -> None:
		if when in ('call', 'teardown') and 'passed' == getattr(rep, 'outcome', None) and nid not in self.__failed_nodes and self.__max_seconds < entry['total']:
			self.__failed_nodes.add(nid)
			rep.outcome = 'failed'
			rep.longrepr = f"PER-TEST-DURATION-GATE: {nid} took {entry['total']:.4f}s (setup={entry['setup']:.4f}s, call={entry['call']:.4f}s, teardown={entry['teardown']:.4f}s), exceeding hard limit {self.__max_seconds:.3f}s (0 waivers)"
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :meth:`PerTestDurationPlugin.pytest_runtest_protocol()`
	def __finalize_local_reports(self, item: Any, best_rep: list[Any], best_ent: dict[str, float] | None) -> None:
		nid = str(getattr(item, 'nodeid', '') or '')
		if None is not best_ent:
			self.__records[nid] = best_ent
			# 2027-01-01
			# "Enable fixture-preserving warm duration retries in shard-mode test runners":
			# https://github.com/dmitry-ai/harness/issues/1631
			if WarmDurationRetryPolicy.should_enforce_local(self.__shards_dir) and best_ent.get('passed', True) and self.__max_seconds < best_ent['total']:
				for rep in best_rep:
					self.__enforce_local_report(rep, nid, str(getattr(rep, 'when', '') or ''), best_ent)
		for rep in best_rep:
			item.ihook.pytest_runtest_logreport(report=rep)
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :meth:`PerTestDurationPlugin.pytest_runtest_protocol()`
	def __run_attempt(self, item: Any, nextitem: Any, run_proto: Any) -> tuple[list[Any], dict[str, float] | None]:
		nid = str(getattr(item, 'nodeid', '') or '')
		self.__records.pop(nid, None)
		self.__failed_nodes.discard(nid)
		self.__defer_nid = nid
		try:
			reps = list(run_proto(item, log=False, nextitem=nextitem) or ())
		finally:
			self.__defer_nid = None
		return (reps, self.__records.get(nid))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationPlugin.pytest_sessionfinish()`
	# @used-by tests/181–200/182.py::T182::t13
	# @used-by tests/1–20/4.py::T4::t1
	def flush(self) -> Path | None:
		worker = str(os.environ.get('PYTEST_XDIST_WORKER') or 'main').strip()
		# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
		return PerTestDurationPlugin.write_records_shard(self.__shards_dir, self.__records, worker=worker)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by pytest
	# @used-by tests/1–20/4.py::T4::t11
	def pytest_runtest_makereport(self, item: Any, call: Any):
		outcome = yield
		self.record_report(outcome.get_result())
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by pytest
	# @used-by tests/181–200/182.py::T182::t1
	# @used-by tests/181–200/182.py::T182::t13
	# @used-by tests/181–200/182.py::T182::t2
	# @used-by tests/1–20/4.py::T4::t11
	def pytest_runtest_protocol(self, item: Any, nextitem: Any) -> bool | None:
		# 2027-01-01
		# "Enable fixture-preserving warm duration retries in shard-mode test runners":
		# https://github.com/dmitry-ai/harness/issues/1631
		from _pytest.runner import runtestprotocol
		item.ihook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
		best_rep, best_ent = ([], None)
		for _ in range(1 + PerTestDurationPlugin.MAX_LOCAL_RETRIES):
			reps, ent = self.__run_attempt(item, nextitem, runtestprotocol)
			if (not best_rep) or WarmDurationRetryPolicy.is_better_attempt(best_ent, ent):
				best_rep, best_ent = (reps, ent)
			if WarmDurationRetryPolicy.should_stop_retry(ent, self.__max_seconds):
				break
		self.__finalize_local_reports(item, best_rep, best_ent)
		item.ihook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
		return True
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by pytest
	def pytest_sessionfinish(self, session: Any, exitstatus: int) -> None:
		self.flush()
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`PerTestDurationPlugin.pytest_runtest_makereport()`
	# @used-by tests/181–200/182.py::T182::t1
	# @used-by tests/181–200/182.py::T182::t13
	# @used-by tests/181–200/182.py::T182::t2
	# @used-by tests/1–20/4.py::T4::t1
	# @used-by tests/1–20/4.py::T4::t2
	def record_report(self, rep: Any) -> None:
		when = str(getattr(rep, 'when', '') or '')
		if when in ('setup', 'call', 'teardown'):
			nid = str(getattr(rep, 'nodeid', '') or '')
			dur = max(0.0, float(getattr(rep, 'duration', 0.0) or 0.0))
			entry = self.__records.setdefault(nid, {'call': 0.0, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.0})
			entry[when] = round(entry[when] + dur, 6)
			entry['total'] = round(entry['setup'] + entry['call'] + entry['teardown'], 6)
			if 'passed' != getattr(rep, 'outcome', None):
				entry['passed'] = False
			# 2026-12-30
			# "Implement local warm anti-jitter retries in duration test runners":
			# https://github.com/dmitry-ai/harness/issues/1396
			# 2027-01-01
			# "Enable fixture-preserving warm duration retries in shard-mode test runners":
			# https://github.com/dmitry-ai/harness/issues/1631
			if WarmDurationRetryPolicy.should_enforce_local(self.__shards_dir) and self.__defer_nid != nid:
				self.__enforce_local_report(rep, nid, when, entry)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`PerTestDurationPlugin.__init__()`
	@classmethod
	def __ensure_pytest_hookimpl(cls) -> None:
		pt = sys.modules.get('pytest')
		if None is not pt:
			# 2026-12-30
			# "Implement local warm anti-jitter retries in duration test runners":
			# https://github.com/dmitry-ai/harness/issues/1396
			for name, kw in (('pytest_runtest_makereport', {'hookwrapper': True}), ('pytest_runtest_protocol', {'tryfirst': True})):
				fn = getattr(cls, name)
				if not getattr(fn, '_df_hookimpl_attached', False):
					wrapped = pt.hookimpl(**kw)(fn)
					wrapped._df_hookimpl_attached = True
					setattr(cls, name, wrapped)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :func:`conftest.pytest_configure()`
	@classmethod
	def from_env(cls) -> PerTestDurationPlugin:
		raw = str(os.environ.get(cls.SHARDS_DIR_ENV) or '').strip()
		return cls(shards_dir=Path(raw) if raw else None)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.__execute_suite()`
	# @used-by :meth:`PerTestDurationPlugin.flush()`
	# @used-by tests/181–200/197.py::T197::t8
	# @used-by tests/1–20/4.py::T4::t7
	@staticmethod
	def write_records_shard(shards_dir: Path | None, records: dict[str, dict[str, Any]], *, worker: str='main') -> Path | None:
		r: Path | None = None
		if None is not shards_dir and records:
			# 2026-12-31
			# "Route PerTestDurationPlugin shards through AtomicWriter":
			# https://github.com/dmitry-ai/harness/issues/1443
			from Df.Harness.Config.AtomicWriter import AtomicWriter
			dest = Path(shards_dir).resolve() / f'dur-{worker}-{os.getpid()}-{uuid.uuid4().hex[:8]}.json'
			AtomicWriter(dest, json.dumps(records, sort_keys=True).encode('utf-8')).run()
			r = dest
		return r