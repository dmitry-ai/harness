# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from types import SimpleNamespace
from Df.Harness.Review.QuorumChecker import QuorumChecker
import unittest
# 2026-12-30
# "Unify Review quorum on a single independent falsifier in QuorumChecker":
# https://github.com/dmitry-ai/harness/issues/1312
class T159(unittest.TestCase):
	# 2026-12-30
	# "Unify Review quorum on a single independent falsifier in QuorumChecker":
	# https://github.com/dmitry-ai/harness/issues/1312
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		ev = SimpleNamespace(latest_for_subject=lambda _p: {'r0': {'result': 'needs_changes'}}, significant_findings=lambda _s: True)
		pkg_sig = {'risk': 'significant', 'subject_sha256': 's1'}
		indep = [{'independent': True, 'review_mode': 'falsifier', 'reviewer_id': 'r1'}]
		self_rev = [{'independent': False, 'review_mode': 'falsifier', 'reviewer_id': 'p1'}]
		self.assertTrue(QuorumChecker(ev, pkg_sig, {'r0': {'result': 'needs_changes'}}, indep, allow_falsifier_or_cached=False).satisfied())
		self.assertTrue(QuorumChecker(ev, pkg_sig, {'r0': {'result': 'needs_changes'}}, indep, allow_falsifier_or_cached=True).satisfied())
		self.assertFalse(QuorumChecker(ev, pkg_sig, {}, self_rev, allow_falsifier_or_cached=True).satisfied())
		self.assertFalse(QuorumChecker(ev, pkg_sig, {}, [], allow_falsifier_or_cached=True).satisfied())
		self.assertTrue(QuorumChecker(ev, {'risk': 'routine', 'subject_sha256': 's2'}, {}, self_rev).satisfied())
if '__main__' == __name__:
	unittest.main()