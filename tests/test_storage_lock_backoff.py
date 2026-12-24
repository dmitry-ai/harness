# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Use exponential backoff in _acquire_stream_lock to eliminate contention sleep": https://github.com/dmitry-ai/harness/issues/891
from __future__ import annotations
from pathlib import Path
from unittest import mock
import io
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.__dict__['path']:
	sys.__dict__['path'].insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class StorageLockBackoffTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_acquire_stream_lock_uses_bounded_exponential_backoff(self) -> None:
		from Df.Harness.lib import storage
		stream = io.BytesIO(b' ')
		stream.fileno = lambda: 3  # type: ignore[method-assign]
		attempts = {'n': 0}
		sleeps: list[float] = []
		# @used-by :meth:`StorageLockBackoffTests.test_01_acquire_stream_lock_uses_bounded_exponential_backoff()`
		def _flaky_lock(*_a, **_kw):
			attempts['n'] += 1
			if 6 > attempts['n']:
				raise OSError('busy')
		# @used-by :meth:`StorageLockBackoffTests.test_01_acquire_stream_lock_uses_bounded_exponential_backoff()`
		def _rec_sleep(sec: float) -> None:
			sleeps.append(sec)
		with mock.patch.object(storage, 'df_is_windows', return_value=True):
			with mock.patch('msvcrt.locking', side_effect=_flaky_lock):
				with mock.patch.object(storage.time, 'sleep', side_effect=_rec_sleep):
					storage._acquire_stream_lock(stream, Path('demo.lock'), 5.0)
		self.assertEqual(5, len(sleeps))
		self.assertLess(sleeps[0], 0.01)
		self.assertGreater(sleeps[1], sleeps[0])
		self.assertLessEqual(max(sleeps), 0.05)
if '__main__' == __name__:
	unittest.main()