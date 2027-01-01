# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
from Df.Harness.Arch.SingleClassModuleSpecification import SingleClassModuleSpecification
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Arch.WorktreePivotResetter import WorktreePivotResetter
# 2026-12-31
# "Eliminate cold StagedGates import latency in T31": https://github.com/dmitry-ai/harness/issues/1597
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
from Df.Harness.lib.code_size_ops import dfh_build_ast_module_manifest
# 2027-01-01
# "Pre-warm lazy GIT_STAGED_ASPECT_IDS modules in PrePrepareStaticGate tests":
# https://github.com/dmitry-ai/harness/issues/1624
import importlib
import tempfile
import unittest
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
class T31(unittest.TestCase):
	# 2026-12-31
	# "Eliminate cold StagedGates import latency in T31": https://github.com/dmitry-ai/harness/issues/1597
	# 2027-01-01
	# "Pre-warm lazy GIT_STAGED_ASPECT_IDS modules in PrePrepareStaticGate tests":
	# https://github.com/dmitry-ai/harness/issues/1624
	_WARM = (StagedGates, *(importlib.import_module(s.module_path) for s in AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS).all_specs() if s.module_path))
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		base_big = self._large_py(90)
		edited_big = base_big + 'def fn_new(x: int) -> int:\n\ty = x + 1\n\treturn y\n'
		comment_only = '# extra comment\n' + base_big
		deleted = self._large_py(85)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for name, text in (('a.py', edited_big), ('b.py', comment_only), ('c.py', deleted), ('d.py', 'x = 1\ny = 2\n')):
				(root / name).write_text(text, encoding='utf-8')
			man = dfh_build_ast_module_manifest(root, ['a.py', 'b.py', 'c.py', 'd.py'], base_texts={'a.py': base_big, 'b.py': base_big, 'c.py': base_big, 'd.py': None})
			self.assertEqual((270, 3), (man['a.py']['base_file_sloc'], man['a.py']['diff_sloc']))
			self.assertEqual((270, 0), (man['b.py']['base_file_sloc'], man['b.py']['diff_sloc']))
			self.assertEqual((270, 0), (man['c.py']['base_file_sloc'], man['c.py']['diff_sloc']))
			self.assertEqual((0, 2), (man['d.py']['base_file_sloc'], man['d.py']['diff_sloc']))
			plain = dfh_build_ast_module_manifest(root, ['a.py'])
			self.assertNotIn('diff_sloc', plain['a.py'])
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'scripts').mkdir()
			(root / 'scripts/m.py').write_text('x = 1\ny = 2\nz = 3\n', encoding='utf-8')
			no_git = PrePrepareStaticGate.check('code_diff', repo=root, target_rels=['scripts/m.py'])
			self.assertNotIn('diff_sloc', no_git['ast_manifest']['scripts/m.py'])
			(root / '.git').mkdir()
			blobs = {'main:scripts/m.py': 'x = 1\ny = 2\n'}
			with patch.object(TddEnforcement, 'git_head_text', return_value='x = 1\ny = 2\n'), patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__git_lines', side_effect=[['aaa'], ['bbb'], ['main']]), patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs) as m_batch:
				chk = PrePrepareStaticGate.check('code_diff', repo=root, target_rels=['scripts/m.py'])
			self.assertEqual(1, m_batch.call_count)
			self.assertEqual((2, 1), (chk['ast_manifest']['scripts/m.py']['base_file_sloc'], chk['ast_manifest']['scripts/m.py']['diff_sloc']))
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with_diff = {'a.py': {'diff_sloc': 12, 'file_sloc': 290}, 'b.py': {'diff_sloc': 0, 'file_sloc': 280}}
		legacy = {'a.py': {'file_sloc': 290}, 'b.py': {'file_sloc': 280}}
		self.assertEqual(12, PivotDivergenceSpecification.diff_executable_sloc(with_diff))
		self.assertEqual(570, PivotDivergenceSpecification.diff_executable_sloc(legacy))
		self.assertEqual(0, PivotDivergenceSpecification.diff_executable_sloc(None))
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		entry: dict = {'pivot_count': 0, 'rounds_since_pivot': 0}
		pkg_r1 = {'ast_manifest': {'a.py': {'diff_sloc': 120, 'file_sloc': 1354}}, 'target_repo': 'C:/wt'}
		pkg_r2 = {'ast_manifest': {'a.py': {'diff_sloc': 120, 'file_sloc': 1354}, 'b.py': {'diff_sloc': 15, 'file_sloc': 350}, 'c.py': {'diff_sloc': 15, 'file_sloc': 353}}, 'target_repo': 'C:/wt'}
		pkg_r3 = {'ast_manifest': {'a.py': {'diff_sloc': 121, 'file_sloc': 1355}, 'b.py': {'diff_sloc': 15, 'file_sloc': 350}, 'c.py': {'diff_sloc': 15, 'file_sloc': 353}}, 'target_repo': 'C:/wt'}
		meta = {'all_sigs': ['s1'], 'regression_set': [], 'repeat_streak': 0, 'thrash_reasons': []}
		with patch.object(WorktreeAuditPolicy, 'is_linked_worktree', return_value=True):
			self.assertIsNone(PivotDivergenceSpecification.apply_needs_changes_divergence(entry, pkg_r1, meta, self._findings(6), ()))
			self.assertIsNone(PivotDivergenceSpecification.apply_needs_changes_divergence(entry, pkg_r2, meta, self._findings(2), ('s0',)))
			self.assertIsNone(PivotDivergenceSpecification.apply_needs_changes_divergence(entry, pkg_r3, meta, self._findings(1), ('s1',)))
		self.assertEqual(('diff', 120, [6, 2, 1]), (entry['pivot_base_sloc_kind'], entry['pivot_base_sloc'], entry['blocking_counts_history']))
		strict_ok = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=0, repeat_streak=0, active_sigs=['s1'], prev_sigs=['s0'], regression_set=[], thrash_reasons=[], blocking_counts=[6, 2, 1], total_sloc=2057, metric_sloc=260, pivot_base_sloc=120)
		self.assertFalse(strict_ok['diverged'])
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		stalled = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=0, repeat_streak=0, active_sigs=['s1'], prev_sigs=['s0'], regression_set=[], thrash_reasons=[], blocking_counts=[3, 2, 2], total_sloc=600, metric_sloc=240, pivot_base_sloc=120)
		self.assertIn('r3_cegis_sloc_inflation', stalled['reasons'])
		regressed = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=0, repeat_streak=0, active_sigs=['s1'], prev_sigs=['s0'], regression_set=['F-1'], thrash_reasons=[], blocking_counts=[6, 3, 1], total_sloc=600, metric_sloc=240, pivot_base_sloc=120)
		self.assertIn('r3_cegis_sloc_inflation', regressed['reasons'])
		post_cap = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=1, repeat_streak=0, active_sigs=['s1'], prev_sigs=['s0'], regression_set=[], thrash_reasons=[], blocking_counts=[6, 3, 1], total_sloc=900, metric_sloc=50, pivot_base_sloc=40, pivot_target_sloc_cap=800)
		self.assertIn('r3_cegis_sloc_inflation', post_cap['reasons'])
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt = root / 'wt'
			(wt / 'scripts').mkdir(parents=True)
			untracked = wt / 'scripts/new_mod.py'
			untracked.write_text('x = 1\n', encoding='utf-8')
			order: list[str] = []
			fg = lambda p, *a, **kw: self._fake_reset_git(order, p, *a, **kw)
			with patch.object(WorktreeAuditPolicy, 'is_linked_worktree', return_value=True), patch.object(WorktreePivotResetter, '_WorktreePivotResetter__git_run', side_effect=fg), patch.object(WorktreePivotResetter, '_WorktreePivotResetter__clear_worktree_tracker'):
				res = WorktreePivotResetter.reset_worktree(root, wt, base_commit_sha='a' * 40, pivot_id='p975')
			patch_f = root / res['archive_patch']
			self.assertTrue(patch_f.is_file() and (not untracked.exists()))
			body = patch_f.read_text(encoding='utf-8')
			self.assertTrue('+z = 2' in body and '+x = 1' in body and order.index('diff') < order.index('reset'))
			order.clear()
			with patch.object(WorktreeAuditPolicy, 'is_linked_worktree', return_value=True), patch.object(WorktreePivotResetter, '_WorktreePivotResetter__git_run', side_effect=fg), patch('Df.Harness.Arch.WorktreePivotResetter.write_immutable_bytes', side_effect=ValueError('boom')):
				with self.assertRaises(ValueError):
					WorktreePivotResetter.reset_worktree(root, wt, base_commit_sha='a' * 40, pivot_id='p975-fail')
			self.assertNotIn('reset', order)
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'scripts').mkdir()
			(root / 'scripts/m.py').write_text('x = 1\ny = 2\n', encoding='utf-8')
			(root / '.git/refs/heads').mkdir(parents=True)
			(root / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
			(root / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
			with patch.object(TddEnforcement, 'git_head_text', return_value='x = 1\n'), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'HEAD:scripts/m.py': 'x = 1\n'}) as m_b, patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__git_lines', side_effect=AssertionError('rev-parse called')):
				des = PrePrepareStaticGate.check('design', repo=root, target_rels=['scripts/m.py'], spec_validation={'issues': [], 'participants': ['scripts/m.py'], 'patterns': ['Pipes and Filters'], 'specs': [], 'valid': True})
				self.assertEqual((0, False), (m_b.call_count, 'diff_sloc' in des['ast_manifest']['scripts/m.py']))
			with patch.object(TddEnforcement, 'git_head_text', return_value='x = 1\n'), patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__collect_git_candidates', return_value=(['scripts/m.py'], 'HEAD')), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'HEAD:scripts/m.py': 'x = 1\n'}) as m_pa:
				art = PrePrepareStaticGate.prepare_artifacts('code_diff', spec_text=None, response_text=None, repo=root, modules={'scripts/m.py': {'sha256': '0'}}, strict_code_diff_files=True)
			self.assertEqual((1, 1), (m_pa.call_count, art['ast_manifest']['scripts/m.py']['diff_sloc']))
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		meta = {'all_sigs': ['s1'], 'regression_set': [], 'repeat_streak': 0, 'thrash_reasons': []}
		with patch.object(WorktreeAuditPolicy, 'is_linked_worktree', return_value=True):
			e1: dict = {'pivot_count': 0, 'rounds_since_pivot': 0}
			for ds in (0, 0):
				self.assertIsNone(PivotDivergenceSpecification.apply_needs_changes_divergence(e1, {'ast_manifest': {'a.py': {'diff_sloc': ds, 'file_sloc': 100}}, 'target_repo': 'C:/wt'}, meta, self._findings(1), ()))
			div1 = PivotDivergenceSpecification.apply_needs_changes_divergence(e1, {'ast_manifest': {'a.py': {'diff_sloc': 250, 'file_sloc': 350}}, 'target_repo': 'C:/wt'}, meta, self._findings(1), ())
			self.assertTrue(None is not div1 and 'r3_cegis_sloc_inflation' in div1['reasons'] and 'r3_non_decreasing_blockers_with_stall' in div1['reasons'])
			e2: dict = {'pivot_count': 0, 'rounds_since_pivot': 0}
			for ds, blk in ((0, 2), (100, 1)):
				self.assertIsNone(PivotDivergenceSpecification.apply_needs_changes_divergence(e2, {'ast_manifest': {'a.py': {'diff_sloc': ds, 'file_sloc': 100 + ds}}, 'target_repo': 'C:/wt'}, meta, self._findings(blk), ()))
			div2 = PivotDivergenceSpecification.apply_needs_changes_divergence(e2, {'ast_manifest': {'a.py': {'diff_sloc': 140, 'file_sloc': 240}}, 'target_repo': 'C:/wt'}, meta, self._findings(1), ())
			self.assertTrue(None is not div2 and 0 == e2['pivot_base_sloc'] and 'r3_cegis_sloc_inflation' in div2['reasons'])
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		rel = 'scripts/Df/Harness/Runtime/Bag.py'
		bag = "class Bag:\n\tBLOB = 'import os\\nprint(1)\\n'\n"
		self.assertTrue(any(('METHODLESS_CLASS_VIOLATION' in e for e in SingleClassModuleSpecification.evaluate_source(bag, rel_path=rel)[0])))
		self.assertEqual(([], False), SingleClassModuleSpecification.evaluate_source(bag, rel_path=rel, baseline_source=bag))
		self.assertTrue(any(('SINGLE_CLASS_MODULE_VIOLATION' in e for e in SingleClassModuleSpecification.evaluate_source('class Wrong:\n\tdef run(self):\n\t\treturn 1\n', rel_path=rel)[0])))
		allowed = (
			('scripts/Df/Harness/Runtime/Kind.py', 'from enum import Enum\nclass Kind(Enum):\n\tA = 1\n'),
			('scripts/Df/Harness/Runtime/Port.py', 'from typing import Protocol\nclass Port(Protocol):\n\tx: int\n'),
			('scripts/Df/Harness/Runtime/Row.py', 'from typing import TypedDict\nclass Row(TypedDict):\n\tx: int\n'),
			('scripts/Df/Harness/Runtime/BoomError.py', 'class BoomError(Exception):\n\tpass\n'),
			('scripts/Df/Harness/Runtime/Box.py', 'from dataclasses import dataclass\n@dataclass(frozen=True)\nclass Box:\n\tx: int\n'),
			('scripts/Df/Harness/Arch/DemoContract.py', "class DemoContract:\n\tFIELDS = ('a', 'b')\n\tKEYS = frozenset({'x'})\n\tMAP = {'f': list(FIELDS)}\n"),
		)
		for p, src in allowed:
			self.assertEqual(([], False), SingleClassModuleSpecification.evaluate_source(src, rel_path=p), p)
		bad_contract = "class BadContract:\n\tCODE = 'import os\\nprint(1)\\n'\n"
		self.assertTrue(any(('METHODLESS_CLASS_VIOLATION' in e for e in SingleClassModuleSpecification.evaluate_source(bad_contract, rel_path='scripts/Df/Harness/Arch/BadContract.py')[0])))
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bag_rel, blob_rel = ('scripts/Df/Harness/Runtime/Bag.py', 'scripts/Df/Harness/Runtime/Runner.py')
			bag_src = "class Bag:\n\tX = 'a'\n"
			blob_src = "import subprocess, sys\nclass Runner:\n\tdef run(self):\n\t\tsubprocess.run([sys.executable, '-c', 'import os\\nprint(1)\\n'])\n"
			for rel, src in ((bag_rel, bag_src), (blob_rel, blob_src)):
				fp = root / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(src, encoding='utf-8')
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				chk = PrePrepareStaticGate.check('code_diff', repo=root, target_rels=[bag_rel, blob_rel])
			self.assertTrue(any(('METHODLESS_CLASS_VIOLATION' in v for v in chk['violations'])) and any(('InlinePythonBlobSpecification' in v for v in chk['violations'])))
			rat = PrePrepareStaticGate.check('code_diff', repo=root, target_rels=[bag_rel, blob_rel], base_texts={bag_rel: bag_src, blob_rel: blob_src})
			self.assertEqual([], rat['violations'])
			waive = TurnAspectPolicy(grants={'gate.arch_audit': frozenset({'code_file'})}, policy_sha256='w1')
			self.assertTrue(GateEnforcementPolicy.allows_staged_gate('arch_audit', waive, surface='code_file'))
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=waive):
				ok_w = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=[bag_rel, blob_rel])
			self.assertEqual([], ok_w['violations'])
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bag_rel, blob_rel = ('scripts/Df/Harness/Runtime/Bag.py', 'scripts/Df/Harness/Runtime/Runner.py')
			bag_src = "class Bag:\n\tX = 'a'\n"
			blob_src = "import subprocess, sys\nclass Runner:\n\tdef run(self):\n\t\tsubprocess.run([sys.executable, '-c', 'import os\\nprint(1)\\n'])\n"
			for rel, src in ((bag_rel, bag_src), (blob_rel, blob_src)):
				fp = root / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(src, encoding='utf-8')
			for aid in ('gate.command_regex_ban', 'staged.ast_guards'):
				pol = TurnAspectPolicy(grants={aid: frozenset({'code_file'})}, policy_sha256='w2')
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=pol):
					res = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=[bag_rel, blob_rel])
				self.assertTrue(any(('METHODLESS_CLASS_VIOLATION' in v for v in res['violations'])) and (not any(('InlinePythonBlobSpecification' in v for v in res['violations']))), aid)
	# 2026-12-29
	# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
	# https://github.com/dmitry-ai/harness/issues/1214
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		ok = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=1, repeat_streak=2, active_sigs=['s1'], prev_sigs=['s1'], regression_set=[], thrash_reasons=[], blocking_counts=[8, 5, 3], total_sloc=850, metric_sloc=420, pivot_base_sloc=350, pivot_target_sloc_cap=860)
		self.assertFalse(ok['diverged'])
		self.assertIn('r3_repeat_streak', PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=1, repeat_streak=2, active_sigs=['s1'], prev_sigs=['s1'], regression_set=[], thrash_reasons=[], blocking_counts=[5, 3, 3], total_sloc=850, metric_sloc=420, pivot_base_sloc=350, pivot_target_sloc_cap=860)['reasons'])
		self.assertIn('r3_repeat_streak', PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=1, repeat_streak=2, active_sigs=['s1'], prev_sigs=['s1'], regression_set=['F-1'], thrash_reasons=[], blocking_counts=[8, 5, 3], total_sloc=850, metric_sloc=420, pivot_base_sloc=350, pivot_target_sloc_cap=860)['reasons'])
		base_e = {'active_pivot_id': 'p1', 'blocking_counts_history': [8, 5, 3], 'divergence': {'diverged': True, 'reasons': ['r3_repeat_streak']}, 'pivot_count': 1, 'remediation': {'anti_repeat_ledger': {'regression_signatures': []}}, 'rounds_since_pivot': 3, 'state': PivotDivergenceSpecification.PIVOT_ESCALATION_READY}
		pivs = {'p1': {'pivot_kind': 'PARADIGM_SHIFT'}}
		idx = {'convergence_ledgers': {'https://github.com/o/r/issues/1::code_diff': dict(base_e)}, 'pivots': pivs}
		chk = ConvergenceLedger.check_prepare_allowed(idx, issue_url='https://github.com/o/r/issues/1', kind='code_diff')
		self.assertEqual((True, 'CONVERGING', 'strict_conv_repeat_cleared'), (chk['allowed'], chk['state'], chk['unblock']))
		self.assertIsNone(BlockedReportScopeSpecification._BlockedReportScopeSpecification__escalation_trigger(base_e, pivs))
		ConvergenceLedger.consume_rotation_on_prepare(idx, issue_url='https://github.com/o/r/issues/1', kind='code_diff', parent_id='p', unblock=chk['unblock'])
		self.assertEqual(('CONVERGING', None, None), (idx['convergence_ledgers']['https://github.com/o/r/issues/1::code_diff']['state'], idx['convergence_ledgers']['https://github.com/o/r/issues/1::code_diff']['divergence'], idx['convergence_ledgers']['https://github.com/o/r/issues/1::code_diff']['remediation']))
		tnc_pivs = {'p1': {'pivot_kind': 'TRUE_NORM_CONFLICT'}}
		self.assertEqual('TRUE_NORM_CONFLICT', BlockedReportScopeSpecification._BlockedReportScopeSpecification__escalation_trigger(base_e, tnc_pivs))
		for e_mut, p_mut in ((base_e, tnc_pivs), ({**base_e, 'remediation': None, 'rounds_since_pivot': 0}, tnc_pivs), ({**base_e, 'remediation': None}, pivs), ({**base_e, 'rounds_since_pivot': 2}, pivs), ({**base_e, 'rounds_since_pivot': 4}, pivs), ({**base_e, 'blocking_counts_history': [5, 3, 3]}, pivs), (base_e, {})):
			res = ConvergenceLedger.check_prepare_allowed({'convergence_ledgers': {'u::code_diff': e_mut}, 'pivots': p_mut}, issue_url='u', kind='code_diff')
			self.assertFalse(res['allowed'], (e_mut, p_mut))
	# 2026-12-29
	# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
	# https://github.com/dmitry-ai/harness/issues/1214
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
		import json
		e = {'blocking_counts_history': [8, 5, 3], 'divergence': {'diverged': True, 'reasons': ['r3_repeat_streak']}, 'issue_url': 'https://github.com/o/r/issues/1', 'last_parent_id': 'old-p', 'pivot_count': 0, 'remediation': {'anti_repeat_ledger': {'regression_signatures': []}}, 'rounds_since_pivot': 3, 'seen_artifact_hashes': ['h1'], 'state': PivotDivergenceSpecification.STRATEGIC_PIVOT_REQUIRED}
		idx = {'convergence_ledgers': {'https://github.com/o/r/issues/1::code_diff': dict(e)}, 'pivots': {}}
		self.assertFalse(ConvergenceLedger.check_prepare_allowed(idx, issue_url='https://github.com/o/r/issues/1', kind='code_diff', artifact_hash='h1')['allowed'])
		chk = ConvergenceLedger.check_prepare_allowed(idx, issue_url='https://github.com/o/r/issues/1', kind='code_diff', artifact_hash='h2')
		self.assertEqual((True, 'strict_conv_repeat_cleared'), (chk['allowed'], chk['unblock']))
		ConvergenceLedger.consume_rotation_on_prepare(idx, issue_url='https://github.com/o/r/issues/1', kind='code_diff', parent_id='new-p', unblock=chk['unblock'])
		rot = idx['convergence_ledgers']['https://github.com/o/r/issues/1::code_diff']
		self.assertEqual(('CONVERGING', None, None, 1), (rot['state'], rot['divergence'], rot['remediation'], rot['rotation_epoch']))
		with tempfile.TemporaryDirectory() as td:
			idx_p = Path(td) / 'index.json'
			idx_p.write_text(json.dumps({'convergence_ledgers': {'k': e}, 'pivots': {}}), encoding='utf-8')
			self.assertEqual((None, False, set()), BlockedReportScopeSpecification._BlockedReportScopeSpecification__scan_pivot_index(Path(td), idx_p, {'https://github.com/o/r/issues/1'}))
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`T31.t6()`
	@staticmethod
	def _fake_reset_git(order: list[str], _p: Path, *args: str, **_kw) -> str:
		order.append(args[0])
		out = {'diff': 'diff --git a/a.py b/a.py\n+z = 2\n' if 2 == len(args) else 'a.py\n', 'ls-files': 'scripts/new_mod.py\n', 'reset': '', 'rev-parse': 'a' * 40}
		return out[args[0]]
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`T31.t4()`
	# @used-by :meth:`T31.t8()`
	@staticmethod
	def _findings(count: int) -> list[dict[str, str]]:
		return [{'id': f'F-{i}', 'severity': 'significant', 'status': 'open'} for i in range(1, count + 1)]
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`T31.t1()`
	@staticmethod
	def _large_py(n_funcs: int) -> str:
		lines = ['# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk']
		for i in range(n_funcs):
			lines.extend((f'def fn_{i}(x: int) -> int:', f'\tr = x + {i}', '\treturn r'))
		return '\n'.join(lines) + '\n'
