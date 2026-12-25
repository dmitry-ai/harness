# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.PolyglotTestRunner import PolyglotTestRunner
# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.lib.worktree import dfh_fail_land, dfh_git_exec
from agent_tools.path_registry import project_paths
import os
import re
import tempfile
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
class WorktreeRebaseVerifier:
	__MAX_XREF_FILES = 64
	__XREF_LINE_RE = re.compile(r'^\s*#\s*@used-by\s+(.+?)\s*$', re.M)
	# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
	__XREF_ROLE_RE = re.compile(r'^:(class|func|meth|mod):`?([A-Za-z0-9_.\u2013-]+)')
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :func:`agent_tools.worktree_flow._rebase_and_test()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_wrv_cov_scoping()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__run_optimistic_loop()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_git.DfHarnessS11Wave2CCovGitTests.test_worktree_lock_finder_rebase_and_removal_guard()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_03_worktree_land_cli_defaults_record_impact_false_and_routes_suite_timeout()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_03_worktree_rebase_verifier_single_pass_diff_coverage_and_timings()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_03_worktree_rebase_verifier_preflight_fails_fast_on_uncovered_diff_without_full_suite()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_04_worktree_rebase_verifier_runs_full_suite_without_diff_coverage_overlay_after_preflight_passes()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_05_preflight_uses_parallel_runner_semaphore_and_unittest_fallback()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_06_transitive_two_hop_xref_and_non_xref_repo_fallback()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_07_mod_role_external_runner_tags_and_preflight_fanout_cap()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_08_multi_seed_self_mod_decorated_local_and_symbol_precise_prod_edges()`
	def __init__(self, main_repo: Path, wt_path: Path, branch: str, target_branch: str, *, run_tests: bool, workers: int | None, no_tests_reason: str | None=None, git_exec_fn=None, polyglot_test_fn=None, force_full_anchor: bool=False, impact_index_path: Path | None=None, record_impact: bool=False, suite_timeout: float | None=None, no_module_cache: bool=False) -> None:
		self.__main_repo, self.__wt_path = (main_repo, wt_path)
		self.__branch, self.__target_branch = (branch, target_branch)
		self.__run_tests, self.__workers, self.__no_tests_reason = (run_tests, workers, no_tests_reason)
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
		self.__polyglot_test = polyglot_test_fn
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		self.__force_full_anchor, self.__record_impact = (bool(force_full_anchor), bool(record_impact))
		self.__impact_index_path, self.__suite_timeout = (impact_index_path, suite_timeout)
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		self.__no_module_cache = bool(no_module_cache) or ('1' == os.environ.get('HARNESS_NO_MODULE_CACHE'))
	# @used-by :meth:`WorktreeRebaseVerifier.__run_uncached_land_checks()`
	def __check_diff_coverage(self, test_runs: int, test_res: dict | None, plan: dict | None, *, cov: dict | None=None) -> dict | None:
		from agent_tools.doc5_replay_audit import verify_worktree_answer_gate_corpus
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		if None is not cov and (not cov.get('valid')):
			joined = ', '.join(cov.get('uncovered', ())[:8])
			cov_msg = f'Diff coverage timed out with uncovered functions: {joined}' if cov.get('timed_out') else f'Uncovered newly added production functions: {joined}'
			r: dict | None = self.__fail_land('diff_coverage', cov_msg, test_runs=test_runs, test_result=test_res, plan=plan)
		else:
			corpus = verify_worktree_answer_gate_corpus(self.__wt_path, self.__target_branch)
			bad = ', '.join([*(corpus.get('false_positives') or ()), *(corpus.get('false_negatives') or ())][:8]) or str(corpus.get('error') or 'corpus regression')
			r = None if corpus.get('valid') else self.__fail_land('answer_gate_corpus', f'Answer-gate feature-turn corpus regression: {bad}', test_runs=test_runs, test_result=test_res, plan=plan)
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
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__process_xref_node()`
	def __collect_node_tags(self, cur: Path, seed_line: int | None, sym: str | None) -> list[str]:
		lines = cur.read_text(encoding='utf-8', errors='replace').splitlines()
		if None is not seed_line:
			r = WorktreeRebaseVerifier.__extract_header_tags(lines, seed_line)
		elif None is not sym:
			r = WorktreeRebaseVerifier.__extract_local_symbol_tags(lines, sym)
		else:
			r = WorktreeRebaseVerifier.__XREF_LINE_RE.findall('\n'.join(lines))
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__process_xref_node()`
	def __dispatch_xref_tags(self, tests_dir: Path, cur: Path, tags: list[str], hits: dict[Path, Path], queue: list[tuple[Path, int | None, str | None]]) -> bool:
		closed = bool(tags)
		for raw in tags:
			kind, target = self.__resolve_xref_target(tests_dir, raw, cur)
			if 'test' == kind and isinstance(target, Path):
				hits[target.resolve()] = target
			elif 'prod' == kind and isinstance(target, tuple):
				queue.append((target[0], None, target[1]))
			elif 'local' == kind and isinstance(target, str):
				queue.append((cur, None, target))
			elif 'unresolved' == kind:
				closed = False
		return closed
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__collect_node_tags()`
	# @used-by :meth:`WorktreeRebaseVerifier.__extract_local_symbol_tags()`
	@staticmethod
	def __extract_header_tags(lines: list[str], start_line: int) -> list[str]:
		tags: list[str] = []
		idx = start_line - 2
		while 0 <= idx and (not lines[idx].strip() or lines[idx].lstrip().startswith(('#', '@'))):
			if lines[idx].lstrip().startswith('#'):
				m = WorktreeRebaseVerifier.__XREF_LINE_RE.match(lines[idx])
				if None is not m:
					tags.append(m.group(1))
			idx -= 1
		return tags
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__collect_node_tags()`
	@staticmethod
	def __extract_local_symbol_tags(lines: list[str], sym: str) -> list[str]:
		pat = re.compile(rf'^\s*(?:async\s+)?(?:def|class)\s+{re.escape(sym)}\b')
		tags: list[str] = []
		for idx, line in enumerate(lines, start=1):
			if None is not pat.match(line):
				tags.extend(WorktreeRebaseVerifier.__extract_header_tags(lines, idx))
		return tags
	# @used-by :meth:`WorktreeRebaseVerifier.__check_diff_coverage()`
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`WorktreeRebaseVerifier.__run_uncached_land_checks()`
	# @used-by :meth:`WorktreeRebaseVerifier.verify()`
	def __fail_land(self, stage: str, error: str, *, test_runs: int=0, test_result: dict | None=None, plan: dict | None=None) -> dict:
		return dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, stage, error, test_runs=test_runs, test_result=test_result, plan=plan)
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__resolve_sphinx_target()`
	def __find_prod_module(self, parts: list[str]) -> Path | None:
		r: Path | None = None
		for base in (self.__wt_path / 'scripts', self.__wt_path / 'src', self.__wt_path):
			hit = next((p for k in range(len(parts), 0, -1) for p in (base / ('/'.join(parts[:k]) + '.py'), base / '/'.join(parts[:k]) / '__init__.py') if p.is_file()), None)
			if None is not hit:
				r = hit
				break
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__walk_xref_callers()`
	def __process_xref_node(self, tests_dir: Path, node: tuple[Path, int | None, str | None], seen_files: set[Path], seen_syms: set[tuple[Path, str]], hits: dict[Path, Path], queue: list[tuple[Path, int | None, str | None]]) -> bool:
		cur, seed_line, sym = node
		ok = True
		if cur.is_file():
			res_p = cur.resolve()
			if None is not sym:
				if (res_p, sym) not in seen_syms:
					seen_syms.add((res_p, sym))
					ok = self.__dispatch_xref_tags(tests_dir, cur, self.__collect_node_tags(cur, None, sym), hits, queue)
			elif None is not seed_line:
				ok = self.__dispatch_xref_tags(tests_dir, cur, self.__collect_node_tags(cur, seed_line, None), hits, queue)
			elif res_p not in seen_files:
				seen_files.add(res_p)
				ok = self.__dispatch_xref_tags(tests_dir, cur, self.__collect_node_tags(cur, None, None), hits, queue)
		return ok
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeRebaseVerifier.__resolve_xref_target()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
	def __resolve_sphinx_target(self, tests_dir: Path, role: str, parts: list[str], cur_file: Path) -> tuple[str, str | Path | tuple[Path, str | None] | None]:
		head = parts[0]
		if 'unittest' == head:
			r: tuple[str, str | Path | tuple[Path, str | None] | None] = ('ignore', None)
		elif None is not (hit_t := TestLayoutSpecification.resolve_xref_test_target(tests_dir, parts)):
			r = ('test', hit_t)
		elif 'mod' != role and (1 == len(parts) or head == cur_file.stem):
			r = ('local', parts[-1])
		else:
			hit = self.__find_prod_module(parts)
			if None is hit or ('mod' == role and hit.resolve() == cur_file.resolve()):
				r = ('unresolved', None)
			else:
				r = ('prod', (hit, None if 'mod' == role else parts[-1]))
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__dispatch_xref_tags()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	def __resolve_xref_target(self, tests_dir: Path, raw_rest: str, cur_file: Path) -> tuple[str, str | Path | tuple[Path, str | None] | None]:
		if 'unused' == raw_rest:
			r: tuple[str, str | Path | tuple[Path, str | None] | None] = ('ignore', None)
		else:
			m = WorktreeRebaseVerifier.__XREF_ROLE_RE.match(raw_rest)
			parts = [p for p in m.group(2).split('.') if p] if None is not m else []
			r = self.__resolve_sphinx_target(tests_dir, m.group(1), parts, cur_file) if None is not m and parts else ('unresolved', None)
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_wrv_cov_scoping()`
	# @used-by :meth:`WorktreeRebaseVerifier.__run_full_anchor()`
	def __run_added_cov_suite(self, tests_dir: Path, added: dict, timings_path: Path | None, *, impact_env: dict[str, str] | None=None, modules: list[str] | None=None) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		all_tests = TestLayoutSpecification.discover_test_files(tests_dir)
		targeted, xref_closed, has_tier2 = self.__select_preflight_tests(tests_dir, added, len(all_tests))
		cov_mods = (sorted({*modules, *(TestLayoutSpecification.module_selector(p, tests_dir) for p in targeted)}) if None is not modules else None) if xref_closed else None
		if (not targeted) and all_tests:
			r: tuple[bool, int, dict | None, dict] = (True, 0, None, self.__uncovered_summary(added)) if (xref_closed and (not has_tier2)) else self.__run_single_pass_cov(tests_dir, added, timings_path, impact_env=impact_env, modules=cov_mods)
		elif DiffCoverageHook.should_run_preflight(len(targeted), len(all_tests)):
			pre_ok, pre_res, cov = self.__run_preflight_cov(tests_dir, added, targeted)
			r = (False, 1, pre_res, cov) if (not pre_ok) else self.__run_post_preflight(tests_dir, added, timings_path, impact_env, modules, pre_res, cov, xref_closed, has_tier2)
		else:
			r = self.__run_single_pass_cov(tests_dir, added, timings_path, impact_env=impact_env, modules=cov_mods)
		return r
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`WorktreeRebaseVerifier.__run_python_suite_with_cov()`
	def __run_full_anchor(self, tests_dir: Path, added: dict, timings_path: Path | None, impact_env: dict[str, str] | None, *, modules: list[str] | None=None) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		if not added:
			# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
			res = run_parallel_tests(tests_dir, workers=self.__workers, modules=modules, failfast=True, timings_file=timings_path, env_extra=impact_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
			r: tuple[bool, int, dict | None, dict] = (bool(res.get('ok')), 1, res, {'valid': True, 'checked_functions': 0, 'uncovered': []})
		else:
			r = self.__run_added_cov_suite(tests_dir, added, timings_path, impact_env=impact_env, modules=modules)
		return r
	# 2026-12-23 "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)": https://github.com/dmitry-ai/harness/issues/841
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeRebaseVerifier.verify()`
	def __run_land_checks(self) -> tuple[dict | None, int, dict | None, dict]:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
		from agent_tools.tdd.diff_executability import resolve_land_test_plan
		plan = resolve_land_test_plan(self.__wt_path, self.__target_branch, run_tests=self.__run_tests, no_tests_reason=self.__no_tests_reason, project_root=project_paths(self.__main_repo).root)
		if plan['blocked_error']:
			r = (self.__fail_land('no_tests_blocked', str(plan['blocked_error']), plan=plan), 0, None, plan)
		else:
			eff_run, tests_dir = (bool(plan['should_run_tests']), self.__wt_path / 'tests')
			# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
			# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
			suite_runner = LandSuiteRunner(self.__main_repo, self.__wt_path, self.__target_branch, workers=self.__workers, force_full_anchor=self.__force_full_anchor, impact_index_path=self.__impact_index_path, record_impact=self.__record_impact, suite_timeout=self.__suite_timeout, no_module_cache=self.__no_module_cache)
			added = DiffCoverage.find_added_production_functions(self.__wt_path, base_ref=self.__target_branch, include_working_tree=False) if eff_run and tests_dir.is_dir() else {}
			xref_mods = [p.relative_to(tests_dir).as_posix() for p in self.__walk_xref_callers(tests_dir, added, max_tests=32)[0]] if added else []
			sel = suite_runner.select_plan(xref_test_modules=xref_mods) if eff_run and tests_dir.is_dir() else None
			s_tier = 'tier1_subset' if None is not sel and 'impact_subset' == sel.mode else 'tier1_full'
			run_cb = lambda: self.__run_uncached_land_checks(eff_run, plan, suite_runner=suite_runner, selection=sel, added=added)
			err, test_runs, test_res = run_cb() if self.__no_module_cache else Phase1VerificationCache(self.__main_repo).verify_or_run(self.__wt_path, self.__target_branch, plan, eff_run=eff_run, suite_tier=s_tier, selection_sha256=sel.impact_proof_sha256 if None is not sel else '', run_fn=run_cb)
			r = (err, test_runs, test_res, plan)
		return r
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	def __run_post_preflight(self, tests_dir: Path, added: dict, timings_path: Path | None, impact_env: dict[str, str] | None, modules: list[str] | None, pre_res: dict, cov: dict, xref_closed: bool, has_tier2: bool) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		if cov.get('valid') or (xref_closed and has_tier2):
			if None is not modules and 0 == len(modules):
				r: tuple[bool, int, dict | None, dict] = (True, 1, pre_res, cov)
			else:
				res = run_parallel_tests(tests_dir, workers=self.__workers, modules=modules, failfast=True, timings_file=timings_path, env_extra=impact_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
				r = (bool(res.get('ok')), 2, res, cov)
		else:
			r = (True, 1, pre_res, cov) if xref_closed else self.__run_single_pass_cov(tests_dir, added, timings_path, impact_env=impact_env, modules=None)
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	def __run_preflight_cov(self, tests_dir: Path, added: dict, targeted: list[Path]) -> tuple[bool, dict, dict]:
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		eff_w = max(1, min(len(targeted), int(self.__workers or 4)))
		with tempfile.TemporaryDirectory() as td:
			overlay, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
			# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
			sel_mods = [TestLayoutSpecification.module_selector(m, tests_dir) for m in targeted]
			res = ParallelRunner(tests_dir, workers=eff_w, modules=sel_mods, failfast=True, env_extra=overlay, emit_receipt=False).run()
			ok = bool(res.get('ok'))
			cov = DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool(res.get('timed_out')), targeted_modules=sel_mods)
		return (ok, res, cov)
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeRebaseVerifier.__run_tests_suite()`
	def __run_python_suite_with_cov(self, tests_dir: Path, *, suite_runner, selection, added: dict, plan: dict) -> tuple[bool, int, dict | None, dict]:
		data_dir = project_paths(self.__main_repo).data_dir
		timings_path = data_dir / 'test-timings.json' if data_dir.is_dir() else None
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		with tempfile.TemporaryDirectory() as td:
			order_tp: Path | None = None
			if None is not timings_path and timings_path.is_file():
				order_tp = Path(td) / 'order-timings.json'
				order_tp.write_bytes(timings_path.read_bytes())
			r = suite_runner.run_suite(tests_dir, selection=selection, added=added, timings_path=timings_path, plan=plan, anchor_fn=lambda imp_env, mods=None: self.__run_full_anchor(tests_dir, added, order_tp, imp_env, modules=mods))
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by :meth:`WorktreeRebaseVerifier.__run_post_preflight()`
	def __run_single_pass_cov(self, tests_dir: Path, added: dict, timings_path: Path | None, *, impact_env: dict[str, str] | None=None, modules: list[str] | None=None) -> tuple[bool, int, dict, dict]:
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from agent_tools.parallel_runner import run_parallel_tests
		# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
		if None is not modules and 0 == len(modules):
			r: tuple[bool, int, dict, dict] = (True, 0, {'duration_seconds': 0.0, 'exit_code': 0, 'module_durations': {}, 'ok': True, 'passed_modules': 0, 'total_modules': 0, 'total_tests': 0, 'valid': True}, self.__uncovered_summary(added))
		else:
			base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
			with tempfile.TemporaryDirectory() as td:
				overlay, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
				eff_env = LandSuiteRunner.compose_env_overlays(overlay, impact_env)
				# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
				res = run_parallel_tests(tests_dir, workers=self.__workers, modules=modules, failfast=True, timings_file=timings_path, env_extra=eff_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
				ok = bool(res.get('ok'))
				cov = DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool(res.get('timed_out')))
			r = (ok, 1, res, cov)
		return r
	# @used-by :meth:`WorktreeRebaseVerifier.__run_uncached_land_checks()`
	def __run_tests_suite(self, eff_run: bool, *, suite_runner, selection, added: dict, plan: dict) -> tuple[bool, int, dict | None, dict | None]:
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
					r = self.__run_python_suite_with_cov(tests_dir, suite_runner=suite_runner, selection=selection, added=added, plan=plan)
				else:
					ok, res = self.__polyglot_test(self.__main_repo, self.__wt_path, base_ref=self.__target_branch) if None is not self.__polyglot_test else PolyglotTestRunner(self.__main_repo, self.__wt_path, base_ref=self.__target_branch).run()
					r = (ok, 1 if None is not res else 0, res, None)
			finally:
				if None is prev_land:
					os.environ.pop('HARNESS_LAND_VERIFIER', None)
				else:
					os.environ['HARNESS_LAND_VERIFIER'] = prev_land
		return r
	# 2026-12-23 "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)": https://github.com/dmitry-ai/harness/issues/841
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	def __run_uncached_land_checks(self, eff_run: bool, plan: dict, *, suite_runner, selection, added: dict) -> tuple[dict | None, int, dict | None]:
		ok_tests, test_runs, test_res, cov_res = self.__run_tests_suite(eff_run, suite_runner=suite_runner, selection=selection, added=added, plan=plan)
		if not ok_tests:
			stage = str((test_res or {}).get('failure_stage') or 'tests')
			# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
			ratchet_err = str((test_res or {}).get('error') or 'Test duration ratchet budget exceeded')
			msg = ratchet_err if 'duration_ratchet' == stage else ('Host state mutated during sandboxed tests' if 'host_mutation' == stage else ('Sandboxed land tests timed out' if (test_res or {}).get('timed_out') else 'Full test suite failed on rebased worktree'))
			err: dict | None = self.__fail_land(stage, msg, test_runs=test_runs, test_result=test_res, plan=plan)
		else:
			err = self.__check_diff_coverage(test_runs, test_res, plan, cov=cov_res) if eff_run else None
		return (err, test_runs, test_res)
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	def __select_preflight_tests(self, tests_dir: Path, added: dict, total_tests: int) -> tuple[list[Path], bool, bool]:
		t_root = tests_dir.resolve()
		raw_sel = DiffCoverage.select_targeted_test_modules(self.__wt_path, list(added), base_ref=self.__target_branch, include_working_tree=False)
		xref_tests, xref_closed = self.__walk_xref_callers(tests_dir, added, max_tests=max(1, min(32, total_tests // 4)))
		found, has_tier2 = ({}, False)
		for cand in (*raw_sel, *xref_tests):
			# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
			if not TestLayoutSpecification.is_live_test_path(cand, t_root):
				found.setdefault(cand.resolve(), cand)
			else:
				has_tier2 = True
		return (sorted(found.values()), xref_closed, has_tier2)
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by :meth:`WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_07_mod_role_external_runner_tags_and_preflight_fanout_cap()`
	@staticmethod
	def __uncovered_summary(added: dict) -> dict:
		uncovered = [f"{rel}:{fn['name']} (L{fn.get('start_line', fn.get('lineno', 1))})" for rel, v in sorted(added.items()) for fn in v]
		return {'valid': False, 'checked_functions': len(uncovered), 'uncovered': uncovered}
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`WorktreeRebaseVerifier.__select_preflight_tests()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_07_mod_role_external_runner_tags_and_preflight_fanout_cap()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_08_multi_seed_self_mod_decorated_local_and_symbol_precise_prod_edges()`
	def __walk_xref_callers(self, tests_dir: Path, added: dict, *, max_tests: int) -> tuple[list[Path], bool]:
		queue: list[tuple[Path, int | None, str | None]] = [(self.__wt_path / rel, int(fn.get('start_line', fn.get('lineno', 1))), None) for rel, funcs in sorted(added.items()) for fn in funcs]
		seen_files: set[Path] = set()
		seen_syms: set[tuple[Path, str]] = set()
		hits: dict[Path, Path] = {}
		closed = True
		while queue and len(hits) <= max_tests and len(seen_files) + len(seen_syms) < WorktreeRebaseVerifier.__MAX_XREF_FILES:
			closed = self.__process_xref_node(tests_dir, queue.pop(0), seen_files, seen_syms, hits, queue) and closed
		if len(hits) > max_tests or len(seen_files) + len(seen_syms) >= WorktreeRebaseVerifier.__MAX_XREF_FILES:
			closed = False
		return (sorted(hits.values()), closed)
	# @used-by :func:`agent_tools.worktree_flow._rebase_and_test()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__run_optimistic_loop()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_git.DfHarnessS11Wave2CCovGitTests.test_worktree_lock_finder_rebase_and_removal_guard()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_03_worktree_rebase_verifier_single_pass_diff_coverage_and_timings()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_03_worktree_rebase_verifier_preflight_fails_fast_on_uncovered_diff_without_full_suite()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_04_worktree_rebase_verifier_runs_full_suite_without_diff_coverage_overlay_after_preflight_passes()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_05_preflight_uses_parallel_runner_semaphore_and_unittest_fallback()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_06_transitive_two_hop_xref_and_non_xref_repo_fallback()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_08_multi_seed_self_mod_decorated_local_and_symbol_precise_prod_edges()`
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
