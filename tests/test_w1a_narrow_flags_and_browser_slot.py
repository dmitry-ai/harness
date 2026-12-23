# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import contextvars
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class W1aNarrowFlagsAndBrowserSlotTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_narrow_pytest_flag_specification_and_command_inspector_reject_filters_and_subdirs(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.PytestReceiptPlugin import PytestReceiptPlugin
		from Df.Harness.Tdd.CommandInspector import CommandInspector
		from Df.Harness.Tdd.NarrowPytestFlagSpecification import NarrowPytestFlagSpecification
		narrow_cmds = (
			'pytest -k smoke tests', 'pytest -ksmoke tests', 'pytest -m slow tests', 'pytest -m "not live" tests'
			,'pytest --ignore=tests/live tests', 'pytest --ignore tests/live tests', 'pytest --ignore-glob=tests/live/* tests'
			,'pytest --deselect tests/test_a.py::test_x tests', 'pytest --lf tests', 'pytest --last-failed tests'
			,'pytest --nf tests', 'pytest --new-first tests', 'pytest --stepwise tests', 'pytest --sw tests'
			,'pytest tests/test_a.py::test_1', 'pytest tests/test_a.py', 'pytest tests/live', 'pytest C:/repo/tests/live'
			,'python scripts/harness.py run-tests tests/live', 'python -m unittest discover -s tests/live'
			,'python -m unittest discover -s tests -k smoke', 'python -m unittest -ksmoke'
		)
		for cmd in narrow_cmds:
			res = CommandInspector(cmd).classify_test_command()
			self.assertTrue(res['is_test_cmd'], cmd)
			self.assertFalse(res['is_full_suite'], cmd)
		full_cmds = (
			'pytest', 'pytest -q', 'pytest --maxfail=1 tests', 'pytest -n 4 --dist worksteal tests'
			,'pytest C:/repo/tests', 'pytest C:/tmp/tests/myrepo/tests'
			,'python scripts/harness.py run-tests tests', 'python -m unittest discover -s tests'
		)
		for cmd in full_cmds:
			res = CommandInspector(cmd).classify_test_command()
			self.assertTrue(res['is_test_cmd'], cmd)
			self.assertTrue(res['is_full_suite'], cmd)
		self.assertFalse(NarrowPytestFlagSpecification.is_full_suite_args(['-m', 'not live', 'tests']))
		self.assertFalse(NarrowPytestFlagSpecification.is_full_suite_args(['--ignore=tests/live', 'tests']))
		self.assertFalse(NarrowPytestFlagSpecification.is_full_suite_args(['tests/live']))
		self.assertTrue(NarrowPytestFlagSpecification.is_full_suite_args(['--maxfail=1', '-n', '3', 'tests']))
		with tempfile.TemporaryDirectory() as td:
			turns = Path(td).resolve() / '\ua616/data/turns'
			turns.mkdir(parents=True)
			cid = '11111111-1111-4111-8111-111111111862'
			from _pytest.config import _prepareconfig
			cases = (['-k', 'smoke', 'tests'], ['-m', 'not live', 'tests'], ['--ignore=tests/live', 'tests'], ['--ignore-glob=tests/live/*', 'tests'], ['--deselect', 'tests/test_a.py::test_x', 'tests'], ['--lf', 'tests'], ['--nf', 'tests'], ['--sw', 'tests'], ['tests/live'])
			with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': ''}, clear=False):
				for argv in cases:
					cfg = _prepareconfig(argv, plugins=[])
					PytestReceiptPlugin(target_path=turns.parents[2], turns_dir=turns, conversation_id=cid).pytest_sessionfinish(SimpleNamespace(config=cfg), 0)
				cfg_full = _prepareconfig(['-q', 'tests'], plugins=[])
				PytestReceiptPlugin(target_path=turns.parents[2], turns_dir=turns, conversation_id=cid).pytest_sessionfinish(SimpleNamespace(config=cfg_full), 0)
			recs = ExecutionReceiptRepository.query(turns_dir=turns, kind='test_run', conversation_id=cid)
			self.assertEqual(len(cases) + 1, len(recs))
			for idx, argv in enumerate(cases):
				self.assertFalse(recs[idx]['is_full_suite'], argv)
			self.assertTrue(recs[-1]['is_full_suite'])
	# @used-by :mod:`unittest`
	def test_02_process_tree_normal_popen_kwargs_windows_and_posix(self) -> None:
		from Df.Harness.TestRunner.ProcessTree import ProcessTree
		self.assertEqual(0x00000020, ProcessTree.NORMAL_PRIORITY)
		with patch('Df.Harness.TestRunner.ProcessTree.df_is_windows', return_value=True):
			win_kw = ProcessTree.normal_popen_kwargs()
			self.assertEqual({'creationflags': ProcessTree.NO_WINDOW | ProcessTree.NORMAL_PRIORITY}, win_kw)
		with patch('Df.Harness.TestRunner.ProcessTree.df_is_windows', return_value=False):
			posix_kw = ProcessTree.normal_popen_kwargs()
			self.assertEqual({'start_new_session': True}, posix_kw)
			self.assertNotIn('preexec_fn', posix_kw)
	# @used-by :mod:`unittest`
	def test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid(self) -> None:
		from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
		with tempfile.TemporaryDirectory() as td:
			sdir = Path(td).resolve()
			lease_path = sdir / '.browser-slot.lease'
			lease_path.write_text(json.dumps({'acquired_at': time.time(), 'expires_at': time.time() + 120.0, 'owner': 'dead', 'pid': 99999999}), encoding='utf-8')
			events: list[str] = []
			with WorkerSemaphore.browser_slot(slots_dir=sdir, timeout=5.0, ttl_s=10.0, heartbeat_interval=0.03) as outer:
				self.assertTrue(outer['reserved'])
				self.assertTrue(lease_path.is_file())
				first_exp = json.loads(lease_path.read_text(encoding='utf-8'))['expires_at']
				self.assertEqual([], list(sdir.glob('*.json')))
				w_lease = WorkerSemaphore(4, max_slots=4, slots_dir=sdir, wait_timeout=1.0).acquire()
				self.assertEqual(4, w_lease['granted'])
				self.assertTrue(lease_path.is_file())
				WorkerSemaphore.release(w_lease)
				with WorkerSemaphore.browser_slot(slots_dir=sdir, timeout=1.0) as inner:
					self.assertTrue(inner['reentrant'])
				# @used-by :meth:`W1aNarrowFlagsAndBrowserSlotTests.test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid()`
				def _contend() -> None:
					ctx = contextvars.Context()
					# @used-by :meth:`W1aNarrowFlagsAndBrowserSlotTests.test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid()`
					def _run() -> None:
						with WorkerSemaphore.browser_slot(slots_dir=sdir, timeout=5.0, poll_interval=0.02):
							events.append('second_entered')
					ctx.run(_run)
				th = threading.Thread(target=_contend)
				th.start()
				time.sleep(0.12)
				self.assertEqual([], events)
				self.assertGreater(json.loads(lease_path.read_text(encoding='utf-8'))['expires_at'], first_exp)
			th.join(timeout=5.0)
			self.assertEqual(['second_entered'], events)
			self.assertFalse(lease_path.is_file())
	# @used-by :mod:`unittest`
	def test_04_chrome_pipe_runner_acquires_slot_uses_normal_priority_and_polls_preferences(self) -> None:
		from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
		from Df.Harness.Text.Browser.ChromePipeRunner import ChromePipeRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			udd = root / 'udd'
			(udd / 'Default').mkdir(parents=True)
			chrome = root / 'chrome.exe'
			chrome.write_bytes(b'MZ')
			ext_dir = root / 'ext'
			ext_dir.mkdir()
			order: list[str] = []
			captured: dict[str, object] = {}
			# @used-by :meth:`W1aNarrowFlagsAndBrowserSlotTests.test_04_chrome_pipe_runner_acquires_slot_uses_normal_priority_and_polls_preferences()`
			@contextmanager
			def fake_slot(**_kw):
				order.append('slot_enter')
				try:
					yield {'reserved': True}
				finally:
					order.append('slot_exit')
			# @used-by :meth:`W1aNarrowFlagsAndBrowserSlotTests.test_04_chrome_pipe_runner_acquires_slot_uses_normal_priority_and_polls_preferences()`
			def fake_run(argv, **kw):
				order.append('run')
				captured['argv'] = argv
				captured['kw'] = kw
				captured['cfg'] = json.loads(kw['env']['HARNESS_EXT_INSTALL_CFG'])
				return subprocess.CompletedProcess(argv, 0, stdout=json.dumps([{'extension_id': 'aaaabbbbccccdddd', 'path': str(ext_dir)}]), stderr='')
			with patch('Df.Harness.Text.Browser.ChromePipeRunner.WorkerSemaphore.browser_slot', side_effect=fake_slot), patch('Df.Harness.Text.Browser.ChromePipeRunner.subprocess.run', side_effect=fake_run), patch('Df.Harness.Text.Browser.ChromePipeRunner.dfh_node_binary', return_value='node'):
				inst = ChromeExtensionInstaller(user_data_dir=udd, chrome_exe=chrome, df_extension_dir=ext_dir, harness_extension_dir=ext_dir, profiles=['Default'], extensions=[ext_dir])
				res = inst.install(check=False)
			self.assertTrue(res['valid'])
			self.assertEqual(['slot_enter', 'run', 'slot_exit'], order)
			cfg = captured['cfg']
			self.assertEqual(45.0, cfg['timeout'])
			self.assertEqual(str(udd / 'Default'), cfg['profileDir'])
			script = captured['argv'][3]
			self.assertIn('k<150', script)
			self.assertNotIn('setTimeout(ok,400)', script)
			self.assertIn('Secure Preferences', script)
			self.assertEqual(45.0, ChromePipeRunner.DEFAULT_TIMEOUT)
	# @used-by :mod:`unittest`
	def test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error(self) -> None:
		from Df.Harness.TestRunner.ProcessTree import ProcessTree
		from Df.Harness.Text.Browser.HeadlessShell import HeadlessShell
		with tempfile.TemporaryDirectory() as td:
			exe = Path(td).resolve() / '159.0.8154.59' / 'chrome-headless-shell.exe'
			exe.parent.mkdir(parents=True)
			exe.write_bytes(b'MZ')
			cfg = {'text': {'browser': {'headless_shell': {'executable': str(exe), 'user_agent_suffix': '(Dmitrii Fediuk)'}}}}
			slot_events: list[str] = []
			popen_kw: dict[str, object] = {}
			# @used-by :meth:`W1aNarrowFlagsAndBrowserSlotTests.test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error()`
			@contextmanager
			def fake_slot(**_kw):
				slot_events.append('enter')
				try:
					yield {'reserved': True}
				finally:
					slot_events.append('exit')
			# @used-by :meth:`W1aNarrowFlagsAndBrowserSlotTests.test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error()`
			def fake_popen(argv, **kw):
				popen_kw.update(kw)
				udd = Path([a.split('=', 1)[1] for a in argv if a.startswith('--user-data-dir=')][0])
				(udd / 'DevToolsActivePort').write_text('9555\n/devtools/browser/b1\n', encoding='utf-8')
				return SimpleNamespace(poll=lambda: None, terminate=lambda: None, wait=lambda timeout=None: 0, stderr=io.BytesIO(b''))
			ver = {'Browser': 'HeadlessChrome/159.0.8154.59', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9555/devtools/browser/b1'}
			with patch('Df.Harness.Text.Browser.HeadlessShell.WorkerSemaphore.browser_slot', side_effect=fake_slot), patch('Df.Harness.Text.Browser.HeadlessShell.subprocess.Popen', side_effect=fake_popen), patch('Df.Harness.Text.Browser.HeadlessShell.dfh_http_json', return_value=ver):
				with HeadlessShell(cfg):
					pass
				self.assertEqual([], slot_events)
				expected_kw = ProcessTree.normal_popen_kwargs()
				for k, v in expected_kw.items():
					self.assertEqual(v, popen_kw.get(k))
				with HeadlessShell(cfg, use_browser_slot=True):
					self.assertEqual(['enter'], slot_events)
				self.assertEqual(['enter', 'exit'], slot_events)
			slot_events.clear()
			with patch('Df.Harness.Text.Browser.HeadlessShell.WorkerSemaphore.browser_slot', side_effect=fake_slot), patch('Df.Harness.Text.Browser.HeadlessShell.subprocess.Popen', return_value=SimpleNamespace(poll=lambda: 1, terminate=lambda: None, wait=lambda timeout=None: 1, stderr=io.BytesIO(b'boom'))):
				with self.assertRaises(RuntimeError):
					with HeadlessShell(cfg, use_browser_slot=True):
						pass
			self.assertEqual(['enter', 'exit'], slot_events)
if '__main__' == __name__:
	unittest.main()
