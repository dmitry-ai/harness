# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
# 2026-12-30
# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
# https://github.com/dmitry-ai/harness/issues/1393
from Df.Harness.Config.SharedNativeWorktreeSyncer import SharedNativeWorktreeSyncer
from Df.Harness.Git.PolyglotTestRunner import PolyglotTestRunner
# 2026-12-31
# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1481
from Df.Harness.Git.WorktreeAtomicityVerifier import WorktreeAtomicityVerifier
# 2026-12-27
# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1129
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
# 2026-12-29
# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
# https://github.com/dmitry-ai/harness/issues/1270
from Df.Harness.Git.XrefCallerSelector import XrefCallerSelector
# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.lib.worktree import dfh_fail_land, dfh_git_exec
from agent_tools.path_registry import project_paths
import os
import tempfile
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
class WorktreeRebaseVerifier:
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :func:`agent_tools.worktree_flow._rebase_and_test()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by tests/161–180/180.py::T180::t4
	# @used-by tests/181–200/181.py::T181::t5
	# @used-by tests/181–200/182.py::T182::t9
	# @used-by tests/1–20/1.py::T1::t7
	# @used-by tests/1–20/1.py::T1::t8
	# @used-by tests/1–20/5.py::T5::t11
	# @used-by tests/201–220/205.py::T205::t14
	# @used-by tests/61–80/70.py::T70::t8
	# @used-by tests/61–80/78.py::T78::t10
	# @used-by tests/61–80/78.py::T78::t4
	# @used-by tests/61–80/78.py::T78::t5
	# @used-by tests/61–80/78.py::T78::t6
	def __init__(self, main_repo: Path, wt_path: Path, branch: str, target_branch: str, *, run_tests: bool, workers: int | None, no_tests_reason: str | None=None, git_exec_fn=None, polyglot_test_fn=None, suite_timeout: float | None=None) -> None:
		self.__main_repo, self.__wt_path = (main_repo, wt_path)
		# 2026-12-27
		# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
		# https://github.com/dmitry-ai/harness/issues/1129
		self.__branch, self.__target_branch, self.__diff_base = (branch, target_branch, target_branch)
		# 2026-12-29
		# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
		# https://github.com/dmitry-ai/harness/issues/1270
		eff_w = WorktreeRebaseVerifier.default_optimal_workers() if None is workers else workers
		self.__run_tests, self.__workers, self.__no_tests_reason = (run_tests, eff_w, no_tests_reason)
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
		self.__polyglot_test = polyglot_test_fn
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		self.__suite_timeout = suite_timeout
	# @used-by :meth:`WorktreeRebaseVerifier.__run_uncached_land_checks()`
	def __check_diff_coverage(self, test_runs: int, test_res: dict | None, plan: dict | None, *, cov: dict | None=None) -> dict | None:
		from agent_tools.doc5_replay_audit import verify_worktree_answer_gate_corpus
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		if None is not cov and (not cov.get('valid')):
			joined = ', '.join(cov.get('uncovered', ())[:8])
			cov_msg = f'Diff coverage timed out with uncovered functions: {joined}' if cov.get('timed_out') else f'Uncovered newly added production functions: {joined}'
			r: dict | None = self.__fail_land('diff_coverage', cov_msg, test_runs=test_runs, test_result=test_res, plan=plan)
		else:
			# 2026-12-27
			# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
			# https://github.com/dmitry-ai/harness/issues/1129
			corpus = verify_worktree_answer_gate_corpus(self.__wt_path, self.__diff_base)
			bad = ', '.join([*(corpus.get('false_positives') or ()), *(corpus.get('false_negatives') or ())][:8]) or str(corpus.get('error') or 'corpus regression')
			r = None if corpus.get('valid') else self.__fail_land('answer_gate_corpus', f'Answer-gate feature-turn corpus regression: {bad}', test_runs=test_runs, test_result=test_res, plan=plan)
		return r
	# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
	# @used-by :meth:`WorktreeRebaseVerifier.__verify_rebased()`
	def __check_parent_requirement(self) -> str | None:
		from Df.Harness.Git.RepoGate import RepoGate
		r: str | None = None
		if RepoGate(self.__main_repo).is_issue_tracked():
			# 2026-12-27
			# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
			# https://github.com/dmitry-ai/harness/issues/1129
			log_p = self.__git_exec(self.__wt_path, 'log', '--format=%B', f'{self.__diff_base}..HEAD')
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
	# @used-by :meth:`WorktreeRebaseVerifier.__run_uncached_land_checks()`
	# @used-by :meth:`WorktreeRebaseVerifier.__verify_rebased()`
	# @used-by :meth:`WorktreeRebaseVerifier.verify()`
	def __fail_land(self, stage: str, error: str, *, test_runs: int=0, test_result: dict | None=None, plan: dict | None=None) -> dict:
		return dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, stage, error, test_runs=test_runs, test_result=test_result, plan=plan)
	# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by tests/61–80/70.py::T70::t8
	def __missing_regression_test_error(self, plan: dict) -> str | None:
		return TestLayoutSpecification.missing_harness_regression_test_error(self.__main_repo, self.__wt_path, plan)
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by tests/1–20/1.py::T1::t7
	# @used-by tests/1–20/1.py::T1::t8
	def __resolve_xref_target(self, tests_dir: Path, raw_rest: str, cur_file: Path) -> tuple[str, str | Path | tuple[Path, str | None] | None]:
		# 2026-12-29
		# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
		# https://github.com/dmitry-ai/harness/issues/1270
		return XrefCallerSelector(self.__wt_path).resolve_xref_target(tests_dir, raw_rest, cur_file)
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_full_anchor()`
	# @used-by tests/1–20/5.py::T5::t11
	# @used-by tests/61–80/78.py::T78::t10
	def __run_added_cov_suite(self, tests_dir: Path, added: dict, *, dur_env: dict[str, str] | None=None) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-29
		# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
		# https://github.com/dmitry-ai/harness/issues/1270
		if 'sys.monitoring' == DiffCoverageHook.resolve_trace_backend():
			r: tuple[bool, int, dict | None, dict] = self.__run_single_pass_cov(tests_dir, added, dur_env=dur_env)
		else:
			# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
			all_tests = TestLayoutSpecification.discover_test_files(tests_dir)
			targeted, xref_closed = self.__select_preflight_tests(tests_dir, added, len(all_tests))
			if (not targeted) and all_tests:
				r = (True, 0, None, self.__uncovered_summary(added)) if xref_closed else self.__run_single_pass_cov(tests_dir, added, dur_env=dur_env)
			elif DiffCoverageHook.should_run_preflight(len(targeted), len(all_tests)):
				# 2026-12-27 "Isolate coverage preflight duration shards in WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1025
				pre_ok, pre_res, cov = self.__run_preflight_cov(tests_dir, added, targeted, dur_env=dur_env)
				r = (False, 1, pre_res, cov) if (not pre_ok) else self.__run_post_preflight(tests_dir, added, dur_env, pre_res, cov, xref_closed)
			else:
				r = self.__run_single_pass_cov(tests_dir, added, dur_env=dur_env)
		return r
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_python_suite_with_cov()`
	def __run_full_anchor(self, tests_dir: Path, added: dict, dur_env: dict[str, str] | None) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		if not added:
			# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
			res = run_parallel_tests(tests_dir, workers=self.__workers, failfast=True, env_extra=dur_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
			r: tuple[bool, int, dict | None, dict] = (bool(res.get('ok')), 1, res, {'valid': True, 'checked_functions': 0, 'uncovered': []})
		else:
			r = self.__run_added_cov_suite(tests_dir, added, dur_env=dur_env)
		return r
	# 2026-12-23 "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)": https://github.com/dmitry-ai/harness/issues/841
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeRebaseVerifier.__verify_rebased()`
	# @used-by tests/61–80/70.py::T70::t8
	# @used-by tests/61–80/78.py::T78::t4
	def __run_land_checks(self) -> tuple[dict | None, int, dict | None, dict]:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from agent_tools.tdd.diff_executability import resolve_land_test_plan
		# 2026-12-27
		# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
		# https://github.com/dmitry-ai/harness/issues/1129
		plan = resolve_land_test_plan(self.__wt_path, self.__diff_base, run_tests=self.__run_tests, no_tests_reason=self.__no_tests_reason, project_root=project_paths(self.__main_repo).root)
		if plan['blocked_error']:
			r = (self.__fail_land('no_tests_blocked', str(plan['blocked_error']), plan=plan), 0, None, plan)
		# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
		elif None is not (miss_err := self.__missing_regression_test_error(plan)):
			r = (self.__fail_land('missing_regression_test', miss_err, plan=plan), 0, None, plan)
		# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
		elif None is not (coh_err := DiffCohesionSpecification.check_worktree(self.__wt_path, self.__diff_base, {'project_root': project_paths(self.__main_repo).root})):
			r = (self.__fail_land('diff_cohesion', coh_err, plan=plan), 0, None, plan)
		else:
			eff_run, tests_dir = (bool(plan['should_run_tests']), self.__wt_path / 'tests')
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			suite_runner = LandSuiteRunner(self.__wt_path, self.__diff_base, workers=self.__workers, suite_timeout=self.__suite_timeout)
			added = DiffCoverage.find_added_production_functions(self.__wt_path, base_ref=self.__diff_base, include_working_tree=False) if eff_run and tests_dir.is_dir() else {}
			err, test_runs, test_res = self.__run_uncached_land_checks(eff_run, plan, suite_runner=suite_runner, added=added)
			r = (err, test_runs, test_res, plan)
		return r
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	def __run_post_preflight(self, tests_dir: Path, added: dict, dur_env: dict[str, str] | None, pre_res: dict, cov: dict, xref_closed: bool) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		if cov.get('valid'):
			res = run_parallel_tests(tests_dir, workers=self.__workers, failfast=True, env_extra=dur_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
			r: tuple[bool, int, dict | None, dict] = (bool(res.get('ok')), 2, res, cov)
		else:
			r = (True, 1, pre_res, cov) if xref_closed else self.__run_single_pass_cov(tests_dir, added, dur_env=dur_env)
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by tests/1–20/5.py::T5::t11
	def __run_preflight_cov(self, tests_dir: Path, added: dict, targeted: list[Path], *, dur_env: dict[str, str] | None=None) -> tuple[bool, dict, dict]:
		# 2026-12-27 "Isolate coverage preflight duration shards in WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1025
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		eff_w = max(1, min(len(targeted), int(self.__workers or 4)))
		with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
			overlay, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
			pre_env = LandSuiteRunner.compose_env_overlays(overlay, {**(dur_env or {}), PerTestDurationPlugin.SHARDS_DIR_ENV: str(Path(td) / 'pre_dur')})
			# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
			sel_mods = [TestLayoutSpecification.module_selector(m, tests_dir) for m in targeted]
			res = ParallelRunner(tests_dir, workers=eff_w, modules=sel_mods, failfast=True, env_extra=pre_env, emit_receipt=False).run()
			ok = bool(res.get('ok'))
			cov = DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool(res.get('timed_out')), targeted_modules=sel_mods)
		return (ok, res, cov)
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_tests_suite()`
	def __run_python_suite_with_cov(self, tests_dir: Path, *, suite_runner, added: dict) -> tuple[bool, int, dict | None, dict]:
		return suite_runner.run_suite(tests_dir, anchor_fn=lambda dur_env: self.__run_full_anchor(tests_dir, added, dur_env))
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by :meth:`WorktreeRebaseVerifier.__run_post_preflight()`
	def __run_single_pass_cov(self, tests_dir: Path, added: dict, *, dur_env: dict[str, str] | None=None) -> tuple[bool, int, dict, dict]:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from agent_tools.parallel_runner import run_parallel_tests
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		with tempfile.TemporaryDirectory() as td:
			overlay, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
			eff_env = LandSuiteRunner.compose_env_overlays(overlay, dur_env)
			# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
			res = run_parallel_tests(tests_dir, workers=self.__workers, failfast=True, env_extra=eff_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
			ok = bool(res.get('ok'))
			cov = DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool(res.get('timed_out')))
		return (ok, 1, res, cov)
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_uncached_land_checks()`
	def __run_tests_suite(self, eff_run: bool, *, suite_runner, added: dict) -> tuple[bool, int, dict | None, dict | None]:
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
					r = self.__run_python_suite_with_cov(tests_dir, suite_runner=suite_runner, added=added)
				else:
					# 2026-12-27
					# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
					# https://github.com/dmitry-ai/harness/issues/1129
					ok, res = self.__polyglot_test(self.__main_repo, self.__wt_path, base_ref=self.__diff_base) if None is not self.__polyglot_test else PolyglotTestRunner(self.__main_repo, self.__wt_path, base_ref=self.__diff_base).run()
					r = (ok, 1 if None is not res else 0, res, None)
			finally:
				if None is prev_land:
					os.environ.pop('HARNESS_LAND_VERIFIER', None)
				else:
					os.environ['HARNESS_LAND_VERIFIER'] = prev_land
		return r
	# 2026-12-23 "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)": https://github.com/dmitry-ai/harness/issues/841
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	def __run_uncached_land_checks(self, eff_run: bool, plan: dict, *, suite_runner, added: dict) -> tuple[dict | None, int, dict | None]:
		ok_tests, test_runs, test_res, cov_res = self.__run_tests_suite(eff_run, suite_runner=suite_runner, added=added)
		if not ok_tests:
			stage = str((test_res or {}).get('failure_stage') or 'tests')
			# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
			# 2026-12-30
			# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
			# https://github.com/dmitry-ai/harness/issues/1398
			ratchet_err = str((test_res or {}).get('error') or 'Test duration ratchet budget exceeded')
			msg = ratchet_err if stage in ('duration_ratchet', 'transient_host_contention') else ('Host state mutated during sandboxed tests' if 'host_mutation' == stage else ('Sandboxed land tests timed out' if (test_res or {}).get('timed_out') else 'Full test suite failed on rebased worktree'))
			err: dict | None = self.__fail_land(stage, msg, test_runs=test_runs, test_result=test_res, plan=plan)
		else:
			err = self.__check_diff_coverage(test_runs, test_res, plan, cov=cov_res) if eff_run else None
		return (err, test_runs, test_res)
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	def __select_preflight_tests(self, tests_dir: Path, added: dict, total_tests: int) -> tuple[list[Path], bool]:
		# 2026-12-29
		# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
		# https://github.com/dmitry-ai/harness/issues/1270
		return XrefCallerSelector(self.__wt_path).select_preflight_tests(tests_dir, added, self.__diff_base, total_tests)
	# 2026-12-30
	# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1393
	# @used-by :meth:`WorktreeRebaseVerifier.verify()`
	# @used-by tests/201–220/205.py::T205::t14
	def __verify_rebased(self) -> tuple[dict | None, int, dict | None, dict | None]:
		from agent_tools.python_integrity import verify_worktree_python_changes
		from agent_tools.xref_gate import verify_worktree_xref_changes
		proj_err = SharedNativeWorktreeSyncer.sync_if_relevant(self.__wt_path, self.__diff_base, git_exec_fn=self.__git_exec)
		if None is not proj_err:
			r: tuple[dict | None, int, dict | None, dict | None] = (self.__fail_land('shared_native_sync', proj_err), 0, None, None)
		elif (py_errs := verify_worktree_python_changes(self.__wt_path, self.__diff_base)):
			r = (self.__fail_land('python_integrity', '; '.join(py_errs[:5])), 0, None, None)
		elif (xref_errs := verify_worktree_xref_changes(self.__wt_path, self.__diff_base)):
			r = (self.__fail_land('xref_integrity', '; '.join(xref_errs[:5])), 0, None, None)
		# 2026-12-31
		# "Enforce WorktreeAtomicityVerifier in WorktreeRebaseVerifier":
		# https://github.com/dmitry-ai/harness/issues/1481
		elif (atom_errs := WorktreeAtomicityVerifier.verify(self.__wt_path, self.__diff_base, git_exec_fn=self.__git_exec, ctx={'project_root': project_paths(self.__main_repo).root})):
			r = (self.__fail_land('atomicity_integrity', '; '.join(atom_errs[:5])), 0, None, None)
		else:
			parent_err = self.__check_parent_requirement()
			r = (self.__fail_land('parent_required', parent_err), 0, None, None) if None is not parent_err else self.__run_land_checks()
		return r
	# @used-by :func:`agent_tools.worktree_flow._rebase_and_test()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by tests/161–180/180.py::T180::t4
	# @used-by tests/181–200/181.py::T181::t5
	# @used-by tests/181–200/182.py::T182::t9
	# @used-by tests/61–80/78.py::T78::t5
	# @used-by tests/61–80/78.py::T78::t6
	def verify(self) -> tuple[dict | None, int, dict | None, dict | None]:
		# 2026-12-27
		# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
		# https://github.com/dmitry-ai/harness/issues/1129
		self.__diff_base = WorktreeDiffBaseSpecification(self.__wt_path, self.__target_branch, git_exec_fn=self.__git_exec).resolve()
		reb = self.__git_exec(self.__wt_path, 'rebase', self.__diff_base)
		if 0 != reb.returncode:
			self.__git_exec(self.__wt_path, 'rebase', '--abort')
			# 2026-12-30
			# "Implement atomic TestModuleRelocator replay across worktree landings":
			# https://github.com/dmitry-ai/harness/issues/1394
			from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
			fb = BatchReplayEngine(self.__main_repo, git_exec_fn=self.__git_exec).replay_single_worktree_atomic(self.__wt_path, self.__branch, self.__diff_base)
			r: tuple[dict | None, int, dict | None, dict | None] = self.__verify_rebased() if None is fb else (self.__fail_land('rebase', reb.stderr.strip() or reb.stdout.strip()), 0, None, None)
		else:
			# 2026-12-30
			# "Add stateless SharedNativeWorktreeSyncer to worktree landing reconciliation":
			# https://github.com/dmitry-ai/harness/issues/1393
			r = self.__verify_rebased()
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	@staticmethod
	def __uncovered_summary(added: dict) -> dict:
		uncovered = [f"{rel}:{fn['name']} (L{fn.get('start_line', fn.get('lineno', 1))})" for rel, v in sorted(added.items()) for fn in v]
		return {'valid': False, 'checked_functions': len(uncovered), 'uncovered': uncovered}
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`WorktreeRebaseVerifier.__init__()`
	# @used-by tests/61–80/78.py::T78::t10
	@staticmethod
	def default_optimal_workers() -> int:
		phys = max(1, (os.cpu_count() or 4) // 2)
		return min(4, max(2, phys - 2))
