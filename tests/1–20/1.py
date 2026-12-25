# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from git_fixture_cache import FakeClock
import unittest
# 2026-12-25 "Remove legacy subprocess tests while preserving conftest and git_fixture_cache": https://github.com/dmitry-ai/harness/issues/941
class T1(unittest.TestCase):
	# 2026-12-25 "Remove legacy subprocess tests while preserving conftest and git_fixture_cache": https://github.com/dmitry-ai/harness/issues/941
	# @used-by :mod:`unittest`
	def test_t1(self) -> None:
		clock = FakeClock(100.0)
		self.assertEqual(100.0, clock.time())
		self.assertEqual(105.0, clock.advance(5.0))
		clock.sleep(0.5)
		self.assertEqual([0.5], clock.sleeps)
		self.assertEqual(105.5, clock.monotonic())
