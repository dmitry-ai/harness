# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from Df.Core.Exception import Exception as DFE
from Df.Core.Text.Marker import Marker
from Df.Core.lib.float import dff_eq
from Df.Core.lib.lang.type.conversion.string import df_string
from Df.Core.lib.option import df_option, df_option_0, df_option_v
from Df.Harness.Text.Browser.DomPoller import DomPoller
from Df.Harness.lib import storage as lib_storage
from Df.Qa.Trace.Formatter import Formatter
from Df.Qa.lib.dump import df_dump
from Df.Qa.lib.dump.type import df_type
from Df.Qa.lib.validation.assert_.array import df_assert_count
from Df.Qa.lib.validation.assert_.numeric_comparison import df_assert_gt, df_assert_gt0, df_assert_lt
from Df.Qa.lib.validation.assert_.stringable import df_assert_stringable
from Df.Qa.lib.validation.param import df_param_sne
from agent_tools import storage
from agent_tools.tdd.commands import shell_code_write_targets, shell_write_targets
from git_fixture_cache import FakeClock
import inspect
import io
import os
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T27(unittest.TestCase):
	_URL = 'https://portal.invalid/case/1'
	_CHALLENGE = {'html': '<html><head><title>Just a moment...</title></head><body><p>Checking your browser before accessing</p></body></html>', 'readyState': 'complete', 'textLen': 40, 'title': 'Just a moment...', 'url': _URL}
	_FULL = {'html': '<html><body><nav>Support</nav><div>Message one</div><div>Message two</div></body></html>', 'readyState': 'complete', 'textLen': 40, 'title': 'Portal', 'url': _URL}
	_SHELL = {'html': '<html><body><nav>Support</nav><p>Loading</p></body></html>', 'readyState': 'complete', 'textLen': 18, 'title': 'Portal', 'url': _URL}
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :meth:`T27.t4()`
	# @used-by :meth:`T27.t5()`
	@staticmethod
	def _poll_dom(pages: list[dict], **kwargs) -> tuple[dict, int, float]:
		clock = FakeClock(1000.0)
		sess = Mock()
		sess.send.side_effect = lambda *_a, **_k: {'result': {'value': dict(pages[min(sess.send.call_count - 1, len(pages) - 1)])}}
		with patch('Df.Harness.Text.Browser.DomPoller.time', clock):
			data = DomPoller(sess, 'sid', kwargs.pop('timeout', 60), **kwargs).poll()
		return (data, sess.send.call_count, clock.time() - 1000.0)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			outside, fake_tmp = (base / 'prod_like', base / 'other_tmp')
			outside.mkdir()
			fake_tmp.mkdir()
			with patch.dict(os.environ, {}, clear=False), patch.object(storage.os, 'fsync', wraps=os.fsync) as spy_def:
				os.environ.pop('HARNESS_TEST_NO_FSYNC', None)
				storage.replace_bytes(base / 'a.bin', b'alpha')
				self.assertEqual((1, b'alpha'), (spy_def.call_count, (base / 'a.bin').read_bytes()))
			with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), patch.object(storage.os, 'fsync', wraps=os.fsync) as spy_z:
				storage.replace_bytes(base / 'b.bin', b'beta')
				self.assertEqual((1, b'beta'), (spy_z.call_count, (base / 'b.bin').read_bytes()))
			with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}, clear=False), patch.object(storage.os, 'fsync', wraps=os.fsync) as spy_s:
				storage.replace_bytes(base / 'fast.bin', b'fast')
				self.assertEqual((0, b'fast'), (spy_s.call_count, (base / 'fast.bin').read_bytes()))
			with patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '1'}, clear=False), patch.object(storage.tempfile, 'gettempdir', return_value=str(fake_tmp)), patch.object(storage.os, 'fsync', wraps=os.fsync) as spy_out:
				storage.replace_bytes(outside / 'c.bin', b'durable')
				self.assertEqual((1, b'durable'), (spy_out.call_count, (outside / 'c.bin').read_bytes()))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		stream = io.BytesIO(b' ')
		stream.fileno = lambda: 3
		attempts, sleeps = ([0], [])
		# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
		# @used-by :meth:`T27.t2()`
		def _flaky(*_a, **_kw) -> None:
			attempts[0] += 1
			if 6 > attempts[0]:
				raise OSError('busy')
		with patch.object(lib_storage, 'df_is_windows', return_value=True), patch('msvcrt.locking', side_effect=_flaky), patch.object(lib_storage.time, 'sleep', side_effect=sleeps.append):
			lib_storage._acquire_stream_lock(stream, Path('demo.lock'), 5.0)
		self.assertEqual(5, len(sleeps))
		self.assertLess(sleeps[0], 0.01)
		self.assertGreater(sleeps[1], sleeps[0])
		self.assertLessEqual(max(sleeps), 0.05)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			cmd = (
				"[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)\n@'\n"
				"from pathlib import Path\n# Replace a.js -> b.js\ntag = '<script src=\"x\"></script>'\n"
				"Path('analysis-candidate.json').write_text('{}', encoding='utf-8')\n'@ | python -"
			)
			self.assertEqual([base / 'analysis-candidate.json'], shell_write_targets(cmd, cwd=base))
			self.assertEqual([], shell_code_write_targets(cmd, cwd=base))
			for safe in ('@"\n# foo.js -> bar.js\nprint("a => baz.py")\n"@ | python -', "cat <<'EOF' | python -\n# alpha.js -> beta.js\necho hi > fake.py\nEOF", 'python -c "x = \'a -> bogus.js\'; y = \'c > bogus2.py\'"'):
				self.assertEqual([], shell_code_write_targets(safe, cwd=base))
			self.assertEqual([base / 'real.js'], shell_code_write_targets('echo "a -> fake.js" > real.js', cwd=base))
			self.assertEqual([base / 'generated.py'], shell_code_write_targets('cat <<EOF > generated.py\n# comment -> ignored.js\nprint(1)\nEOF', cwd=base))
			self.assertEqual([base / 'prod.js'], shell_code_write_targets("@'\nfrom pathlib import Path\nPath('prod.js').write_text('x', encoding='utf-8')\n'@ | python -", cwd=base))
			self.assertEqual([base / 'worker.py'], shell_code_write_targets("@'\nopen('worker.py', 'w', encoding='utf-8').write('x')\n'@ | python -", cwd=base))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		pages = [T27._SHELL] * 4 + [T27._FULL]
		data, reads, _ = T27._poll_dom(pages, settle=2.0)
		self.assertIn('Message two', data['html'])
		self.assertLess(5, reads)
		self.assertNotIn('Message two', T27._poll_dom(pages)[0]['html'])
		data_s, reads_s, el_s = T27._poll_dom([T27._FULL], settle=1.0)
		self.assertTrue('Message one' in data_s['html'] and 1.0 <= el_s and 3 < reads_s)
		self.assertEqual((1, 0.0), T27._poll_dom([T27._FULL])[1:])
		data_c, _, el_c = T27._poll_dom([T27._CHALLENGE], settle=30.0)
		self.assertTrue('Just a moment' in data_c['html'] and 5.0 > el_c)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertLessEqual(2.5, T27._poll_dom([{**T27._FULL, 'readyState': 'interactive'}] * 5 + [T27._FULL], settle=1.0)[2])
		clock, sess = (FakeClock(1000.0), Mock())
		sess.send.side_effect = lambda *_a, **_k: {'result': {'value': {**T27._FULL, 'html': f'<html><body><p>Message</p><span data-n={sess.send.call_count}></span></body></html>'}}}
		with patch('Df.Harness.Text.Browser.DomPoller.time', clock):
			data = DomPoller(sess, 'sid', 10.0, settle=1.0).poll()
		self.assertTrue(40 == data['textLen'] and 3.0 > clock.time() - 1000.0)
		hidden = {'html': '<html><body><span aria-hidden="true">Loading</span></body></html>', 'readyState': 'complete', 'textLen': 0, 'title': 'P', 'url': T27._URL}
		self.assertIn('Message two', T27._poll_dom([hidden] * 8 + [T27._FULL], settle=1.0)[0]['html'])
		busy = {'html': '<html><body><nav>Menu</nav><div class="loader"><svg class="fa-spin"></svg></div></body></html>', 'readyState': 'complete', 'textLen': 40, 'title': 'Portal', 'url': T27._URL}
		self.assertIn('Message two', T27._poll_dom([busy] * 8 + [T27._FULL], settle=1.0)[0]['html'])
		aria = {'html': '<html><body><nav>Menu</nav><section aria-busy="true"></section></body></html>', 'readyState': 'complete', 'textLen': 40, 'title': 'Portal', 'url': T27._URL}
		self.assertIn('Message two', T27._poll_dom([aria] * 8 + [T27._FULL], settle=1.0)[0]['html'])
		styled = {'html': '<html><head><style>.fa-spin { animation: spin 1s; } .loader { display: block; }</style><script>const x = "<div class=\'loading-block\'></div>";</script></head><body><nav>Support</nav><div>Message two</div></body></html>', 'readyState': 'complete', 'textLen': 40, 'title': 'Portal', 'url': T27._URL}
		data_st, _, el_st = T27._poll_dom([styled], settle=1.0, timeout=15.0)
		self.assertTrue('Message two' in data_st['html'] and 3.0 > el_st)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertEqual(2, DFE('boom', 2).getStackLevelsCountToSkip())
		self.assertTrue(dff_eq(0, 0) and dff_eq(-10.0, -10.0) and dff_eq(-100.0, -100.05) and (not dff_eq(-100.0, -101.0)))
		mk = Marker('<![CDATA[', ']]>')
		self.assertIs(True, mk.marked('<![CDATA[x]]>'))
		self.assertIs(False, mk.marked('x'))
		self.assertEqual([{'label': '-- select a value --', 'value': 0}, {'label': 'A', 'value': 'a'}], df_option_0([df_option('a', 'A')]))
		self.assertEqual(('US', 'fallback'), (df_option_v({'label': 'USA', 'value': 'US'}), df_option_v({}, 'fallback')))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with self.assertRaises(DFE):
			df_assert_gt(5, 5)
		with self.assertRaises(DFE):
			df_assert_gt0(0)
		with self.assertRaises(DFE):
			df_assert_lt(5, 5)
		# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
		# @used-by :meth:`T27.t7()`
		def _fast_stack() -> list:
			cur, out = (inspect.currentframe(), [])
			while None is not cur and 4 > len(out):
				out.append(SimpleNamespace(frame=cur))
				cur = cur.f_back
			return out[1:]
		with self.assertRaises(DFE) as cm, patch('Df.Core.lib.lang.prop.custom.inspect.stack', _fast_stack):
			df_assert_count(3, [1, 2])
		self.assertEqual('The array should have 3 elements, but it has 2.', cm.exception.message())
		# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
		class _BoomStr:
			# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
			# @used-by :meth:`T27.t7()`
			def __str__(self) -> str:
				raise RuntimeError('no str')
		# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
		class _BoomIter:
			# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
			# @used-by :meth:`T27.t7()`
			def __iter__(self):
				raise RuntimeError('no iter')
		self.assertTrue('an object:' in df_type(_BoomStr()) and '_BoomStr' in df_type(_BoomStr()))
		self.assertTrue('an object:' in df_type(_BoomIter()) and '_BoomIter' in df_type(_BoomIter()))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
		# @used-by :meth:`T27.t8()`
		def _check_token(token: str) -> str:
			return df_param_sne(token, 0)
		with self.assertRaises(DFE) as cm:
			_check_token('')
		self.assertTrue('The argument' in cm.exception.message() and 2 == cm.exception.getStackLevelsCountToSkip() and None is cm.exception._prev())
		# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
		class _BrokenTrace:
			# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
			# @used-by :meth:`T27.t8()`
			def __iter__(self):
				raise RuntimeError('broken trace')
		# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
		class _MultiStr:
			# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
			# @used-by :meth:`T27.t8()`
			def __str__(self) -> str:
				return 'line1\nline2'
		self.assertEqual('broken trace', Formatter.p(_BrokenTrace()))
		self.assertEqual(('ok', 'hello', '\u00abhi\u00bb (str)'), (df_assert_stringable('ok', 'bad'), df_string('hello'), df_type('hi')))
		self.assertIn('\n\tline1', df_dump(_MultiStr()))