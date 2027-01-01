# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
from Df.Harness.TestRunner.UnittestDurationRunner import UnittestDurationRunner
import ast
import importlib.util
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
import io
import json
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
import os
import sys
import tempfile
import unittest
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
class T4(unittest.TestCase):
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(0.100, PerTestDurationPlugin.HARD_MAX_TEST_SECONDS)
		self.assertEqual('HARNESS_DURATION_SHARDS_DIR', PerTestDurationPlugin.SHARDS_DIR_ENV)
		with tempfile.TemporaryDirectory() as td:
			sdir = Path(td).resolve()
			pl = PerTestDurationPlugin(shards_dir=sdir)
			pl.record_report(SimpleNamespace(nodeid='tests/1–20/1.py::T1::t1', when='setup', duration=0.01, outcome='passed', longrepr=None))
			pl.record_report(SimpleNamespace(nodeid='tests/1–20/1.py::T1::t1', when='call', duration=0.025, outcome='passed', longrepr=None))
			pl.record_report(SimpleNamespace(nodeid='tests/1–20/1.py::T1::t1', when='teardown', duration=0.005, outcome='passed', longrepr=None))
			written = pl.flush()
			self.assertIsNotNone(written)
			self.assertTrue(written.is_file())
			loaded = PerTestDurationGate.load_shards(sdir)
			self.assertAlmostEqual(0.04, loaded['tests/1–20/1.py::T1::t1']['total'], places=6)
			T4._write_shard(sdir, 'dup.json', {'tests/1–20/1.py::T1::t1': {'setup': 0.02, 'call': 0.05, 'teardown': 0.01, 'total': 0.08}})
			merged = PerTestDurationGate.load_shards(sdir)
			self.assertAlmostEqual(0.08, merged['tests/1–20/1.py::T1::t1']['total'], places=6)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		pl = PerTestDurationPlugin(shards_dir=None)
		fast = SimpleNamespace(nodeid='tests/1–20/1.py::T1::t1', when='call', duration=0.04, outcome='passed', longrepr=None)
		pl.record_report(fast)
		self.assertEqual('passed', fast.outcome)
		slow_call = SimpleNamespace(nodeid='tests/1–20/1.py::T1::t2', when='call', duration=0.12, outcome='passed', longrepr=None)
		pl.record_report(slow_call)
		self.assertEqual('failed', slow_call.outcome)
		self.assertIn('PER-TEST-DURATION-GATE', str(slow_call.longrepr))
		pl.record_report(SimpleNamespace(nodeid='tests/1–20/1.py::T1::t3', when='setup', duration=0.04, outcome='passed', longrepr=None))
		pl.record_report(SimpleNamespace(nodeid='tests/1–20/1.py::T1::t3', when='call', duration=0.04, outcome='passed', longrepr=None))
		slow_td = SimpleNamespace(nodeid='tests/1–20/1.py::T1::t3', when='teardown', duration=0.05, outcome='passed', longrepr=None)
		pl.record_report(slow_td)
		self.assertEqual('failed', slow_td.outcome)
		with tempfile.TemporaryDirectory() as td:
			w_pl = PerTestDurationPlugin(shards_dir=Path(td))
			w_rep = SimpleNamespace(nodeid='tests/1–20/1.py::T1::t4', when='call', duration=0.15, outcome='passed', longrepr=None)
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
			T4._write_shard(sdir, 'w0.json', {'tests/1–20/1.py::T1::t1': {'setup': 0.01, 'call': 0.02, 'teardown': 0.0, 'total': 0.03}})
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
		nid = 'tests/1–20/4.py::T4::t1'
		with tempfile.TemporaryDirectory() as td:
			root, sdir = (Path(td).resolve(), Path(td).resolve() / 'shards')
			sdir.mkdir()
			T4._write_shard(sdir, 'w0.json', {nid: {'setup': 0.01, 'call': 0.13, 'teardown': 0.0, 'total': 0.14}})
			seen: list[list[str]] = []
			warm_ok = lambda _t, nids: (seen.append(list(nids)) or {nid: {'setup': 0.01, 'call': 0.02, 'teardown': 0.0, 'total': 0.03}})
			ok_jit, v_jit, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=('tests/1–20/4.py',), confirm_fn=warm_ok)
			self.assertTrue(ok_jit)
			self.assertEqual([], v_jit)
			self.assertEqual([[nid]], seen)
			slow_conf = lambda _t, _n: {nid: {'setup': 0.01, 'call': 0.12, 'teardown': 0.01, 'total': 0.14}}
			ok_s3, v_s3, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=1, diff_files=('tests/1–20/4.py',), confirm_fn=slow_conf)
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
			payload = {f'tests/1–20/4.py::T4::t{i}': {'setup': 0.0, 'call': 0.15, 'teardown': 0.0, 'total': 0.15} for i in range(1, 27)}
			T4._write_shard(sdir, 'w0.json', payload)
			called = []
			# 2026-12-30
			# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
			# https://github.com/dmitry-ai/harness/issues/1398
			# RATCHET-OK: Issue #1398 removes unchecked overflow rest attribution, reporting unconfirmed_overflow_count=16 instead of 26 breaches
			ok, viol, tel = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=26, diff_files=('scripts/Df/Core/x.py',), confirm_fn=lambda _t, nids: (called.append(nids) or {}))
			self.assertFalse(ok)
			# 2026-12-29
			# "Enforce fail-closed host worker admission and barriered duration confirmation":
			# https://github.com/dmitry-ai/harness/issues/1259
			self.assertEqual([10], [len(b) for b in called])
			self.assertEqual((10, 16), (len(viol), tel['unconfirmed_overflow_count']))
			self.assertTrue(all(('PROD_DURATION_REGRESSION' in m for m in viol)))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		nid = 'tests/1–20/4.py::T4::t1'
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
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		pl_path = Path(PerTestDurationPlugin.__module__.replace('.', '/') + '.py')
		full_pl = Path(__file__).resolve().parents[2] / 'scripts' / pl_path
		tree = ast.parse(full_pl.read_text(encoding='utf-8'))
		top_imps = {a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names} | {str(n.module or '') for n in tree.body if isinstance(n, ast.ImportFrom)}
		self.assertNotIn('pytest', top_imps)
		with tempfile.TemporaryDirectory() as td:
			sdir = Path(td).resolve()
			written = PerTestDurationPlugin.write_records_shard(sdir, {'tests/1–20/4.py::T4::t1': {'call': 0.02, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.02}}, worker='u1')
			self.assertIsNotNone(written)
			self.assertAlmostEqual(0.02, PerTestDurationGate.load_shards(sdir)['tests/1–20/4.py::T4::t1']['total'], places=6)
			seen_cmds: list[list[str]] = []
			fake_popen = lambda cmd, **_kw: (seen_cmds.append(list(cmd)) or SimpleNamespace(wait=lambda **_w: 1))
			with patch.object(importlib.util, 'find_spec', return_value=None), patch('subprocess.Popen', side_effect=fake_popen):
				PerTestDurationGate._PerTestDurationGate__confirm_batch(sdir / 'tests', ['tests/1–20/4.py::T4::t1'])
		self.assertIn('Df.Harness.TestRunner.UnittestDurationRunner', seen_cmds[0])
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, sdir = (root / 'tests', root / 'shards')
			(tdir / '1–20').mkdir(parents=True)
			mod_p = tdir / '1–20/9.py'
			mod_p.write_text('import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n\tdef t2(self):\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
			# 2027-01-01
			# "Enable fixture-preserving warm duration retries in shard-mode test runners":
			# https://github.com/dmitry-ai/harness/issues/1631
			# RATCHET-OK: Issue #1631 enables 2 warm in-process retries (3 total samples) in shard mode in UnittestDurationRunner
			ticks = iter((1.0, 1.02, 2.0, 2.15, 3.0, 3.15, 4.0, 4.15))
			rc = UnittestDurationRunner.run_module(mod_p, tdir, shards_dir=sdir, perf_counter_fn=lambda: next(ticks))
			self.assertEqual(0, rc)
			loaded = PerTestDurationGate.load_shards(sdir)
			self.assertAlmostEqual(0.02, loaded['tests/1–20/9.py::T9::t1']['total'], places=4)
			self.assertAlmostEqual(0.15, loaded['tests/1–20/9.py::T9::t2']['total'], places=4)
			# 2026-12-30
			# "Implement local warm anti-jitter retries in duration test runners":
			# https://github.com/dmitry-ai/harness/issues/1396
			# RATCHET-OK: Issue #1396 adds 2 local warm anti-jitter retries (3 total samples) in UnittestDurationRunner
			ticks2 = iter((1.0, 1.15, 2.0, 2.15, 3.0, 3.15))
			rc_slow = UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/9.py::T9::t1'], shards_dir=None, perf_counter_fn=lambda: next(ticks2))
			self.assertNotEqual(0, rc_slow)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bdir, sdir = (root / 'tests/1–20', root / 'shards')
			bdir.mkdir(parents=True)
			(root / 'scripts').mkdir()
			pp = UnittestDurationRunner.worker_pythonpath(root / 'tests').split(os.pathsep)
			self.assertEqual(str(root / 'scripts'), pp[0])
			self.assertIn(str(Path(__file__).resolve().parents[2] / 'scripts'), pp)
			mod_p = bdir / '7.py'
			mod_p.write_text('import unittest\nclass T7(unittest.TestCase):\n\tdef t1(self):\n\t\twith self.subTest(k=1):\n\t\t\tself.fail("boom")\n\tdef t2(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			ticks = iter((1.0, 1.02, 2.0, 2.03))
			orig_loader = unittest.TestLoader.getTestCaseNames
			with patch.object(unittest.TestLoader, 'getTestCaseNames', lambda s, c: [n for n in dir(c) if n.startswith('test')]):
				self.assertEqual(1, UnittestDurationRunner.run_module(mod_p, bdir, failfast=False, shards_dir=sdir, perf_counter_fn=lambda: next(ticks)))
				self.assertIsNot(orig_loader, unittest.TestLoader.getTestCaseNames) or self.assertFalse(PerTestDurationGate.load_shards(sdir)['tests/1–20/7.py::T7::t1']['passed'])
			self.assertFalse(PerTestDurationGate.load_shards(sdir)['tests/1–20/7.py::T7::t1']['passed'])
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bdir, sdir = (root / 'tests/1–20', root / 'shards')
			bdir.mkdir(parents=True)
			mod_p = bdir / '8.py'
			mod_p.write_text('import unittest\nclass T8(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n\tdef t2(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			# 2026-12-30
			# "Implement local warm anti-jitter retries in duration test runners":
			# https://github.com/dmitry-ai/harness/issues/1396
			# RATCHET-OK: Issue #1396 replaces private SUT patch with spec_from_file_location and 3-attempt ticks
			with patch.object(importlib.util, 'spec_from_file_location', wraps=importlib.util.spec_from_file_location) as m_ld:
				UnittestDurationRunner.run_nodeids(bdir, ['tests/1–20/8.py::T8::t1', 'tests/1–20/8.py::T8::t2'], shards_dir=sdir, perf_counter_fn=lambda: 1.0)
			self.assertEqual(1, m_ld.call_count)
			t_ff = iter((1.0, 1.15, 1.2, 1.35, 1.4, 1.55, 2.0, 2.01))
			self.assertEqual(1, UnittestDurationRunner.run_nodeids(bdir, ['tests/1–20/8.py::T8::t1', 'tests/1–20/8.py::T8::t2'], failfast=True, shards_dir=None, perf_counter_fn=lambda: next(t_ff)))
			self.assertEqual(2.0, next(t_ff))
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		seen_h: list[bool] = []
		fake_pt = SimpleNamespace(hookimpl=lambda **kw: (seen_h.append(bool(kw.get('hookwrapper'))) or (lambda fn: fn)))
		orig_fn = PerTestDurationPlugin.pytest_runtest_makereport
		plain_fn = lambda s, i, c: orig_fn(s, i, c)
		# 2026-12-30
		# "Implement local warm anti-jitter retries in duration test runners":
		# https://github.com/dmitry-ai/harness/issues/1396
		# RATCHET-OK: Issue #1396 registers pytest_runtest_protocol(tryfirst=True) alongside pytest_runtest_makereport
		orig_pr = PerTestDurationPlugin.pytest_runtest_protocol
		plain_pr = lambda s, i, n: orig_pr(s, i, n)
		with patch.dict(sys.modules, {'pytest': None}), patch.object(PerTestDurationPlugin, 'pytest_runtest_makereport', plain_fn), patch.object(PerTestDurationPlugin, 'pytest_runtest_protocol', plain_pr):
			PerTestDurationPlugin()
			self.assertEqual([], seen_h)
		with patch.dict(sys.modules, {'pytest': fake_pt}), patch.object(PerTestDurationPlugin, 'pytest_runtest_makereport', plain_fn), patch.object(PerTestDurationPlugin, 'pytest_runtest_protocol', plain_pr):
			PerTestDurationPlugin()
			self.assertEqual([True, False], seen_h)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, sdir = (root / 'tests', root / 'shards')
			(tdir / '1–20').mkdir(parents=True)
			mod_p = tdir / '1–20/6.py'
			mod_p.write_text('import unittest\nclass T6(unittest.TestCase):\n\tdef t1(self):\n\t\tself.fail("f")\n\t@unittest.expectedFailure\n\tdef t2(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			env = {PerTestDurationPlugin.SHARDS_DIR_ENV: str(sdir)}
			with patch.dict(os.environ, env), patch('sys.stderr', io.StringIO()):
				self.assertEqual(1, UnittestDurationRunner.main(['--tests-dir', str(tdir), '--module', str(mod_p)]))
				self.assertEqual(2, UnittestDurationRunner.main(['--tests-dir', str(tdir)]))
			loaded = PerTestDurationGate.load_shards(sdir)
			self.assertFalse(loaded['tests/1–20/6.py::T6::t1']['passed'])
			self.assertFalse(loaded['tests/1–20/6.py::T6::t2']['passed'])
	# 2026-12-29
	# "Harden PerTestDurationGate isolated confirmation against single-sample jitter":
	# https://github.com/dmitry-ai/harness/issues/1296
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		n1, n2 = ('tests/1–20/4.py::T4::t1', 'tests/1–20/4.py::T4::t2')
		with tempfile.TemporaryDirectory() as td:
			root, sdir = (Path(td).resolve(), Path(td).resolve() / 'shards')
			sdir.mkdir()
			T4._write_shard(sdir, 'w0.json', {n1: {'call': 0.14, 'setup': 0.0, 'teardown': 0.0, 'total': 0.14}, n2: {'call': 0.13, 'setup': 0.0, 'teardown': 0.0, 'total': 0.13}})
			jit_seen: list[list[str]] = []
			jit_fn = lambda _t, nids: (jit_seen.append(list(nids)) or {n: {'call': 0.04 if (n == n2 or 1 < len(jit_seen)) else 0.12, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.04 if (n == n2 or 1 < len(jit_seen)) else 0.12} for n in nids})
			ok_jit, v_jit, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=2, diff_files=(), confirm_fn=jit_fn)
			slow_seen: list[list[str]] = []
			ok_slow, _, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=2, diff_files=(), confirm_fn=lambda _t, nids: (slow_seen.append(list(nids)) or {n: {'call': 0.14, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.14} for n in nids}))
			fail_seen: list[list[str]] = []
			ok_fail, _, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=2, diff_files=(), confirm_fn=lambda _t, nids: (fail_seen.append(list(nids)) or {n: {'call': 0.02, 'passed': False, 'setup': 0.0, 'teardown': 0.0, 'total': 0.02} for n in nids}))
		self.assertTrue(ok_jit and (not v_jit) and [[n1, n2], [n1]] == jit_seen)
		self.assertTrue((not ok_slow) and 3 == len(slow_seen) and (not ok_fail) and 1 == len(fail_seen))
		self.assertTrue(LandTimeoutEscalationSpecification._LandTimeoutEscalationSpecification__is_repair_worktree(['scripts/Df/Harness/Tdd/PerTestDurationGate.py'], {'46'}))
	# 2026-12-30
	# "Prevent PerTestDurationGate overflow canary false attribution under isolated slowdown":
	# https://github.com/dmitry-ai/harness/issues/1326
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, sdir = (Path(td).resolve(), Path(td).resolve() / 'shards')
			sdir.mkdir()
			payload = {f'tests/1–20/4.py::T4::t{i}': {'call': 0.15, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15} for i in range(1, 27)}
			T4._write_shard(sdir, 'w0.json', payload)
			slow_id = 'tests/1–20/4.py::T4::t1'
			seen: list[list[str]] = []
			fn = lambda _t, nids: (seen.append(list(nids)) or {n: {'call': 0.15 if slow_id == n else 0.02, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15 if slow_id == n else 0.02} for n in nids})
			ok, viol, _ = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=26, diff_files=('scripts/Df/Core/x.py',), confirm_fn=fn)
			waits: list[float] = []
			with patch('subprocess.Popen', return_value=SimpleNamespace(wait=lambda timeout=0.0: (waits.append(float(timeout)) or 1))):
				PerTestDurationGate._PerTestDurationGate__confirm_batch(root / 'tests', list(payload)[:10])
		self.assertFalse(ok)
		self.assertEqual(1, len(viol))
		self.assertIn(slow_id, viol[0])
		self.assertIn(16, [len(b) for b in seen])
		self.assertGreaterEqual(waits[0], 45.0)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`T4.t1()`
	# @used-by :meth:`T4.t13()`
	# @used-by :meth:`T4.t14()`
	# @used-by :meth:`T4.t3()`
	# @used-by :meth:`T4.t4()`
	# @used-by :meth:`T4.t5()`
	# @used-by :meth:`T4.t6()`
	@staticmethod
	def _write_shard(shards_dir: Path, name: str, payload: dict) -> Path:
		fp = shards_dir / name
		fp.write_text(json.dumps(payload), encoding='utf-8')
		return fp