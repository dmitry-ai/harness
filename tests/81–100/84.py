# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.WarmContinuationEvaluator import WarmContinuationEvaluator
import json
import sqlite3
import tempfile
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
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		key = ConvergenceLedger.artifact_key(self._ISSUE, 'code_diff', target_repo=self._REPO)
		entry: dict = {'state': ConvergenceLedger.CONVERGING}
		idx: dict = {'convergence_ledgers': {key: entry}, 'reviews': [{'review_id': 'rev-1:a', 'reviewer_compacted': False, 'reviewer_final_step': 22, 'reviewer_id': 'rev-1'}]}
		WarmContinuationEvaluator.apply_warm_state(entry, idx, 'rev-1:a', self._T0)
		self.assertEqual(('rev-1', 0, 22), (entry['active_reviewer_id'], entry['warm_rounds_used'], entry['last_reviewer_final_step']))
		self.assertEqual(22, ConvergenceLedger.round_start_step_for_reviewer(idx, issue_url=self._ISSUE, kind='code_diff', target_repo=self._REPO, reviewer_id='rev-1'))
		self.assertTrue(ConvergenceLedger.clear_active_reviewer(idx, reviewer_id='rev-1', artifact_key=key))
		self.assertIsNone(ConvergenceLedger.round_start_step_for_reviewer(idx, issue_url=self._ISSUE, kind='code_diff', target_repo=self._REPO, reviewer_id='rev-1'))
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			db_p = root / 'oc.sqlite'
			with closing(sqlite3.connect(db_p)) as conn:
				conn.execute('CREATE TABLE session_message (session_id TEXT, seq INTEGER, type TEXT)')
				conn.execute("INSERT INTO session_message VALUES ('rev-1', 5, 'compaction')")
				conn.commit()
			self.assertTrue(WarmContinuationEvaluator.detect_proof_compaction({'final_step': 10, 'native_log': str(db_p), 'reviewer_id': 'rev-1', 'surface': 'opencode-ui'}))
			self.assertFalse(WarmContinuationEvaluator.detect_proof_compaction({'final_step': 3, 'native_log': str(db_p), 'reviewer_id': 'rev-1', 'surface': 'opencode-ui'}))
			jl_p = root / 'rev.jsonl'
			jl_p.write_text(json.dumps({'payload': {'type': 'context_compacted'}, 'type': 'event_msg'}) + '\n', encoding='utf-8')
			self.assertTrue(ConvergenceLedger.detect_proof_compaction({'native_log': str(jl_p)}))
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
if '__main__' == __name__:
	unittest.main()
