# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
import unittest
# 2026-12-27 "Relax small-branch warm delta threshold in ConvergenceLedger": https://github.com/dmitry-ai/harness/issues/1061
# @used-by :mod:`unittest`
class T84(unittest.TestCase):
	_ISSUE = 'https://github.com/dmitry-ai/harness/issues/1061'
	_REPO = 'C:/work/repo'
	_T0 = '2026-12-27T10:00:00+00:00'
	_T_OK = '2026-12-27T10:02:00+00:00'
	_T_OLD = '2026-12-27T10:10:01+00:00'
	# 2026-12-27 "Relax small-branch warm delta threshold in ConvergenceLedger": https://github.com/dmitry-ai/harness/issues/1061
	# @used-by :meth:`T84.t1()`
	# @used-by :meth:`T84.t2()`
	@classmethod
	def _eval(cls, prev_n: int, changed_n: int, *, now_iso: str=_T_OK, warm_used: int=0) -> dict:
		prev_h = {f'scripts/M{i}.py': f'v1-{i}' for i in range(prev_n)}
		cur_h = {f'scripts/M{i}.py': (f'v2-{i}' if i < changed_n else f'v1-{i}') for i in range(prev_n)}
		key = ConvergenceLedger.artifact_key(cls._ISSUE, 'code_diff', target_repo=cls._REPO)
		idx = {'convergence_ledgers': {key: {'active_reviewer_id': 'rev-1', 'last_module_hashes': prev_h, 'last_reviewer_final_step': 12, 'last_verdict_at': cls._T0, 'reviewer_compacted': False, 'state': ConvergenceLedger.CONVERGING, 'warm_rounds_used': warm_used}}}
		return ConvergenceLedger.evaluate_warm_continuation(idx, issue_url=cls._ISSUE, kind='code_diff', target_repo=cls._REPO, module_hashes=cur_h, now_iso=now_iso)
	# 2026-12-27 "Relax small-branch warm delta threshold in ConvergenceLedger": https://github.com/dmitry-ai/harness/issues/1061
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for total, changed in ((1, 1), (2, 1), (2, 2), (3, 2)):
			res = self._eval(total, changed)
			self.assertEqual((True, 'rev-1', None), (res['eligible'], res['active_reviewer_id'], res['reset_reason']), (total, changed))
	# 2026-12-27 "Relax small-branch warm delta threshold in ConvergenceLedger": https://github.com/dmitry-ai/harness/issues/1061
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		for total, changed in ((3, 3), (4, 3), (6, 4)):
			res = self._eval(total, changed)
			self.assertEqual((False, None, 'module_rewrite_exceeded'), (res['eligible'], res['active_reviewer_id'], res['reset_reason']), (total, changed))
		self.assertEqual((False, 'cache_ttl_expired'), (self._eval(3, 1, now_iso=self._T_OLD)['eligible'], self._eval(3, 1, now_iso=self._T_OLD)['reset_reason']))
		self.assertEqual((False, 'max_warm_rounds_reached'), (self._eval(3, 1, warm_used=2)['eligible'], self._eval(3, 1, warm_used=2)['reset_reason']))
if '__main__' == __name__:
	unittest.main()
