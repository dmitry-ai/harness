# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class W1bLiveBrowserTierTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_pytest_worksteal_runner_honors_low_priority_and_ignores_live_dir_on_root_run(self) -> None:
		from Df.Harness.TestRunner.ProcessTree import ProcessTree
		from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			live = tdir / 'live'
			live.mkdir(parents=True)
			unit_mod = tdir / 'test_unit_ok.py'
			live_mod = live / 'test_live_browser.py'
			unit_mod.write_text('import unittest\nclass U(unittest.TestCase):\n\tdef test_u(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			live_mod.write_text('import unittest\nclass L(unittest.TestCase):\n\tdef test_l(self):\n\t\tself.fail("live must not run in tier1")\n', encoding='utf-8')
			seen_kw: list[dict] = []
			seen_cmds: list[list[str]] = []
			real_popen = __import__('subprocess').Popen
			# @used-by :meth:`W1bLiveBrowserTierTests.test_01_pytest_worksteal_runner_honors_low_priority_and_ignores_live_dir_on_root_run()`
			def spy_popen(cmd, **kw):
				seen_cmds.append(list(cmd))
				seen_kw.append(dict(kw))
				return real_popen(cmd, **kw)
			with patch('Df.Harness.TestRunner.PytestWorkstealRunner.subprocess.Popen', side_effect=spy_popen):
				res_low = PytestWorkstealRunner(tdir, [unit_mod], workers=1, low_priority=True).run()
				res_norm = PytestWorkstealRunner(tdir, [unit_mod], workers=1, low_priority=False).run()
			self.assertTrue(res_low['ok'], res_low)
			self.assertTrue(res_norm['ok'], res_norm)
			self.assertEqual(1, res_low['total_tests'])
			self.assertTrue(any(('--ignore=' in arg and 'live' in arg for arg in seen_cmds[0])), seen_cmds[0])
			for k, v in ProcessTree.worker_popen_kwargs().items():
				self.assertEqual(v, seen_kw[0].get(k))
			for k, v in ProcessTree.normal_popen_kwargs().items():
				self.assertEqual(v, seen_kw[1].get(k))
	# @used-by :mod:`unittest`
	def test_02_parallel_and_suite_runners_skip_live_on_root_and_mark_live_receipt_not_full_suite(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			tdir = root / 'tests'
			live = tdir / 'live'
			live.mkdir(parents=True)
			(tdir / 'test_fast.py').write_text('import unittest\nclass F(unittest.TestCase):\n\tdef test_f(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			(live / 'test_live_stub.py').write_text('import unittest\nclass L(unittest.TestCase):\n\tdef test_l(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			_, suite_mods = SuiteRunner.discover_modules(tdir)
			self.assertEqual(['test_fast'], [m.stem for m in suite_mods])
			par_mods = ParallelRunner.discover_modules(tdir)
			self.assertEqual(['test_fast'], [m.stem for m in par_mods])
			_, live_mods = SuiteRunner.discover_modules(live)
			self.assertEqual(['test_live_stub'], [m.stem for m in live_mods])
			cid = '11111111-1111-4111-8111-111111111863'
			with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns), 'ANTIGRAVITY_CONVERSATION_ID': cid, 'HARNESS_RECEIPT_SUPPRESS': ''}, clear=False):
				p_res = ParallelRunner(live, workers=1, runner='pytest', low_priority=False, emit_receipt=True).run()
				s_res = SuiteRunner(live, workers=1, runner='pytest', low_priority=False).run()
			self.assertTrue(p_res['ok'], p_res)
			self.assertTrue(s_res['ok'], s_res)
			recs = ExecutionReceiptRepository.query(turns_dir=turns, kind='test_run', conversation_id=cid)
			self.assertEqual(2, len(recs))
			self.assertFalse(recs[0]['is_full_suite'])
			self.assertFalse(recs[1]['is_full_suite'])
	# @used-by :mod:`unittest`
	def test_03_repo_tests_live_modules_exist_and_are_excluded_from_tier1_discovery(self) -> None:
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		live_dir = WT_ROOT / 'tests' / 'live'
		expected = {'test_live_chrome_extension_installer', 'test_live_chrome_ua_extension', 'test_live_headless_shell'}
		self.assertTrue(live_dir.is_dir())
		found_live = {p.stem for p in live_dir.glob('test_*.py')}
		self.assertTrue(expected.issubset(found_live), found_live)
		_, root_suite = SuiteRunner.discover_modules(WT_ROOT / 'tests')
		root_par = ParallelRunner.discover_modules(WT_ROOT / 'tests')
		self.assertFalse(expected & {m.stem for m in root_suite})
		self.assertFalse(expected & {m.stem for m in root_par})
if '__main__' == __name__:
	unittest.main()
