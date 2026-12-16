# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS_DIR))
from Df.Harness.Issue.ReadCache import ReadCache
# 2026-12-16 "ReadCache.verify_commit_pushed false-positives when parallel session adds local commit ahead of origin/main": https://github.com/dmitry-ai/harness/issues/758
class ReadCacheVerifyCommitPushedTests(unittest.TestCase):
	# @used-by :meth:`ReadCacheVerifyCommitPushedTests.test_pushed_commit_passes_when_newer_local_commit_is_ahead_of_upstream()`
	@staticmethod
	def __git(*args: str) -> str:
		return subprocess.run(['git', *args], check=True, capture_output=True, stdin=subprocess.DEVNULL, text=True, timeout=30).stdout.strip()
	# @used-by :mod:`unittest`
	def test_pushed_commit_passes_when_newer_local_commit_is_ahead_of_upstream(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			remote = root / 'origin.git'
			local = root / 'local'
			ReadCacheVerifyCommitPushedTests.__git('init', '--bare', str(remote))
			ReadCacheVerifyCommitPushedTests.__git('clone', str(remote), str(local))
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'config', 'user.email', 't@example.com')
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'config', 'user.name', 'Tester')
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'checkout', '-B', 'main')
			(local / 'a.py').write_text('x = 1\n', encoding='utf-8')
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'add', 'a.py')
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'commit', '-m', 'https://github.com/acme/demo/issues/1')
			commit_a = ReadCacheVerifyCommitPushedTests.__git('-C', str(local), '--no-optional-locks', 'rev-parse', 'HEAD')
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'push', '-u', 'origin', 'main')
			(local / 'b.py').write_text('y = 2\n', encoding='utf-8')
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'add', 'b.py')
			ReadCacheVerifyCommitPushedTests.__git('-C', str(local), 'commit', '-m', 'https://github.com/acme/demo/issues/2')
			commit_b = ReadCacheVerifyCommitPushedTests.__git('-C', str(local), '--no-optional-locks', 'rev-parse', 'HEAD')
			rc = ReadCache()
			self.assertTrue(rc.verify_commit_pushed(local, commit_a, 'https://github.com/acme/demo/issues/1'))
			with self.assertRaises(ValueError):
				rc.verify_commit_pushed(local, commit_b, 'https://github.com/acme/demo/issues/2')
if '__main__' == __name__:
	unittest.main()
