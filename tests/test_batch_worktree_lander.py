# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
from __future__ import annotations
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_commit_all()`
# @used-by :func:`_init_batch_repo()`
# @used-by :meth:`BatchWorktreeLanderTests.test_02_batch_land_blocks_semantic_and_non_xref_overlap_and_preserves_worktrees_on_test_failure()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', check=True, timeout=60)
	return (proc.stdout or '').strip()
# @used-by :func:`_init_batch_repo()`
# @used-by :meth:`BatchWorktreeLanderTests.test_01_batch_land_resolves_shared_xref_overlap_runs_single_suite_tags_both_tips_and_passes_close_verifier()`
# @used-by :meth:`BatchWorktreeLanderTests.test_02_batch_land_blocks_semantic_and_non_xref_overlap_and_preserves_worktrees_on_test_failure()`
# @used-by :meth:`BatchWorktreeLanderTests.test_03_cli_multi_worktree_dispatch_legacy_namespace_and_dirty_main_multi_branch()`
# @used-by :meth:`BatchWorktreeLanderTests.test_04_three_way_replay_preserves_concurrent_main_edits_manual_uses_and_blocks_empty_issue_drop()`
# @used-by :meth:`BatchWorktreeLanderTests.test_05_xref_classifier_matches_js_java_link_tags_and_preserves_manual_and_new_unused()`
def _commit_all(repo: Path, msg: str) -> str:
	_git(repo, 'add', '-A')
	_git(repo, 'commit', '--no-verify', '-m', msg)
	return _git(repo, 'rev-parse', 'HEAD')
# @used-by :meth:`BatchWorktreeLanderTests.test_01_batch_land_resolves_shared_xref_overlap_runs_single_suite_tags_both_tips_and_passes_close_verifier()`
# @used-by :meth:`BatchWorktreeLanderTests.test_02_batch_land_blocks_semantic_and_non_xref_overlap_and_preserves_worktrees_on_test_failure()`
# @used-by :meth:`BatchWorktreeLanderTests.test_03_cli_multi_worktree_dispatch_legacy_namespace_and_dirty_main_multi_branch()`
# @used-by :meth:`BatchWorktreeLanderTests.test_04_three_way_replay_preserves_concurrent_main_edits_manual_uses_and_blocks_empty_issue_drop()`
# @used-by :meth:`BatchWorktreeLanderTests.test_05_xref_classifier_matches_js_java_link_tags_and_preserves_manual_and_new_unused()`
def _init_batch_repo(base: Path) -> tuple[Path, Path, Path]:
	proj, remote = (base / 'proj', base / 'origin.git')
	repo = proj / 'repo'
	(repo / 'scripts').mkdir(parents=True)
	(repo / 'tests').mkdir(parents=True)
	(proj / '\ua616/data').mkdir(parents=True)
	_git(base, 'init', '--bare', str(remote))
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	_git(repo, 'remote', 'add', 'origin', str(remote))
	(repo / 'scripts/shared.py').write_text('# @used-by unused\ndef helper() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
	(repo / 'tests/test_smoke.py').write_text('import sys, unittest\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))\nimport shared\nclass SmokeT(unittest.TestCase):\n\tdef test_ok(self):\n\t\tself.assertEqual(1, shared.helper())\n', encoding='utf-8', newline='\n')
	_commit_all(repo, 'init')
	_git(repo, 'push', '-u', 'origin', 'main')
	return (proj, repo, proj / '\ua616/data/worktrees')
# @used-by :mod:`unittest`
class BatchWorktreeLanderTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_batch_land_resolves_shared_xref_overlap_runs_single_suite_tags_both_tips_and_passes_close_verifier(self) -> None:
		from Df.Harness.Git.RepoGate import RepoGate
		from Df.Harness.Xref.Engine import Engine
		from agent_tools.worktree_flow import worktree_begin, worktree_land_batch
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_base = _init_batch_repo(Path(td).resolve())
			wt1 = Path(worktree_begin(repo, 'issue-101', worktrees_dir=wt_base)['worktree'])
			wt2 = Path(worktree_begin(repo, 'issue-102', worktrees_dir=wt_base)['worktree'])
			(wt1 / 'scripts/mod_a.py').write_text('from shared import helper\n# @used-by :meth:`test_mod_a.ModAT.test_a()`\ndef call_a() -> int:\n\treturn helper() + 1\n', encoding='utf-8', newline='\n')
			(wt1 / 'tests/test_mod_a.py').write_text('import sys, unittest\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))\nimport mod_a\nclass ModAT(unittest.TestCase):\n\tdef test_a(self):\n\t\tself.assertEqual(2, mod_a.call_a())\n', encoding='utf-8', newline='\n')
			Engine.sync_repo(wt1, lang='python', apply=True)
			_commit_all(wt1, 'https://github.com/acme/demo/issues/101')
			(wt2 / 'scripts/mod_b.py').write_text('from shared import helper\n# @used-by :meth:`test_mod_b.ModBT.test_b()`\ndef call_b() -> int:\n\treturn helper() + 2\n', encoding='utf-8', newline='\n')
			(wt2 / 'tests/test_mod_b.py').write_text('import sys, unittest\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))\nimport mod_b\nclass ModBT(unittest.TestCase):\n\tdef test_b(self):\n\t\tself.assertEqual(3, mod_b.call_b())\n', encoding='utf-8', newline='\n')
			Engine.sync_repo(wt2, lang='python', apply=True)
			_commit_all(wt2, 'https://github.com/acme/demo/issues/102')
			res = worktree_land_batch([wt1, wt2], push=True, tag=True, run_tests=True, remove=True, workers=1, leases_dir=proj / '\ua616/data/leases', worktrees_dir=wt_base)
			self.assertTrue(res['valid'], res)
			self.assertTrue(res['landed'], res)
			self.assertTrue(res['batch'], res)
			self.assertEqual(1, res['test_runs'])
			self.assertEqual(2, len(res['tags']))
			self.assertEqual(res['tags'][-1], res['tag'])
			self.assertEqual(2, len(res['tip_shas']))
			self.assertFalse(wt1.exists())
			self.assertFalse(wt2.exists())
			self.assertEqual([], list(wt_base.glob('batch-land-*')))
			shared_txt = (repo / 'scripts/shared.py').read_text(encoding='utf-8')
			self.assertIn('mod_a.call_a', shared_txt)
			self.assertIn('mod_b.call_b', shared_txt)
			self.assertTrue(Engine(repo).check(lang='python')['valid'])
			v1 = RepoGate(repo, strict=True).verify_issue_ready_for_close('acme/demo', 101, project_root=proj)
			v2 = RepoGate(repo, strict=True).verify_issue_ready_for_close('acme/demo', 102, project_root=proj)
			self.assertTrue(v1['verified'], v1)
			self.assertTrue(v2['verified'], v2)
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
	def test_03_cli_multi_worktree_dispatch_legacy_namespace_and_dirty_main_multi_branch(self) -> None:
		from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
		from Df.Harness.lib import cli_registry_handlers as rh
		from agent_tools.upwork_project import main as cli_main
		from agent_tools.worktree_flow import worktree_begin, worktree_cleanup
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_base = _init_batch_repo(Path(td).resolve())
			wt1 = Path(worktree_begin(repo, 'doc-1', worktrees_dir=wt_base)['worktree'])
			wt2 = Path(worktree_begin(repo, 'doc-2', worktrees_dir=wt_base)['worktree'])
			(wt1 / 'a.md').write_text('# A\n', encoding='utf-8')
			_commit_all(wt1, 'doc a')
			(wt2 / 'b.md').write_text('# B\n', encoding='utf-8')
			_commit_all(wt2, 'doc b')
			(repo / 'b.md').write_text('dirty\n', encoding='utf-8')
			self.assertIn('b.md', DirtyMainChecker(repo, ['task/doc-1', 'task/doc-2']).find_blocking())
			(repo / 'b.md').unlink()
			self.assertEqual(0, cli_main(['worktree-land', str(wt1), str(wt2), '--no-tests', '--keep']))
			self.assertTrue((repo / 'a.md').is_file() and (repo / 'b.md').is_file())
			self.assertTrue(wt1.is_dir() and wt2.is_dir())
			ns = Namespace(worktree=wt1, target='main', no_tests=True, push=False, keep=True, remove=False, owner=None, timeout=10.0, workers=1, tag=False, no_tests_reason=None)
			with patch('agent_tools.worktree_flow.worktree_land', return_value={'valid': True, 'landed': True}) as mock_single:
				self.assertTrue(rh.dfh_exec_worktree_land(ns)['valid'])
				self.assertEqual(1, mock_single.call_count)
			worktree_cleanup(repo, wt1, force=True)
			worktree_cleanup(repo, wt2, force=True)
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
	# @used-by :mod:`unittest`
	def test_05_xref_classifier_matches_js_java_link_tags_and_preserves_manual_and_new_unused(self) -> None:
		from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
		with tempfile.TemporaryDirectory() as td:
			_, repo, _ = _init_batch_repo(Path(td).resolve())
			(repo / 'app.js').write_text('function run() { return 1; }\n', encoding='utf-8', newline='\n')
			(repo / 'App.java').write_text('class App { void run() {} }\n', encoding='utf-8', newline='\n')
			b0 = _commit_all(repo, 'js java base')
			(repo / 'app.js').write_text('/**\n * @used-by {@link caller.fn} (local)\n */\nfunction run() { return 1; }\n', encoding='utf-8', newline='\n')
			(repo / 'App.java').write_text('/**\n * - @used-by {@link Caller#go()}\n */\nclass App { void run() {} }\n', encoding='utf-8', newline='\n')
			b1 = _commit_all(repo, 'js java auto')
			self.assertTrue(BatchWorktreeLander._BatchWorktreeLander__is_xref_comment_only(repo, b0, b1, 'app.js'))
			self.assertTrue(BatchWorktreeLander._BatchWorktreeLander__is_xref_comment_only(repo, b0, b1, 'App.java'))
			(repo / 'app.js').write_text('/**\n * @used-by CLI\n */\nfunction run() { return 1; }\n', encoding='utf-8', newline='\n')
			(repo / 'scripts/shared.py').write_text('# @used-by unused\ndef helper() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
			b2 = _commit_all(repo, 'manual external')
			self.assertFalse(BatchWorktreeLander._BatchWorktreeLander__is_xref_comment_only(repo, b0, b2, 'app.js'))
			(repo / 'scripts/shared.py').write_text('# @used-by :func:`x.y()`\ndef helper() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
			b3 = _commit_all(repo, 'caller added')
			(repo / 'scripts/shared.py').write_text('# @used-by unused\ndef helper() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
			b4 = _commit_all(repo, 'caller removed to unused')
			self.assertFalse(BatchWorktreeLander._BatchWorktreeLander__is_xref_comment_only(repo, b3, b4, 'scripts/shared.py'))
if '__main__' == __name__:
	unittest.main()
