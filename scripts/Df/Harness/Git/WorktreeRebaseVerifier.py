# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.PolyglotTestRunner import PolyglotTestRunner
# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.lib.worktree import dfh_fail_land, dfh_git_exec
from agent_tools.path_registry import project_paths
import os
import tempfile
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreeRebaseVerifier:
	# @used-by :func:`agent_tools.worktree_flow._rebase_and_test()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__run_optimistic_loop()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_git.DfHarnessS11Wave2CCovGitTests.test_worktree_lock_finder_rebase_and_removal_guard()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_03_worktree_rebase_verifier_single_pass_diff_coverage_and_timings()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
	def __init__(self, main_repo: Path, wt_path: Path, branch: str, target_branch: str, *, run_tests: bool, workers: int | None, no_tests_reason: str | None=None, git_exec_fn=None, polyglot_test_fn=None) -> None:
		self.__main_repo = main_repo
		self.__wt_path = wt_path
		self.__branch = branch
		self.__target_branch = target_branch
		self.__run_tests = run_tests
		self.__workers = workers
		self.__no_tests_reason = no_tests_reason
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
		self.__polyglot_test = polyglot_test_fn
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	def __check_diff_coverage(self, test_runs: int, test_res: dict | None, plan: dict | None, *, cov: dict | None=None) -> dict | None:
		from agent_tools.doc5_replay_audit import verify_worktree_answer_gate_corpus
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		if None is not cov and (not cov.get('valid')):
			joined = ', '.join(cov.get('uncovered', ())[:8])
			cov_msg = f'Diff coverage timed out with uncovered functions: {joined}' if cov.get('timed_out') else f'Uncovered newly added production functions: {joined}'
			r: dict | None = self.__fail_land('diff_coverage', cov_msg, test_runs=test_runs, test_result=test_res, plan=plan)
		else:
			corpus = verify_worktree_answer_gate_corpus(self.__wt_path, self.__target_branch)
			if corpus.get('valid'):
				r = None
			else:
				bad = ', '.join([*(corpus.get('false_positives') or ()), *(corpus.get('false_negatives') or ())][:8]) or str(corpus.get('error') or 'corpus regression')
				r = self.__fail_land('answer_gate_corpus', f'Answer-gate feature-turn corpus regression: {bad}', test_runs=test_runs, test_result=test_res, plan=plan)
		return r
	# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
	# @used-by :meth:`WorktreeRebaseVerifier.verify()`
	def __check_parent_requirement(self) -> str | None:
		from Df.Harness.Git.RepoGate import RepoGate
		r: str | None = None
		if RepoGate(self.__main_repo).is_issue_tracked():
			log_p = self.__git_exec(self.__wt_path, 'log', '--format=%B', f'{self.__target_branch}..HEAD')
			if 0 == log_p.returncode and log_p.stdout.strip():
				from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
				from Df.Harness.lib.shell import dfh_extract_issue_urls
				proj_root = project_paths(self.__main_repo).root
				for url in sorted(dfh_extract_issue_urls(log_p.stdout)):
					if None is not (err := ParentRequirementSpecification.check_commit_requires_parent(self.__wt_path, proj_root, url)):
						r = err
						break
		return r
	# @used-by :meth:`WorktreeRebaseVerifier.__check_diff_coverage()`
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`WorktreeRebaseVerifier.verify()`
	def __fail_land(self, stage: str, error: str, *, test_runs: int=0, test_result: dict | None=None, plan: dict | None=None) -> dict:
		return dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, stage, error, test_runs=test_runs, test_result=test_result, plan=plan)
	# @used-by :meth:`WorktreeRebaseVerifier.verify()`
	def __run_land_checks(self) -> tuple[dict | None, int, dict | None, dict]:
		from agent_tools.tdd.diff_executability import resolve_land_test_plan
		plan = resolve_land_test_plan(self.__wt_path, self.__target_branch, run_tests=self.__run_tests, no_tests_reason=self.__no_tests_reason, project_root=project_paths(self.__main_repo).root)
		if plan['blocked_error']:
			r = (self.__fail_land('no_tests_blocked', str(plan['blocked_error']), plan=plan), 0, None, plan)
		else:
			eff_run = bool(plan['should_run_tests'])
			# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
			ok_tests, test_runs, test_res, cov_res = self.__run_tests_suite(eff_run)
			if not ok_tests:
				stage = str((test_res or {}).get('failure_stage') or 'tests')
				msg = 'Host state mutated during sandboxed tests' if 'host_mutation' == stage else ('Sandboxed land tests timed out' if (test_res or {}).get('timed_out') else 'Full test suite failed on rebased worktree')
				err = self.__fail_land(stage, msg, test_runs=test_runs, test_result=test_res, plan=plan)
			else:
				err = self.__check_diff_coverage(test_runs, test_res, plan, cov=cov_res) if eff_run else None
			r = (err, test_runs, test_res, plan)
		return r
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`WorktreeRebaseVerifier.__run_tests_suite()`
	def __run_python_suite_with_cov(self, tests_dir: Path) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		data_dir = project_paths(self.__main_repo).data_dir
		timings_path = data_dir / 'test-timings.json' if data_dir.is_dir() else None
		added = DiffCoverage.find_added_production_functions(self.__wt_path, base_ref=self.__target_branch, include_working_tree=False)
		if not added:
			res = run_parallel_tests(tests_dir, workers=self.__workers, failfast=True, timings_file=timings_path, emit_receipt=False)
			r: tuple[bool, int, dict | None, dict] = (bool(res.get('ok')), 1, res, {'valid': True, 'checked_functions': 0, 'uncovered': []})
		else:
			base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
			with tempfile.TemporaryDirectory() as td:
				overlay, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
				res = run_parallel_tests(tests_dir, workers=self.__workers, failfast=True, timings_file=timings_path, env_extra=overlay, emit_receipt=False)
				ok = bool(res.get('ok'))
				cov = DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool(res.get('timed_out')))
			r = (ok, 1, res, cov)
		return r
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	def __run_tests_suite(self, eff_run: bool) -> tuple[bool, int, dict | None, dict | None]:
		tests_dir = self.__wt_path / 'tests'
		if not eff_run:
			r: tuple[bool, int, dict | None, dict | None] = (True, 0, None, None)
		else:
			# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
			prev_land = os.environ.get('HARNESS_LAND_VERIFIER')
			os.environ['HARNESS_LAND_VERIFIER'] = '1'
			try:
				if tests_dir.is_dir():
					# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
					r = self.__run_python_suite_with_cov(tests_dir)
				else:
					ok, res = self.__polyglot_test(self.__main_repo, self.__wt_path, base_ref=self.__target_branch) if None is not self.__polyglot_test else PolyglotTestRunner(self.__main_repo, self.__wt_path, base_ref=self.__target_branch).run()
					r = (ok, 1 if None is not res else 0, res, None)
			finally:
				if None is prev_land:
					os.environ.pop('HARNESS_LAND_VERIFIER', None)
				else:
					os.environ['HARNESS_LAND_VERIFIER'] = prev_land
		return r
	# @used-by :func:`agent_tools.worktree_flow._rebase_and_test()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__run_optimistic_loop()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_git.DfHarnessS11Wave2CCovGitTests.test_worktree_lock_finder_rebase_and_removal_guard()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_03_worktree_rebase_verifier_single_pass_diff_coverage_and_timings()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
	def verify(self) -> tuple[dict | None, int, dict | None, dict | None]:
		from agent_tools.python_integrity import verify_worktree_python_changes
		from agent_tools.xref_gate import verify_worktree_xref_changes
		reb = self.__git_exec(self.__wt_path, 'rebase', self.__target_branch)
		if 0 != reb.returncode:
			self.__git_exec(self.__wt_path, 'rebase', '--abort')
			r: tuple[dict | None, int, dict | None, dict | None] = (self.__fail_land('rebase', reb.stderr.strip() or reb.stdout.strip()), 0, None, None)
		else:
			py_errs = verify_worktree_python_changes(self.__wt_path, self.__target_branch)
			if py_errs:
				r = (self.__fail_land('python_integrity', '; '.join(py_errs[:5])), 0, None, None)
			else:
				xref_errs = verify_worktree_xref_changes(self.__wt_path, self.__target_branch)
				if xref_errs:
					r = (self.__fail_land('xref_integrity', '; '.join(xref_errs[:5])), 0, None, None)
				else:
					# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
					parent_err = self.__check_parent_requirement()
					r = (self.__fail_land('parent_required', parent_err), 0, None, None) if None is not parent_err else self.__run_land_checks()
		return r
