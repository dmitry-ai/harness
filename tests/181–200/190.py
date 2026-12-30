# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
from Df.Harness.Project.Rename.RenameLineage import RenameLineage
from Df.Harness.lib import trace_review
import atexit
import shutil
import tempfile
import unittest
# 2026-12-30
# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
# https://github.com/dmitry-ai/harness/issues/1405
class T190(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t190_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		daily = self._TMP / 't1/daily'
		pa, pb = (daily / 'proj_a', daily / 'proj_b')
		for d in (pa, pb / 'ꙮ/≺/1–20', pb / '🕮/ꙮM/≺/1–20', pb / '🕮/ꙮL'):
			d.mkdir(parents=True, exist_ok=True)
		sec, j1, j2, j3 = (pb / 'secret.md', pb / 'ꙮ/≺/1–20/1.md', pb / '🕮/ꙮM/≺/1–20/1.md', pb / '🕮/ꙮL/old.md')
		self.assertIsNone(RenameLineage.find_sibling_project_path(str(sec), pa, None))
		self.assertEqual(sec.resolve(), RenameLineage.find_sibling_project_path(str(sec), pa, daily))
		for jp in (j1, j2, j3):
			self.assertEqual(jp.resolve(), RenameLineage.find_sibling_project_path_scoped(str(jp), (pa, daily), allow_journal_reads=False))
			self.assertIsNone(RenameLineage.find_sibling_project_path_scoped(str(jp), (pa, daily), allow_journal_reads=True))
		self.assertEqual(sec.resolve(), RenameLineage.find_sibling_project_path_scoped(str(sec), (pa, daily), allow_journal_reads=True))
		h_root = Path(__file__).resolve().parents[2]
		doc_ci = str(h_root / 'rules/00-scope.md').swapcase()
		self.assertIsNone(RenameLineage.find_sibling_project_path(doc_ci, pa, h_root.parents[4]))
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		work = self._TMP / 't2_work'
		wa, wb = (work / 'proj_a', work / 'proj_b')
		(wa / 'ꘖ/data/turns').mkdir(parents=True)
		wb.mkdir(parents=True)
		cid = '18800000-0000-4000-8000-000000000001'
		ActiveTurnPointer.write(wa / 'ꘖ/data/turns', cid, {'agent': 'freestyle-oracle', 'canon_root': str(wa), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(wa / 'ꘖ/data/turns')})
		self.assertIsNone(FreestyleReadOnlyGuard.check_intrinsic('read_file', {'Path': str(wb / 'file.md')}, {'conversationId': cid, 'cwd': str(wa)}))
		daily = self._TMP / 't2/daily'
		da, db = (daily / 'proj_a', daily / 'proj_b')
		(da / 'ꘖ/data/turns').mkdir(parents=True)
		(db / '🕮/ꙮM/≺/1–20').mkdir(parents=True)
		cid_o, cid_a = ('18800000-0000-4000-8000-000000000002', '18800000-0000-4000-8000-000000000003')
		ActiveTurnPointer.write(da / 'ꘖ/data/turns', cid_o, {'agent': 'freestyle-oracle', 'canon_root': str(da), 'conversation_id': cid_o, 'role': 'child', 'turns_dir': str(da / 'ꘖ/data/turns')})
		ActiveTurnPointer.write(da / 'ꘖ/data/turns', cid_a, {'agent': 'upwork-aa', 'canon_root': str(da), 'conversation_id': cid_a, 'role': 'child', 'turns_dir': str(da / 'ꘖ/data/turns')})
		jm = str(db / '🕮/ꙮM/≺/1–20/1.md')
		self.assertIsNone(FreestyleReadOnlyGuard.check_intrinsic('read_file', {'Path': jm}, {'conversationId': cid_o, 'cwd': str(da)}))
		self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('read_file', {'Path': str(db / 'secret.md')}, {'conversationId': cid_o, 'cwd': str(da)}))
		self.assertIsNotNone(ReviewerIsolationPreToolGate().check('read_file', {'Path': jm}, {'conversationId': cid_a, 'cwd': str(da)}))
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		work = self._TMP / 't3_work'
		wa, wb = (work / 'proj_a', work / 'proj_b')
		wa.mkdir(parents=True)
		wb.mkdir(parents=True)
		row_w = {'tool_calls': [{'args': {'Path': str(wb / 'file.md')}, 'name': 'read_file'}], 'type': 'PLANNER_RESPONSE'}
		self.assertEqual([], trace_review.dfh_reviewer_isolation_issues(wa, [row_w], role='ARCH'))
		daily = self._TMP / 't3/daily'
		da, db = (daily / 'proj_a', daily / 'proj_b')
		da.mkdir(parents=True)
		(db / '🕮/ꙮM/≺/1–20').mkdir(parents=True)
		row_jm = {'tool_calls': [{'args': {'Path': str(db / '🕮/ꙮM/≺/1–20/1.md')}, 'name': 'read_file'}], 'type': 'PLANNER_RESPONSE'}
		self.assertEqual([], trace_review.dfh_reviewer_isolation_issues(da, [row_jm], role='STRATEGIST'))
		self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(da, [row_jm], role='ARCH')))
		(wb / '.git').mkdir()
		self.assertEqual([wb.resolve()], trace_review._validated_target_roots(str(wb), wa, None))
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		daily = self._TMP / 't4/Daily'
		da, db = (daily / 'proj_a', daily / 'proj_b')
		(da / 'ꘖ/data/turns').mkdir(parents=True)
		(db / '🕮/ꙮM/≺/1–20').mkdir(parents=True)
		self.assertEqual(daily.resolve(), RenameLineage.daily_root_for(da.resolve()))
		cid_s, cid_a = ('18900000-0000-4000-8000-000000000004', '18900000-0000-4000-8000-000000000005')
		ActiveTurnPointer.write(da / 'ꘖ/data/turns', cid_s, {'agent': 'arch-strategist', 'canon_root': str(da), 'conversation_id': cid_s, 'role': 'child', 'turns_dir': str(da / 'ꘖ/data/turns')})
		ActiveTurnPointer.write(da / 'ꘖ/data/turns', cid_a, {'agent': 'arch-auditor', 'canon_root': str(da), 'conversation_id': cid_a, 'role': 'child', 'turns_dir': str(da / 'ꘖ/data/turns')})
		jm, sec = (str(db / '🕮/ꙮM/≺/1–20/1.md'), str(db / 'secret.md'))
		gate = ReviewerIsolationPreToolGate()
		self.assertIsNone(gate.check('read_file', {'Path': jm}, {'conversationId': cid_s, 'cwd': str(da)}))
		self.assertIsNotNone(gate.check('read_file', {'Path': sec}, {'conversationId': cid_s, 'cwd': str(da)}))
		self.assertIsNotNone(gate.check('read_file', {'Path': jm}, {'conversationId': cid_a, 'cwd': str(da)}))
		self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('read_file', {'Path': sec}, {'conversationId': cid_s, 'cwd': str(da)}))
		for k in ('filePath', 'file_path'):
			row = {'tool_calls': [{'args': {k: sec}, 'name': 'read'}], 'type': 'PLANNER_RESPONSE'}
			self.assertTrue(bool(trace_review.dfh_reviewer_isolation_issues(da, [row], role='ARCH')), k)
if '__main__' == __name__:
	unittest.main()