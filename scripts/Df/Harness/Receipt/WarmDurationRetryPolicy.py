# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2027-01-01
# "Enable fixture-preserving warm duration retries in shard-mode test runners":
# https://github.com/dmitry-ai/harness/issues/1631
class WarmDurationRetryPolicy:
	HARD_MAX_TEST_SECONDS = 0.100
	MAX_LOCAL_RETRIES = 2
	# 2027-01-01
	# "Enable fixture-preserving warm duration retries in shard-mode test runners":
	# https://github.com/dmitry-ai/harness/issues/1631
	# @used-by :meth:`Df.Harness.Receipt.PerTestDurationPlugin.PerTestDurationPlugin.pytest_runtest_protocol()`
	@staticmethod
	def is_better_attempt(best_ent: dict[str, float] | None, ent: dict[str, float] | None) -> bool:
		return None is not ent and bool(ent.get('passed', True)) and (None is best_ent or ent['total'] < best_ent['total'])
	# 2027-01-01
	# "Enable fixture-preserving warm duration retries in shard-mode test runners":
	# https://github.com/dmitry-ai/harness/issues/1631
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.__retry_local_duration()`
	@staticmethod
	def is_better_duration(best_dur: float, candidate_dur: float, *, passed: bool) -> bool:
		return passed and candidate_dur < best_dur
	# 2027-01-01
	# "Enable fixture-preserving warm duration retries in shard-mode test runners":
	# https://github.com/dmitry-ai/harness/issues/1631
	# @used-by :meth:`Df.Harness.Receipt.PerTestDurationPlugin.PerTestDurationPlugin.__finalize_local_reports()`
	# @used-by :meth:`Df.Harness.Receipt.PerTestDurationPlugin.PerTestDurationPlugin.record_report()`
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.__execute_suite()`
	# @used-by tests/181–200/182.py::T182::t13
	@staticmethod
	def should_enforce_local(shards_dir: Path | None) -> bool:
		return None is shards_dir
	# 2027-01-01
	# "Enable fixture-preserving warm duration retries in shard-mode test runners":
	# https://github.com/dmitry-ai/harness/issues/1631
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.__on_stop()`
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.__retry_local_duration()`
	# @used-by :meth:`WarmDurationRetryPolicy.should_stop_retry()`
	@staticmethod
	def should_retry_warm(passed: bool, total: float, max_seconds: float=HARD_MAX_TEST_SECONDS) -> bool:
		return passed and max_seconds < total
	# 2027-01-01
	# "Enable fixture-preserving warm duration retries in shard-mode test runners":
	# https://github.com/dmitry-ai/harness/issues/1631
	# @used-by :meth:`Df.Harness.Receipt.PerTestDurationPlugin.PerTestDurationPlugin.pytest_runtest_protocol()`
	@staticmethod
	def should_stop_retry(ent: dict[str, float] | None, max_seconds: float=HARD_MAX_TEST_SECONDS) -> bool:
		return (not ent) or (not WarmDurationRetryPolicy.should_retry_warm(bool(ent.get('passed', True)), float(ent['total']), max_seconds))