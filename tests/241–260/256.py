# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
# 2027-01-02
# "Resolve V3 arch-reviews index path in ActivePivotIndexReader (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1675
from Df.Harness.Gate.ActivePivotIndexReader import ActivePivotIndexReader
# 2027-01-02
# "Recognize V3 scratch and turns paths in AnalyticalToolCallSpecification (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1673
from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
# 2027-01-02
# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
# https://github.com/dmitry-ai/harness/issues/1711
from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
# 2027-01-02
# "Discover V3 active-turns pointers in ReviewerIsolationPreToolGate (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1676
from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
# 2027-01-02
# "Resolve V3 Harness turns directory in SelfRepairContextSpecification (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1674
from Df.Harness.Gate.SelfRepairContextSpecification import SelfRepairContextSpecification
# 2027-01-02
# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
# https://github.com/dmitry-ai/harness/issues/1711
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
# 2027-01-02
# "Guard V3 worktrees under ꘖ/♺/worktrees in WorktreeCommandGuard (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1670
from Df.Harness.Git.WorktreeCommandGuard import WorktreeCommandGuard
# 2027-01-02
# "Protect V3 tracked containers in WorktreeExcludeManager (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1671
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
# 2027-01-02
# "Resolve V3 turns and worktree paths in CrossRepoReceiptLocator (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1672
from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
from types import SimpleNamespace
from unittest import mock
import json
import tempfile
import unittest
# 2027-01-02
# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
# https://github.com/dmitry-ai/harness/issues/1669
class T256(unittest.TestCase):
	# 2027-01-02
	# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1669
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			wt = v3 / 'ꘖ/♺/worktrees/task-1'
			wt.mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			self.assertEqual(v3, RepoOwnerResolver.resolve_repo_owner(wt))
			self.assertEqual(v3 / 'ꘖ/Ⰿ/♕/arch-reviews', RepoOwnerResolver.arch_dir(v3))
			idx = v3 / 'ꘖ/Ⰿ/♕/arch-reviews/index.json'
			self.assertIn(idx, RepoOwnerResolver.index_paths_for_root(v3))
			self.assertEqual(v3, RepoOwnerResolver.root_from_index_path(idx))
			leg = Path(tmp).resolve() / 'leg'
			(leg / 'ꘖ/data').mkdir(parents=True)
			self.assertEqual(leg / 'ꘖ/data/arch-reviews', RepoOwnerResolver.arch_dir(leg))
			self.assertEqual(leg, RepoOwnerResolver.root_from_index_path(leg / 'ꘖ/data/arch-reviews/index.json'))
	# 2027-01-02
	# "Guard V3 worktrees under ꘖ/♺/worktrees in WorktreeCommandGuard (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1670
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		self.assertTrue(WorktreeCommandGuard('rm -rf "C:/work/proj/ꘖ/♺/worktrees/task-1"').check(mode='delete'))
		self.assertTrue(WorktreeCommandGuard('rm -rf "C:/work/proj/ꘖ/data/worktrees/task-1"').check(mode='delete'))
		self.assertEqual([], WorktreeCommandGuard('rm -rf "C:/work/proj/ꘖ/♺/scratch/tmp.md"').check(mode='delete'))
	# 2027-01-02
	# "Protect V3 tracked containers in WorktreeExcludeManager (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1671
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			git_d = root / '.git'
			(git_d / 'info').mkdir(parents=True)
			fake_run = lambda cmd, **kw: SimpleNamespace(returncode=0 if 'rev-parse' in cmd else (1 if 'check-ignore' in cmd else 0), stdout=f'{root}\n{git_d}\n' if 'rev-parse' in cmd else '')
			with mock.patch('Df.Harness.Git.WorktreeExcludeManager.subprocess.run', side_effect=fake_run):
				for rel in ('ꘖ/Ⰿ', 'ꘖ/Ⰿ/♕'):
					with self.assertRaises(ValueError):
						WorktreeExcludeManager(root / rel).ensure()
				res = WorktreeExcludeManager(root / 'ꘖ/♺/worktrees').ensure()
				self.assertTrue(res['excluded'])
				self.assertEqual('/ꘖ/♺/worktrees/', res['pattern'])
	# 2027-01-02
	# "Resolve V3 turns and worktree paths in CrossRepoReceiptLocator (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1672
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3, leg = (Path(tmp).resolve() / 'v3', Path(tmp).resolve() / 'leg')
			td_v3, wt_v3, td_leg = (v3 / 'ꘖ/Ⰿ/♕/turns', v3 / 'ꘖ/♺/worktrees/task-1/sub', leg / 'ꘖ/data/turns')
			for d in (td_v3, wt_v3, td_leg):
				d.mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			with mock.patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', side_effect=lambda p=None, explicit_turns_dir=None, env=None: Path(explicit_turns_dir).resolve() if None is not explicit_turns_dir else None):
				self.assertEqual((td_leg, td_v3), CrossRepoReceiptLocator.resolve_turns_dirs(td_leg, [wt_v3], env={}))
			with mock.patch('Df.Harness.lib.path_resolve.dfh_var_value', return_value=str(v3)), mock.patch('Df.Harness.Receipt.CrossRepoReceiptLocator.Path.parents', new_callable=mock.PropertyMock, return_value=()):
				self.assertIn(td_v3, CrossRepoReceiptLocator.collect_target_paths(None, [{'repo': 'dmitry-ai/harness'}]))
	# 2027-01-02
	# "Recognize V3 scratch and turns paths in AnalyticalToolCallSpecification (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1673
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			(v3 / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True)
			(v3 / 'ꘖ/♺/scratch').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			self.assertTrue(AnalyticalToolCallSpecification.is_scratch_or_temp_path(v3 / 'ꘖ/♺/scratch/a.md', v3))
			self.assertFalse(AnalyticalToolCallSpecification.is_scratch_or_temp_path(v3 / 'ꘖ/data/scratch/a.md', v3))
			leg = Path(tmp).resolve() / 'leg'
			(leg / 'ꘖ/data/scratch').mkdir(parents=True)
			self.assertTrue(AnalyticalToolCallSpecification.is_scratch_or_temp_path(leg / 'ꘖ/data/scratch/a.md', leg))
	# 2027-01-02
	# "Resolve V3 Harness turns directory in SelfRepairContextSpecification (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1674
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			td = v3 / 'ꘖ/Ⰿ/♕/turns'
			td.mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			with mock.patch('Df.Harness.Gate.SelfRepairContextSpecification.Path.parents', new_callable=mock.PropertyMock, return_value=()), mock.patch('Df.Harness.lib.path_resolve.dfh_var_value', return_value=str(v3)):
				self.assertEqual(td, SelfRepairContextSpecification.harness_turns_dir())
	# 2027-01-02
	# "Resolve V3 arch-reviews index path in ActivePivotIndexReader (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1675
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			h_rt, other = (Path(tmp).resolve() / 'h', Path(tmp).resolve() / 'other/ꘖ/data/turns')
			idx_p = h_rt / 'ꘖ/Ⰿ/♕/arch-reviews/index.json'
			idx_p.parent.mkdir(parents=True)
			other.mkdir(parents=True)
			(h_rt / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			idx_p.write_text('{"convergence_ledgers":{"k":{"active_pivot_id":"p1","pivot_recorded_at":"2027-01-02T00:00:00Z","state":"PIVOT_BUILDER_REQUIRED"}},"packages":{"sha1":{"parent_id":"cid-7"}},"pivots":{"p1":{"package_sha256":"sha1"}}}', encoding='utf-8')
			with mock.patch.object(ActivePivotIndexReader, 'harness_root', return_value=h_rt):
				self.assertEqual('2027-01-02T00:00:00Z', ActivePivotIndexReader.find_active_pivot(other, 'cid-7'))
	# 2027-01-02
	# "Discover V3 active-turns pointers in ReviewerIsolationPreToolGate (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1676
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			ptr = v3 / 'ꘖ/♺/active-turns/rev-8.json'
			ptr.parent.mkdir(parents=True)
			ptr.write_text('{"agent":"arch-auditor","conversation_id":"rev-8","role":"arch-auditor"}', encoding='utf-8')
			hit = ReviewerIsolationPreToolGate().check('write_file', {'Path': str(v3 / 'x.py')}, {'conversationId': 'rev-8', 'cwd': str(v3)})
			self.assertIn('REVIEWER-ISOLATION-GATE', str(hit or ''))
	# 2027-01-02
	# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
	# https://github.com/dmitry-ai/harness/issues/1711
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'v3_rot'
			tdir, m_repo = (root / 'ꘖ/Ⰿ/♕/turns', root / 'code_repo')
			tdir.mkdir(parents=True)
			(m_repo / '.git/logs').mkdir(parents=True)
			cid, tk = ('20202020-1711-4202-8202-000000000020', 'tk_v3_rot')
			wt_ok, wt_later = (root / 'ꘖ/♺/worktrees/w_v3_ok', root / 'ꘖ/♺/worktrees/w_v3_later')
			(m_repo / '.git/logs/HEAD').write_text(f"{'1' * 40} {'2' * 40} Dev <d@e> 1798414325 +0300\tmerge task/w_v3_ok: Fast-forward\n", encoding='utf-8')
			UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': {'file:ok': {'denied_at': '2026-12-27T19:11:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'reason': 'x', 'repo_root': wt_ok.as_posix(), 'resolved': False, 'target_display': wt_ok.name, 'target_key': 'file:ok', 'tool_name': 'edit_file'}}, 'turn_key': tk}), encoding='utf-8')
			(tdir / 'execution-receipts.jsonl').write_text(json.dumps({'branch': 'task/w_v3_later', 'conversation_id': cid, 'kind': 'worktree_land', 'main_repo': m_repo.as_posix(), 'ok': True, 'ts': '2026-12-28T05:00:00+00:00', 'worktree_path': wt_later.as_posix()}) + '\n', encoding='utf-8')
			with mock.patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.resolve_turns_dir', return_value=tdir):
				self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, tk, conversation_id=cid))
				self.assertIn(wt_later.resolve().as_posix().lower(), LandedRepoResolutionSpecification.resolve_landed_times([tdir], cid, lambda p: Path(p).resolve().as_posix().lower()))
	# 2027-01-02
	# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
	# https://github.com/dmitry-ai/harness/issues/1712
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		errs = WorktreeCommandGuard('rm -rf ꘖ/♺/worktrees/w1').check(mode='delete')
		self.assertEqual(1, len(errs))
		self.assertIn('ꘖ/♺/worktrees/', errs[0])
		self.assertNotIn('ꘖ/data/worktrees/', errs[0])