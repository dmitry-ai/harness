# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.UnittestDurationRunner import UnittestDurationRunner
import tempfile
import unittest
# 2026-12-30
# "Implement local warm anti-jitter retries in duration test runners":
# https://github.com/dmitry-ai/harness/issues/1396
class T182(unittest.TestCase):
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(2, PerTestDurationPlugin.MAX_LOCAL_RETRIES)
		pl = PerTestDurationPlugin(shards_dir=None)
		logged, seen_next = ([], [])
		item = SimpleNamespace(ihook=SimpleNamespace(pytest_runtest_logfinish=lambda **_k: None, pytest_runtest_logreport=lambda report: logged.append(report), pytest_runtest_logstart=lambda **_k: None), location=('t.py', 1, 't1'), nodeid='tests/1–20/1.py::T1::t1')
		durs = iter((0.15, 0.02))
		# @used-by :meth:`T182.t1()`
		def _proto(it, *, log=True, nextitem=None):
			seen_next.append((log, nextitem))
			rep = SimpleNamespace(duration=next(durs), longrepr=None, nodeid=it.nodeid, outcome='passed', when='call')
			pl.record_report(rep)
			return [rep]
		with patch('_pytest.runner.runtestprotocol', side_effect=_proto):
			self.assertTrue(pl.pytest_runtest_protocol(item, 'next-item'))
		self.assertEqual([(False, None), (False, None)], seen_next)
		self.assertTrue(1 == len(logged) and 'passed' == logged[0].outcome)
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		pl = PerTestDurationPlugin(shards_dir=None)
		logged, calls = ([], [])
		item = SimpleNamespace(ihook=SimpleNamespace(pytest_runtest_logfinish=lambda **_k: None, pytest_runtest_logreport=lambda report: logged.append(report), pytest_runtest_logstart=lambda **_k: None), location=('t.py', 1, 't2'), nodeid='tests/1–20/1.py::T1::t2')
		# @used-by :meth:`T182.t2()`
		def _slow(it, *, log=True, nextitem=None):
			calls.append(nextitem)
			rep = SimpleNamespace(duration=0.14, longrepr=None, nodeid=it.nodeid, outcome='passed', when='call')
			pl.record_report(rep)
			return [rep]
		with patch('_pytest.runner.runtestprotocol', side_effect=_slow):
			self.assertTrue(pl.pytest_runtest_protocol(item, 'nxt'))
		self.assertEqual([None, None, 'nxt'], calls)
		self.assertTrue(1 == len(logged) and 'failed' == logged[0].outcome and 'PER-TEST-DURATION-GATE' in str(logged[0].longrepr))
		with tempfile.TemporaryDirectory() as td:
			self.assertIsNone(PerTestDurationPlugin(shards_dir=Path(td)).pytest_runtest_protocol(item, 'nxt'))
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual(2, UnittestDurationRunner.MAX_LOCAL_RETRIES)
		tdir = Path(__file__).resolve().parents[1]
		ticks = iter((1.0, 1.16, 2.0, 2.02))
		rc = UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(ticks))
		self.assertEqual(0, rc)
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir = Path(__file__).resolve().parents[1]
		slow_ticks = iter((1.0, 1.15, 2.0, 2.14, 3.0, 3.13))
		self.assertEqual(1, UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(slow_ticks)))
		fail_ticks = iter((1.0, 1.25))
		with patch.object(TestLayoutSpecification, 'is_test_method_name', return_value=False):
			self.assertEqual(1, UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(fail_ticks)))
if '__main__' == __name__:
	unittest.main()