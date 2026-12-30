# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from types import SimpleNamespace
from Df.Harness.Review.ReviewModeResolver import ReviewModeResolver
import unittest
# 2026-12-30 "Enforce single-falsifier review mode in ReviewModeResolver":
# https://github.com/dmitry-ai/harness/issues/1314
class T161(unittest.TestCase):
	# 2026-12-30 "Enforce single-falsifier review mode in ReviewModeResolver":
	# https://github.com/dmitry-ai/harness/issues/1314
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ev = SimpleNamespace(latest_for_subject=lambda _p: {'r0': {'result': 'needs_changes'}}, significant_findings=lambda _s: True)
		pkg_sig = {'risk': 'significant', 'subject_sha256': 's1'}
		self.assertEqual('falsifier', ReviewModeResolver({}, pkg_sig, ev).resolve())
		self.assertEqual('falsifier', ReviewModeResolver({'review_mode': 'standard'}, pkg_sig, ev).resolve())
	# 2026-12-30 "Enforce single-falsifier review mode in ReviewModeResolver":
	# https://github.com/dmitry-ai/harness/issues/1314
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ev = SimpleNamespace(latest_for_subject=lambda _p: {}, significant_findings=lambda _s: False)
		pkg_rt = {'risk': 'routine', 'subject_sha256': 's2'}
		self.assertEqual('falsifier', ReviewModeResolver({'review_mode': 'falsifier'}, pkg_rt, ev).resolve())
		self.assertIsNone(ReviewModeResolver({}, pkg_rt, ev).resolve())
		self.assertIsNone(ReviewModeResolver({'review_mode': 'standard'}, pkg_rt, ev).resolve())
if '__main__' == __name__:
	unittest.main()