# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Arch.WorktreePivotResetter import WorktreePivotResetter
from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
from Df.Harness.lib.code_size_ops import dfh_build_ast_module_manifest
import tempfile
import unittest
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
class T31(unittest.TestCase):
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
