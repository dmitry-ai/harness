# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from test_batch_worktree_lander import _commit_all, _git, _init_batch_repo
class BatchWorktreeLanderConflictsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_02_batch_land_blocks_semantic_and_non_xref_overlap_and_preserves_worktrees_on_test_failure(self) -> None:
		from agent_tools.worktree_flow import worktree_begin, worktree_cleanup, worktree_land_batch
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_base = _init_batch_repo(Path(td).resolve())
			init_head = _git(repo, 'rev-parse', 'HEAD')
			wt1 = Path(worktree_begin(repo, 'ov-1', worktrees_dir=wt_base)['worktree'])
			wt2 = Path(worktree_begin(repo, 'ov-2', worktrees_dir=wt_base)['worktree'])
			(wt1 / 'scripts/shared.py').write_text('# @used-by unused\ndef helper() -> int:\n\treturn 10\n', encoding='utf-8', newline='\n')
			_commit_all(wt1, 'sem 1')
			(wt2 / 'scripts/shared.py').write_text('# @used-by unused\ndef helper() -> int:\n\treturn 20\n', encoding='utf-8', newline='\n')
			_commit_all(wt2, 'sem 2')
			res_sem = worktree_land_batch([wt1, wt2], run_tests=True, leases_dir=proj / '\ua616/data/leases', worktrees_dir=wt_base)
			self.assertFalse(res_sem['valid'])
			self.assertEqual('batch_overlap', res_sem['stage'])
			self.assertEqual(0, res_sem['test_runs'])
			self.assertEqual(init_head, _git(repo, 'rev-parse', 'HEAD'))
			wt3 = Path(worktree_begin(repo, 'cmt-1', worktrees_dir=wt_base)['worktree'])
			wt4 = Path(worktree_begin(repo, 'cmt-2', worktrees_dir=wt_base)['worktree'])
			(wt3 / 'scripts/shared.py').write_text('# author note A\n# @used-by unused\ndef helper() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
			_commit_all(wt3, 'cmt 1')
			(wt4 / 'scripts/shared.py').write_text('# author note B\n# @used-by unused\ndef helper() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
			_commit_all(wt4, 'cmt 2')
			res_cmt = worktree_land_batch([wt3, wt4], run_tests=True, leases_dir=proj / '\ua616/data/leases', worktrees_dir=wt_base)
			self.assertFalse(res_cmt['valid'])
			self.assertEqual('batch_overlap', res_cmt['stage'])
			wt5 = Path(worktree_begin(repo, 'fail-1', worktrees_dir=wt_base)['worktree'])
			wt6 = Path(worktree_begin(repo, 'fail-2', worktrees_dir=wt_base)['worktree'])
			(wt5 / 'scripts/ok_a.py').write_text('# @used-by unused\ndef ok_a() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
			_commit_all(wt5, 'ok a')
			(wt6 / 'tests/test_fail.py').write_text('import unittest\nclass FailT(unittest.TestCase):\n\tdef test_boom(self):\n\t\tself.assertEqual(1, 2)\n', encoding='utf-8', newline='\n')
			_commit_all(wt6, 'bad test')
			res_fail = worktree_land_batch([wt5, wt6], run_tests=True, workers=1, leases_dir=proj / '\ua616/data/leases', worktrees_dir=wt_base)
			self.assertFalse(res_fail['valid'])
			self.assertEqual('tests', res_fail['stage'])
			self.assertTrue(wt5.is_dir() and wt6.is_dir())
			self.assertEqual([], list(wt_base.glob('batch-land-*')))
			self.assertEqual(init_head, _git(repo, 'rev-parse', 'HEAD'))
			for wt in (wt1, wt2, wt3, wt4, wt5, wt6):
				worktree_cleanup(repo, wt, force=True)
	# @used-by :mod:`unittest`
	def test_04_three_way_replay_preserves_concurrent_main_edits_manual_uses_and_blocks_empty_issue_drop(self) -> None:
		from agent_tools.worktree_flow import worktree_begin, worktree_cleanup, worktree_land_batch
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_base = _init_batch_repo(Path(td).resolve())
			wt1 = Path(worktree_begin(repo, 'adv-1', worktrees_dir=wt_base)['worktree'])
			wt2 = Path(worktree_begin(repo, 'adv-2', worktrees_dir=wt_base)['worktree'])
			(wt1 / 'scripts/mod_c.py').write_text('from shared import helper\n# @used-by unused\ndef call_c() -> int:\n\treturn helper()\n', encoding='utf-8', newline='\n')
			(wt1 / 'scripts/shared.py').write_text('# @used-by :func:`mod_c.call_c()`\ndef helper() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
			_commit_all(wt1, 'https://github.com/acme/demo/issues/201')
			(wt2 / 'scripts/mod_d.py').write_text('# @used-by unused\ndef call_d() -> int:\n\treturn 2\n', encoding='utf-8', newline='\n')
			_commit_all(wt2, 'https://github.com/acme/demo/issues/202')
			(repo / 'scripts/shared.py').write_text('# @used-by unused\ndef helper() -> int:\n\treturn 99\n', encoding='utf-8', newline='\n')
			_commit_all(repo, 'concurrent main edit')
			res = worktree_land_batch([wt1, wt2], run_tests=False, no_tests_reason='Testing 3-way preservation of concurrent main edits', remove=True, max_optimistic_retries=0, leases_dir=proj / '\ua616/data/leases', worktrees_dir=wt_base)
			self.assertTrue(res['valid'], res)
			self.assertEqual('fifo_fallback', res['land_mode'])
			self.assertIn('return 99', (repo / 'scripts/shared.py').read_text(encoding='utf-8'))
			wt3 = Path(worktree_begin(repo, 'uses-1', worktrees_dir=wt_base)['worktree'])
			wt4 = Path(worktree_begin(repo, 'uses-2', worktrees_dir=wt_base)['worktree'])
			(wt3 / 'scripts/shared.py').write_text('# @uses :func:`other.fn()`\n# @used-by unused\ndef helper() -> int:\n\treturn 99\n', encoding='utf-8', newline='\n')
			_commit_all(wt3, 'manual uses tag')
			(wt4 / 'scripts/shared.py').write_text('# @uses :func:`another.fn()`\n# @used-by unused\ndef helper() -> int:\n\treturn 99\n', encoding='utf-8', newline='\n')
			_commit_all(wt4, 'manual uses tag 2')
			res_u = worktree_land_batch([wt3, wt4], run_tests=False, no_tests_reason='Testing manual @uses overlap detection', leases_dir=proj / '\ua616/data/leases', worktrees_dir=wt_base)
			self.assertFalse(res_u['valid'])
			self.assertEqual('batch_overlap', res_u['stage'])
			wt5 = Path(worktree_begin(repo, 'xref-only-1', worktrees_dir=wt_base)['worktree'])
			wt6 = Path(worktree_begin(repo, 'xref-only-2', worktrees_dir=wt_base)['worktree'])
			(wt5 / 'scripts/shared.py').write_text('# @used-by :func:`fake.x()`\ndef helper() -> int:\n\treturn 99\n', encoding='utf-8', newline='\n')
			_commit_all(wt5, 'https://github.com/acme/demo/issues/203')
			(wt6 / 'doc_e.md').write_text('# E\n', encoding='utf-8')
			_commit_all(wt6, 'doc e')
			res_x = worktree_land_batch([wt5, wt6], run_tests=False, no_tests_reason='Testing fail-closed on dropped xref-only issue commit', leases_dir=proj / '\ua616/data/leases', worktrees_dir=wt_base)
			self.assertFalse(res_x['valid'])
			self.assertEqual('batch_replay', res_x['stage'])
			for wt in (wt3, wt4, wt5, wt6):
				worktree_cleanup(repo, wt, force=True)
if '__main__' == __name__:
	unittest.main()