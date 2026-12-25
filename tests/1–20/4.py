# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
import json
import tempfile
import unittest
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
class T4(unittest.TestCase):
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`T4.t1()`
	# @used-by :meth:`T4.t3()`
	# @used-by :meth:`T4.t4()`
	# @used-by :meth:`T4.t5()`
	# @used-by :meth:`T4.t6()`
	@staticmethod
	def _write_shard(shards_dir: Path, name: str, payload: dict) -> Path:
		fp = shards_dir / name
		fp.write_text(json.dumps(payload), encoding='utf-8')
		return fp
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(0.100, PerTestDurationPlugin.HARD_MAX_TEST_SECONDS)
		self.assertEqual('HARNESS_DURATION_SHARDS_DIR', PerTestDurationPlugin.SHARDS_DIR_ENV)
		with tempfile.TemporaryDirectory() as td:
			sdir = Path(td).resolve()
			pl = PerTestDurationPlugin(shards_dir=sdir)
			pl.record_report(SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t1', when='setup', duration=0.01, outcome='passed', longrepr=None))
			pl.record_report(SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t1', when='call', duration=0.025, outcome='passed', longrepr=None))
			pl.record_report(SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t1', when='teardown', duration=0.005, outcome='passed', longrepr=None))
			written = pl.flush()
			self.assertIsNotNone(written)
			self.assertTrue(written.is_file())
			loaded = PerTestDurationGate.load_shards(sdir)
			self.assertAlmostEqual(0.04, loaded['tests/1\u201320/1.py::T1::t1']['total'], places=6)
			T4._write_shard(sdir, 'dup.json', {'tests/1\u201320/1.py::T1::t1': {'setup': 0.02, 'call': 0.05, 'teardown': 0.01, 'total': 0.08}})
			merged = PerTestDurationGate.load_shards(sdir)
			self.assertAlmostEqual(0.08, merged['tests/1\u201320/1.py::T1::t1']['total'], places=6)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		pl = PerTestDurationPlugin(shards_dir=None)
		fast = SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t1', when='call', duration=0.04, outcome='passed', longrepr=None)
		pl.record_report(fast)
		self.assertEqual('passed', fast.outcome)
		slow_call = SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t2', when='call', duration=0.12, outcome='passed', longrepr=None)
		pl.record_report(slow_call)
		self.assertEqual('failed', slow_call.outcome)
		self.assertIn('PER-TEST-DURATION-GATE', str(slow_call.longrepr))
		pl.record_report(SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t3', when='setup', duration=0.04, outcome='passed', longrepr=None))
		pl.record_report(SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t3', when='call', duration=0.04, outcome='passed', longrepr=None))
		slow_td = SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t3', when='teardown', duration=0.05, outcome='passed', longrepr=None)
		pl.record_report(slow_td)
		self.assertEqual('failed', slow_td.outcome)
		with tempfile.TemporaryDirectory() as td:
			w_pl = PerTestDurationPlugin(shards_dir=Path(td))
			w_rep = SimpleNamespace(nodeid='tests/1\u201320/1.py::T1::t4', when='call', duration=0.15, outcome='passed', longrepr=None)
			w_pl.record_report(w_rep)
			self.assertEqual('passed', w_rep.outcome)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sdir = root / 'shards'
			sdir.mkdir()
			ok0, v0, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=2, diff_files=())
			self.assertFalse(ok0)
			self.assertTrue(any(('MISSING_DURATION_SHARDS' in m for m in v0)))
			T4._write_shard(sdir, 'w0.json', {'tests/1\u201320/1.py::T1::t1': {'setup': 0.01, 'call': 0.02, 'teardown': 0.0, 'total': 0.03}})
			ok_inc, v_inc, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=2, diff_files=())
			self.assertFalse(ok_inc)
			self.assertTrue(any(('INCOMPLETE_DURATION_SHARDS' in m for m in v_inc)))
			called = []
			ok_clean, v_clean, tel = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=(), confirm_fn=lambda _t, nids: (called.append(nids) or {}))
			self.assertTrue(ok_clean)
			self.assertEqual([], v_clean)
			self.assertEqual([], called)
			self.assertEqual(0.100, tel['hard_max_seconds'])
			self.assertAlmostEqual(0.03, tel['max_test_seconds'], places=6)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		nid = 'tests/1\u201320/4.py::T4::t1'
		with tempfile.TemporaryDirectory() as td:
			root, sdir = (Path(td).resolve(), Path(td).resolve() / 'shards')
			sdir.mkdir()
			T4._write_shard(sdir, 'w0.json', {nid: {'setup': 0.01, 'call': 0.13, 'teardown': 0.0, 'total': 0.14}})
			seen: list[list[str]] = []
			warm_ok = lambda _t, nids: (seen.append(list(nids)) or {nid: {'setup': 0.01, 'call': 0.02, 'teardown': 0.0, 'total': 0.03}})
			ok_jit, v_jit, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=('tests/1\u201320/4.py',), confirm_fn=warm_ok)
			self.assertTrue(ok_jit)
			self.assertEqual([], v_jit)
			self.assertEqual([[nid]], seen)
			slow_conf = lambda _t, _n: {nid: {'setup': 0.01, 'call': 0.12, 'teardown': 0.01, 'total': 0.14}}
			ok_s3, v_s3, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=('tests/1\u201320/4.py',), confirm_fn=slow_conf)
			self.assertFalse(ok_s3)
			self.assertTrue(any(('SLOW_TEST_ADDED_OR_EDITED' in m for m in v_s3)))
			ok_s4, v_s4, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=('scripts/Df/Core/x.py',), confirm_fn=slow_conf)
			self.assertFalse(ok_s4)
			self.assertTrue(any(('PROD_DURATION_REGRESSION' in m for m in v_s4)))
			self.assertFalse(PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=(), confirm_fn=lambda _t, _n: {})[0])
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual(0.100, PerTestDurationGate.HARD_MAX_TEST_SECONDS)
		self.assertEqual(25, PerTestDurationGate.MAX_CONFIRM_CANDIDATES)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sdir = root / 'shards'
			sdir.mkdir()
			payload = {f'tests/1\u201320/4.py::T4::t{i}': {'setup': 0.0, 'call': 0.15, 'teardown': 0.0, 'total': 0.15} for i in range(1, 27)}
			T4._write_shard(sdir, 'w0.json', payload)
			called = []
			ok, viol, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=26, diff_files=('scripts/Df/Core/x.py',), confirm_fn=lambda _t, nids: (called.append(nids) or {}))
			self.assertFalse(ok)
			self.assertEqual([], called)
			self.assertEqual(26, len(viol))
			self.assertTrue(all(('PROD_DURATION_REGRESSION' in m for m in viol)))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		nid = 'tests/1\u201320/4.py::T4::t1'
		with tempfile.TemporaryDirectory() as td:
			root, sdir = (Path(td).resolve(), Path(td).resolve() / 'shards')
			sdir.mkdir()
			(root / '.git').mkdir()
			T4._write_shard(sdir, 'w0.json', {nid: {'setup': 0.0, 'call': 0.14, 'teardown': 0.0, 'total': 0.14}})
			ok_fail_conf, _, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=(), confirm_fn=lambda _t, _n: {nid: {'setup': 0.0, 'call': 0.02, 'teardown': 0.0, 'total': 0.02, 'passed': False}})
			self.assertFalse(ok_fail_conf)
			with patch('subprocess.Popen', return_value=SimpleNamespace(wait=lambda **_kw: 1)):
				self.assertEqual({}, PerTestDurationGate._PerTestDurationGate__confirm_batch(root / 'tests', [nid]))
			seen_args: list[list[str]] = []
			fake_read = lambda _g, args, **_kw: (seen_args.append(list(args)) or SimpleNamespace(returncode=0, stdout=b'tests/1\xe2\x80\x9320/4.py\x00'))
			with patch.object(RepoGate, 'run_read', fake_read):
				ok_z, v_z, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, base_ref='main', confirm_fn=lambda _t, _n: {nid: {'setup': 0.0, 'call': 0.14, 'teardown': 0.0, 'total': 0.14}})
			self.assertFalse(ok_z)
			self.assertIn('-z', seen_args[0])
			self.assertTrue(any(('SLOW_TEST_ADDED_OR_EDITED' in m for m in v_z)))