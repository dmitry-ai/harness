# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/806'
_OTHER = 'https://github.com/dmitry-ai/harness/issues/807'
_PARENT = '37a8a8ab-d952-4980-a171-b9d6b9d4e483'
_FOREIGN = '99999999-9999-4999-8999-999999999999'
class ArchSameIssueWorktreeSupersessionTests(unittest.TestCase):
	# @used-by :meth:`ArchSameIssueWorktreeSupersessionTests.test_01_deleted_worktree_code_diff_findings_superseded_by_later_same_issue_approval()`
	# @used-by :meth:`ArchSameIssueWorktreeSupersessionTests.test_02_live_worktree_earlier_approval_foreign_owner_and_other_issue_stay_blocking()`
	# @used-by :meth:`ArchSameIssueWorktreeSupersessionTests.test_03_fail_closed_missing_meta_legacy_owners_traversal_and_linked_worktree()`
	@staticmethod
	def __finding(wt_repo: str, target: str, *, recorded_at: str | None='2026-12-22T01:00:00+00:00', issue: str=_ISSUE, parent_id: str | None=_PARENT) -> dict:
		rec: dict = {'id': 'F-6', 'status': 'open', 'severity': 'significant', 'subject_kind': 'code_diff', 'target': target, 'issue_url': issue, 'target_repo': wt_repo, 'description': 'Old worktree finding.'}
		if None is not parent_id:
			rec['parent_id'] = parent_id
		if None is not recorded_at:
			rec['recorded_at'] = recorded_at
		return rec
	# @used-by :mod:`unittest`
	def test_01_deleted_worktree_code_diff_findings_superseded_by_later_same_issue_approval(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt_old = (base / '\ua616/data/worktrees/wt-3-1-compact-sha256').as_posix()
			wt_new = (base / '\ua616/data/worktrees/wt-3-1-v2').as_posix()
			f_mod = self.__finding(wt_old, 'scripts/Df/Harness/Completion/CompactionHashVerifier.py')
			f_rev = self.__finding(wt_old, 'scripts/Df/Harness/Gate/BulkSourceReadGate.py')
			idx = {'open_findings': [f_mod, f_rev], 'approved_subjects': {'abc123': {'kind': 'code_diff', 'issue_url': _ISSUE, 'parent_id': _PARENT, 'target_repo': wt_new, 'recorded_at': '2026-12-22T02:00:00+00:00', 'unified_design': True}}}
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx, f_mod))
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx, f_rev))
			self.assertEqual([], Enforcement.blocking_findings(idx, conversation_id=_PARENT))
			self.assertFalse(DesignProxyEvaluator._DesignProxyEvaluator__has_blocking_issue_finding(idx, _ISSUE))
			ReviewIndexRepository.locked_update(base, lambda d: (d.update(idx), True))
			status = ReviewStore.inspect_status(base, parent_id=_PARENT)
			self.assertTrue(status['valid'])
			self.assertEqual([], status['blocking_findings'])
			pkg = {'subject_kind': 'code_diff', 'issue_url': _ISSUE, 'target_repo': wt_new, 'subject_sha256': 'abc123'}
			self.assertTrue(FindingScopeSpecification.is_superseded_by_approval(f_rev, pkg, _PARENT, {'scripts/Df/Harness/Completion/CompactionHashVerifier.py'}, {}, roots=(base,)))
	# @used-by :mod:`unittest`
	def test_02_live_worktree_earlier_approval_foreign_owner_and_other_issue_stay_blocking(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt_live = base / '\ua616/data/worktrees/wt-live'
			wt_live.mkdir(parents=True)
			wt_dead = (base / '\ua616/data/worktrees/wt-dead').as_posix()
			wt_new = (base / '\ua616/data/worktrees/wt-new').as_posix()
			f_live = self.__finding(wt_live.as_posix(), 'scripts/a.py')
			f_dead = self.__finding(wt_dead, 'scripts/a.py', recorded_at='2026-12-22T03:00:00+00:00')
			f_main = self.__finding((base / 'main_repo').as_posix(), 'scripts/a.py')
			idx_live = {'open_findings': [f_live], 'approved_subjects': {'s1': {'kind': 'code_diff', 'issue_url': _ISSUE, 'parent_id': _PARENT, 'target_repo': wt_new, 'recorded_at': '2026-12-22T04:00:00+00:00'}}}
			self.assertEqual(1, len(Enforcement.blocking_findings(idx_live, conversation_id=_PARENT)))
			idx_early = {'open_findings': [f_dead], 'approved_subjects': {'s2': {'kind': 'code_diff', 'issue_url': _ISSUE, 'parent_id': _PARENT, 'target_repo': wt_new, 'recorded_at': '2026-12-22T02:00:00+00:00'}}}
			self.assertEqual(1, len(Enforcement.blocking_findings(idx_early, conversation_id=_PARENT)))
			idx_foreign = {'open_findings': [f_dead], 'approved_subjects': {'s3': {'kind': 'code_diff', 'issue_url': _ISSUE, 'parent_id': _FOREIGN, 'target_repo': wt_new, 'recorded_at': '2026-12-22T04:00:00+00:00'}}}
			self.assertEqual(1, len(Enforcement.blocking_findings(idx_foreign, conversation_id=_PARENT)))
			idx_other = {'open_findings': [f_dead], 'approved_subjects': {'s4': {'kind': 'code_diff', 'issue_url': _OTHER, 'parent_id': _PARENT, 'target_repo': wt_new, 'recorded_at': '2026-12-22T04:00:00+00:00'}}}
			self.assertEqual(1, len(Enforcement.blocking_findings(idx_other, conversation_id=_PARENT)))
			idx_main = {'open_findings': [f_main], 'approved_subjects': {'s5': {'kind': 'code_diff', 'issue_url': _ISSUE, 'parent_id': _PARENT, 'target_repo': wt_new, 'recorded_at': '2026-12-22T04:00:00+00:00'}}}
			self.assertEqual(1, len(Enforcement.blocking_findings(idx_main, conversation_id=_PARENT)))
	# @used-by :mod:`unittest`
	def test_03_fail_closed_missing_meta_legacy_owners_traversal_and_linked_worktree(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			wt_old = (base / '\ua616/data/worktrees/wt-old').as_posix()
			wt_new = (base / '\ua616/data/worktrees/wt-new').as_posix()
			f_no_owner = self.__finding(wt_old, 'scripts/a.py', parent_id=None)
			f_no_ts = self.__finding(wt_old, 'scripts/a.py', recorded_at=None)
			idx_base = {'approved_subjects': {'s1': {'kind': 'code_diff', 'issue_url': _ISSUE, 'parent_id': _PARENT, 'target_repo': wt_new, 'recorded_at': '2026-12-22T04:00:00+00:00'}}}
			self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, f_no_owner))
			self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, f_no_ts))
			f_leg = self.__finding(wt_old, 'scripts/a.py')
			idx_leg = {'reviews': [{'review_id': 'rev-1', 'parent_id': _PARENT}], 'approved_subjects': {'s2': {'kind': 'code_diff', 'issue_url': _ISSUE, 'review_id': 'rev-1', 'target_repo': wt_new, 'recorded_at': '2026-12-22T04:00:00+00:00'}}}
			self.assertTrue(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_leg, f_leg))
			f_trav = self.__finding(f'{base.as_posix()}/\ua616/data/worktrees/wt-x/../../../escaped', 'scripts/a.py')
			self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, f_trav))
			with patch('Df.Harness.Arch.SiblingSupersessionSpecification.os.path.lexists', return_value=True):
				self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, f_leg))
			with patch('Df.Harness.Arch.SiblingSupersessionSpecification.dfh_is_linked', return_value=True):
				self.assertFalse(SiblingSupersessionSpecification.is_superseded_by_same_issue_approval(idx_base, f_leg))
if '__main__' == __name__:
	unittest.main()