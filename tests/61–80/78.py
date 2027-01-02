# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2026-12-27
# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1129
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
# 2026-12-29
# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
# https://github.com/dmitry-ai/harness/issues/1270
from Df.Harness.Git.XrefCallerSelector import XrefCallerSelector
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.Tdd.WorktreeLandParityChecker import WorktreeLandParityChecker
from Df.Harness.lib.worktree import dfh_git_exec
from agent_tools import python_integrity, worktree_flow, xref_gate
from agent_tools.tdd import diff_executability
import tempfile
import unittest
# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
# @used-by :mod:`unittest`
class T78(unittest.TestCase):
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			conn = self._write_mods(root, {
				'scripts/Df/Harness/Alpha/A.py': 'class A:\n\tdef run(self):\n\t\treturn 1\n',
				'scripts/Df/Harness/Alpha/B.py': 'from .A import A\nimport Df.Harness.Beta.C\nclass B:\n\tdef run(self):\n\t\treturn A().run()\n',
				'scripts/Df/Harness/Beta/C.py': '# @uses :meth:`Df.Harness.Alpha.B.B.run()`\nclass C:\n\tdef run(self):\n\t\treturn 2\n',
			})
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, conn, {'policy': TurnAspectPolicy.empty()}))
			hub_split = self._write_mods(root, {
				'scripts/Df/Harness/Aspect/AspectCatalog.py': 'from Df.Harness.Alpha.A import A\nfrom Df.Harness.Gamma.G import G\nclass AspectCatalog:\n\tdef run(self):\n\t\treturn (A, G)\n',
				'scripts/Df/Harness/Gamma/G.py': 'from Df.Harness.Aspect.StageAdapter import StageAdapter\nclass G:\n\tdef run(self):\n\t\treturn StageAdapter\n',
			})
			errs = DiffCohesionSpecification.check_preflight(root, [*hub_split, 'scripts/Df/Harness/Alpha/A.py'], {'policy': TurnAspectPolicy.empty()})
			self.assertEqual(1, len(errs))
			self.assertTrue('DISJOINT_DIFF_COMPONENTS' in errs[0] and 'Alpha/A.py' in errs[0] and 'Gamma/G.py' in errs[0])
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			same_plat = self._write_mods(root, {f'scripts/Df/Harness/Platform/{p}/Adapter.py': 'class Adapter:\n\tdef run(self):\n\t\treturn 1\n' for p in ('Antigravity', 'Codex', 'OpenCode')})
			checks = self._write_mods(root, {'scripts/Df/Harness/Aspect/Checks/ACheck.py': 'class ACheck:\n\tdef run(self):\n\t\treturn 1\n', 'scripts/Df/Harness/Aspect/Checks/BCheck.py': 'class BCheck:\n\tdef run(self):\n\t\treturn 2\n'})
			xrefs = self._write_mods(root, {f'scripts/Df/Harness/Xref/{lang}/Syncer.py': 'class Syncer:\n\tdef run(self):\n\t\treturn 1\n' for lang in ('Java', 'Js', 'Python')})
			diff_plat = self._write_mods(root, {'scripts/Df/Harness/Platform/Antigravity/One.py': 'class One:\n\tdef run(self):\n\t\treturn 1\n', 'scripts/Df/Harness/Platform/Codex/Two.py': 'class Two:\n\tdef run(self):\n\t\treturn 2\n'})
			empty = {'policy': TurnAspectPolicy.empty()}
			self.assertEqual(([], [], []), (DiffCohesionSpecification.check_preflight(root, same_plat, empty), DiffCohesionSpecification.check_preflight(root, checks, empty), DiffCohesionSpecification.check_preflight(root, xrefs, empty)))
			self.assertTrue(any(('DISJOINT_DIFF_COMPONENTS' in e for e in DiffCohesionSpecification.check_preflight(root, diff_plat, empty))))
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, diff_plat, {'base_texts': {'scripts/Df/Harness/Platform/Codex/Two.py': '# comment\nclass Two:\n\tdef run(self):\n\t\treturn 2\n'}, 'policy': TurnAspectPolicy.empty()}))
			waived = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'code_file'})})
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, diff_plat, {'policy': waived}))
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			rels = self._write_mods(root, {
				'scripts/Df/Harness/Alpha/One.py': 'class One:\n\tdef run(self):\n\t\treturn 1\n',
				'scripts/Df/Harness/Beta/Two.py': 'class Two:\n\tdef run(self):\n\t\treturn 2\n',
			})
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				bad = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=rels)
			self.assertTrue((not bad['valid']) and any(('DISJOINT_DIFF_COMPONENTS' in v for v in bad['violations'])))
			waive = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'code_file'})})
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=waive):
				ok_w = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=rels)
			self.assertEqual([], ok_w['violations'])
			(root / 'scripts/Df/Harness/Beta/Two.py').write_text('from Df.Harness.Alpha.One import One\nclass Two:\n\tdef run(self):\n\t\treturn One().run()\n', encoding='utf-8')
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				ok_c = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=rels)
			self.assertEqual([], ok_c['violations'])
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			rels = self._write_mods(root, {
				'scripts/Df/Harness/Alpha/One.py': 'class One:\n\tdef run(self):\n\t\treturn 1\n',
				'scripts/Df/Harness/Beta/Two.py': 'class Two:\n\tdef run(self):\n\t\treturn 2\n',
			})
			with patch('Df.Harness.Arch.DiffCohesionSpecification.df_git_read_text', return_value='\n'.join(rels)), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				err_wt = DiffCohesionSpecification.check_worktree(root, 'main', {'project_root': root})
				self.assertTrue(None is not err_wt and 'DISJOINT_DIFF_COMPONENTS' in err_wt)
				ver = WorktreeRebaseVerifier(root, root, 'task/demo', 'main', run_tests=True, workers=1)
				plan = {'blocked_error': None, 'diff_info': {'executable_files': rels, 'is_executable': True}, 'should_run_tests': True}
				with patch('agent_tools.tdd.diff_executability.resolve_land_test_plan', return_value=plan), patch.object(WorktreeRebaseVerifier, '_WorktreeRebaseVerifier__missing_regression_test_error', return_value=None):
					fail, runs, _, _ = ver._WorktreeRebaseVerifier__run_land_checks()
				self.assertTrue(None is not fail and 'diff_cohesion' == fail['stage'] and 0 == runs)
			with patch('Df.Harness.Arch.DiffCohesionSpecification.df_git_read_text', return_value=rels[0]):
				self.assertIsNone(DiffCohesionSpecification.check_worktree(root, 'main', {'project_root': root}))
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = Path('.').resolve()
		seen: list[str] = []
		plan = {'blocked_error': None, 'diff_info': {'executable_files': [], 'is_executable': False}, 'should_run_post_health': False, 'should_run_tests': False}
		# @used-by :meth:`T78.t5()`
		def _git(rem_sha: str):
			return lambda _r, *a: SimpleNamespace(returncode=0, stderr='', stdout=f'{rem_sha}\n' if any(('refs/remotes/origin/' in x for x in a)) else ('cccc\n' if any(('HEAD' in x for x in a)) else ('aaaa\n' if any(('master' in x for x in a)) else '')))
		with patch.object(python_integrity, 'verify_worktree_python_changes', side_effect=lambda _w, b: seen.append(f'py:{b}') or []), patch.object(xref_gate, 'verify_worktree_xref_changes', side_effect=lambda _w, b: seen.append(f'xr:{b}') or []), patch.object(diff_executability, 'resolve_land_test_plan', side_effect=lambda _w, b, **_k: seen.append(f'pl:{b}') or plan), patch.object(WorktreeRebaseVerifier, '_WorktreeRebaseVerifier__check_parent_requirement', return_value=None), patch.object(WorktreeRebaseVerifier, '_WorktreeRebaseVerifier__missing_regression_test_error', return_value=None), patch.object(DiffCohesionSpecification, 'check_worktree', side_effect=lambda _w, b, _c: seen.append(f'co:{b}') and None):
			err1, _, _, _ = WorktreeRebaseVerifier(root, root, 'task/demo', 'master', run_tests=False, workers=1, no_tests_reason='r', git_exec_fn=_git('bbbb')).verify()
			err2, _, _, _ = WorktreeRebaseVerifier(root, root, 'task/demo', 'master', run_tests=False, workers=1, no_tests_reason='r', git_exec_fn=_git('aaaa')).verify()
		self.assertIsNone(err1)
		self.assertIsNone(err2)
		self.assertEqual(['py:origin/master', 'xr:origin/master', 'pl:origin/master', 'co:origin/master', 'py:master', 'xr:master', 'pl:master', 'co:master'], seen)
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, rb, calls = (Path('.').resolve(), [], [])
		# @used-by :meth:`T78.t6()`
		def _git(rem_sha: str, *, anc: bool=True):
			# @used-by :meth:`T78.t6()`
			def _run(_r, *a):
				if 'rebase' == a[0]:
					rb.append(a[1])
				rc = 0 if ('merge-base' != a[0] or anc) else 1
				out = rem_sha if any(('refs/remotes/origin/' in x for x in a)) else ('cccc' if any(('HEAD' in x for x in a)) else 'aaaa')
				return SimpleNamespace(returncode=rc, stderr='', stdout='' if 'merge-base' == a[0] else f'{out}\n')
			return _run
		self.assertEqual('origin/release/2.4', WorktreeDiffBaseSpecification(root, 'release/2.4', git_exec_fn=_git('bbbb')).resolve())
		self.assertEqual('master', WorktreeDiffBaseSpecification(root, 'master', git_exec_fn=_git('bbbb', anc=False)).resolve())
		plan = {'blocked_error': None, 'diff_info': {'executable_files': [], 'is_executable': False}, 'should_run_post_health': False, 'should_run_tests': False}
		with patch.object(python_integrity, 'verify_worktree_python_changes', return_value=[]), patch.object(xref_gate, 'verify_worktree_xref_changes', return_value=[]), patch.object(diff_executability, 'resolve_land_test_plan', return_value=plan), patch.object(WorktreeRebaseVerifier, '_WorktreeRebaseVerifier__check_parent_requirement', return_value=None), patch.object(WorktreeRebaseVerifier, '_WorktreeRebaseVerifier__missing_regression_test_error', return_value=None), patch.object(DiffCohesionSpecification, 'check_worktree', return_value=None):
			WorktreeRebaseVerifier(root, root, 'task/demo', 'master', run_tests=False, workers=1, no_tests_reason='r', git_exec_fn=_git('bbbb')).verify()
		with patch.object(WorktreeDiffBaseSpecification, 'resolve', return_value='origin/master'), patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: calls.append(tuple(a)) or SimpleNamespace(returncode=0, stdout=b'abcd\n')), patch.object(Enforcement, 'verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch.object(RepoGate, 'git', side_effect=lambda *a: calls.append(a) or b'mb1\n'), patch.object(BatchWorktreeLander, '_BatchWorktreeLander__classify_files', return_value=({'a.py'}, set())):
			WorktreeLandParityChecker(root, root, target_branch='master')._WorktreeLandParityChecker__merge_base_ref()
			LandTimeoutEscalationSpecification._LandTimeoutEscalationSpecification__changed_paths(root, 'master')
			BatchWorktreeLander((root, root), {'target_branch': 'master'})._BatchWorktreeLander__inspect_commits(root, root, 'task/x', 'master')
		self.assertTrue(['origin/master'] == rb and ('merge-base', 'origin/master', 'HEAD') in calls and ('diff', '--name-only', 'origin/master...HEAD') in calls and ('merge-base', 'origin/master', 'task/x') in calls)
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, base_refs, tip_specs, read_cmds = (Path('.').resolve(), [], [], [])
		# @used-by :meth:`T78.t7()`
		def _fake_creator(_r, _t, *, base_ref='main', **_k):
			base_refs.append(base_ref)
			return SimpleNamespace(begin=lambda: {'branch': 'task/batch-1', 'worktree': str(root)})
		# @used-by :meth:`T78.t7()`
		def _fake_git(*a):
			tip_specs.append(a)
			return b'sha1\nsha2\n'
		cfg = {'no_tests_reason': 'r', 'run_tests': False, 'target_branch': 'master', 'workers': 1}
		items = [{'branch': 'task/a', 'wt': root}, {'branch': 'task/b', 'wt': root}]
		with patch.object(BatchWorktreeLander, '_BatchWorktreeLander__branch_sha', return_value='aaaa'), patch.object(WorktreeDiffBaseSpecification, 'is_satisfied_by', return_value=True), patch('Df.Harness.Git.BatchWorktreeLander.WorktreeCreator', side_effect=_fake_creator), patch.object(BatchWorktreeLander, '_BatchWorktreeLander__replay_worktrees', side_effect=lambda _m, _s, _i, b: base_refs.append(f'rep:{b}') or (None, [1, 1])), patch('Df.Harness.Git.BatchWorktreeLander.WorktreeRebaseVerifier', return_value=SimpleNamespace(verify=lambda: (None, 0, None, None))), patch.object(RepoGate, 'git', side_effect=_fake_git), patch.object(BatchWorktreeLander, '_BatchWorktreeLander__commit_verified', side_effect=lambda *_a, **_k: (False, {'tips': _a[4]})), patch.object(BatchWorktreeLander, '_BatchWorktreeLander__cleanup_staging'):
			_, out, _ = BatchWorktreeLander((root, root), cfg)._BatchWorktreeLander__stage_and_verify(root, items, under_lease=False, attempt=0, prior_runs=0)
		with patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: read_cmds.append(tuple(a)) or SimpleNamespace(returncode=1, stdout=b'')):
			WorktreeDiffBaseSpecification(root, 'master', git_exec_fn=dfh_git_exec).is_satisfied_by()
			WorktreeDiffBaseSpecification(root, 'master', git_exec_fn=worktree_flow._git_exec).is_satisfied_by()
		self.assertTrue(['origin/master', 'rep:origin/master'] == base_refs and ('rev-list', '--reverse', 'origin/master..HEAD') in tip_specs and {'tips': ['sha1', 'sha2']} == out and ('rev-parse', '--verify', '--quiet', 'refs/heads/master^{commit}') in read_cmds)
		self.assertIsNotNone(LandSuiteRunner)
		self.assertEqual(2, len(read_cmds))
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			non_git = Path(td).resolve()
			with patch.object(RepoGate, 'run_read', side_effect=AssertionError('must not spawn git')) as m_read:
				self.assertEqual('master', WorktreeDiffBaseSpecification(non_git, 'master').resolve())
				self.assertFalse(WorktreeDiffBaseSpecification(non_git, 'master', git_exec_fn=dfh_git_exec).is_satisfied_by())
				self.assertFalse(WorktreeDiffBaseSpecification(non_git, 'master', git_exec_fn=worktree_flow._git_exec).is_satisfied_by())
			self.assertEqual(0, m_read.call_count)
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		seen: list[tuple[str, ...]] = []
		# @used-by :meth:`T78.t9()`
		def _mk_git(rc: int, out: str, err: str=''):
			return lambda _r, *a: (seen.append(a) or SimpleNamespace(returncode=rc, stderr=err, stdout=out))
		root = Path('.').resolve()
		self.assertEqual((True, 'a' * 40), WorktreeDiffBaseSpecification(root, 'main', git_exec_fn=_mk_git(0, f"{'a' * 40}\n")).probe_merge_tree('task/a'))
		self.assertEqual(('merge-tree', '--write-tree', 'main', 'task/a'), seen[-1])
		ok_c, msg_c = WorktreeDiffBaseSpecification(root, 'main', git_exec_fn=_mk_git(1, 'deadbeef\nCONFLICT (content): Merge conflict in a.py\n')).probe_merge_tree('task/b')
		self.assertTrue((not ok_c) and 'CONFLICT' in msg_c)
		ok_e, msg_e = WorktreeDiffBaseSpecification(root, 'main', git_exec_fn=_mk_git(128, '', 'fatal: not a valid object')).probe_merge_tree('bad')
		self.assertTrue((not ok_e) and 'not a valid object' in msg_e)
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve()
			with patch.object(RepoGate, 'run_read', side_effect=AssertionError('must not spawn git')):
				self.assertFalse(WorktreeDiffBaseSpecification(wt, 'main').probe_merge_tree()[0])
			self._write_mods(wt, {'scripts/pkg/a.py': '# @used-by tests/1–20/1.py::T1::t1\ndef fn():\n\treturn 1\n', 'tests/1–20/1.py': 'import unittest\n'})
			hits, closed = XrefCallerSelector(wt).walk_xref_callers(wt / 'tests', {'scripts/pkg/a.py': [{'name': 'fn', 'start_line': 2}]}, max_tests=4)
			self.assertTrue(closed and [(wt / 'tests/1–20/1.py').resolve()] == hits)
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		for cpus, want in ((4, 2), (8, 2), (12, 4), (32, 4)):
			with patch('Df.Harness.Git.WorktreeRebaseVerifier.os.cpu_count', return_value=cpus):
				self.assertEqual(want, WorktreeRebaseVerifier.default_optimal_workers())
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			(tdir / '1–20').mkdir(parents=True)
			(tdir / '1–20/1.py').write_text('import unittest\n', encoding='utf-8')
			seen_w: list[int | None] = []
			with patch('Df.Harness.Git.WorktreeRebaseVerifier.os.cpu_count', return_value=12):
				v = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=True, workers=None)
			with patch.object(DiffCoverageHook, 'resolve_trace_backend', return_value='sys.monitoring'), patch('Df.Harness.TestRunner.ParallelRunner.ParallelRunner', side_effect=AssertionError('no preflight')), patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=lambda *_a, **kw: (seen_w.append(kw.get('workers')) or {'ok': True})), patch('Df.Harness.Tdd.DiffCoverage.DiffCoverage.evaluate_collected', return_value={'checked_functions': 1, 'uncovered': [], 'valid': True}):
				ok, runs, _, cov = v._WorktreeRebaseVerifier__run_added_cov_suite(tdir, {'scripts/m.py': [{'name': 'f'}]})
			self.assertTrue(ok and 1 == runs and cov['valid'] and [4] == seen_w)
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve()
			self._write_mods(wt, {
				'scripts/pkg/a.py': '# @used-by :func:`pkg.b.caller()`\ndef fn():\n\treturn 1\n',
				'scripts/pkg/b.py': '# @used-by :func:`local_entry()`\ndef caller():\n\treturn 1\n# @used-by tests/1–20/1.py::T1::t1\ndef local_entry():\n\treturn 1\n',
				'tests/1–20/1.py': 'import unittest\n',
			})
			with patch('Df.Harness.Tdd.DiffCoverage.DiffCoverage.select_targeted_test_modules', return_value=[]):
				hits, closed = XrefCallerSelector(wt).select_preflight_tests(wt / 'tests', {'scripts/pkg/a.py': [{'name': 'fn', 'start_line': 2}]}, 'main', 8)
			self.assertTrue(closed and [(wt / 'tests/1–20/1.py').resolve()] == hits)
	# 2027-01-02
	# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
	# https://github.com/dmitry-ai/harness/issues/1712
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			v3 = Path(td).resolve() / 'v3'
			code, wt = (Path(td).resolve() / 'ext_code', v3 / 'ꘖ/♺/worktrees/wt-v3')
			(v3 / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True)
			code.mkdir(parents=True)
			wt.mkdir(parents=True)
			self.assertEqual(v3.resolve(), WorktreeLandParityChecker(code, wt)._WorktreeLandParityChecker__resolve_project_root())
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`T78.t1()`
	# @used-by :meth:`T78.t11()`
	# @used-by :meth:`T78.t2()`
	# @used-by :meth:`T78.t3()`
	# @used-by :meth:`T78.t4()`
	# @used-by :meth:`T78.t9()`
	@staticmethod
	def _write_mods(root: Path, files: dict[str, str]) -> list[str]:
		for rel, txt in files.items():
			fp = root / rel
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(txt, encoding='utf-8')
		return sorted(files)
if '__main__' == __name__:
	unittest.main()