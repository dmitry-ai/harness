# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from agent_tools.git_gate import _NO_WINDOW
import ast
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`agent_tools.tdd.diff_coverage`
class DiffCoverage:
	__GENERIC_PROD_DIRS = frozenset({'', '.', 'agent_tools', 'scripts', 'src', 'tests'})
	# @used-by :meth:`DiffCoverage.__changed_test_paths()`
	# @used-by :meth:`DiffCoverage.find_added_production_functions()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths()`
	@staticmethod
	def __changed_py_files(repo_root: Path, *, base_ref: str, include_working_tree: bool) -> list[str]:
		found: set[str] = set()
		if include_working_tree:
			for args in (('diff', '--name-only', base_ref), ('ls-files', '--others', '--exclude-standard')):
				found.update((ln.strip().replace('\\', '/') for ln in DiffCoverage.__git_read(repo_root, *args).stdout.splitlines() if ln.strip()))
		else:
			found.update((ln.strip().replace('\\', '/') for ln in DiffCoverage.__git_read(repo_root, 'diff', '--name-only', f'{base_ref}..HEAD').stdout.splitlines() if ln.strip()))
		return sorted((rel for rel in found if rel.endswith('.py')))
	# @used-by :meth:`DiffCoverage.select_targeted_test_modules()`
	@staticmethod
	def __changed_test_paths(repo_root: Path, all_tests: list[Path], *, base_ref: str, include_working_tree: bool) -> list[Path]:
		changed = {(repo_root / rel).resolve() for rel in DiffCoverage.__changed_py_files(repo_root, base_ref=base_ref, include_working_tree=include_working_tree) if DiffCoverage.__is_test_py(rel)}
		return [tf for tf in all_tests if tf.resolve() in changed]
	# @used-by :meth:`DiffCoverage.parse_module_functions()`
	@staticmethod
	def __collect_ast_defs(body: list[ast.stmt], prefix: str, out: dict[str, dict[str, Any]]) -> None:
		for node in body:
			if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
				qname = f'{prefix}{node.name}'
				start_line = min([int(node.lineno), *(int(d.lineno) for d in node.decorator_list)]) if node.decorator_list else int(node.lineno)
				out[qname] = {'name': qname, 'start_line': start_line, 'end_line': int(getattr(node, 'end_lineno', node.lineno) or node.lineno)}
			elif isinstance(node, ast.ClassDef):
				DiffCoverage.__collect_ast_defs(node.body, f'{prefix}{node.name}.', out)
	# @used-by :meth:`DiffCoverage.evaluate_collected()`
	@staticmethod
	def __collect_hit_lines(cov_dir: Path) -> set[tuple[str, int]]:
		hits: set[tuple[str, int]] = set()
		for jf in sorted(cov_dir.glob('*.json')):
			try:
				for pair in json.loads(jf.read_text(encoding='utf-8')):
					if isinstance(pair, list) and 2 == len(pair):
						hits.add((str(pair[0]), int(pair[1])))
			except (OSError, ValueError):
				continue
		return hits
	# @used-by :meth:`DiffCoverage.select_targeted_test_modules()`
	@staticmethod
	def __filter_tests_by_tokens(candidates: list[Path], tokens: set[str]) -> list[Path]:
		r: list[Path] = []
		for tf in candidates:
			if any((tk in tf.stem for tk in tokens)):
				r.append(tf)
			else:
				text = tf.read_text(encoding='utf-8', errors='replace')
				if any((tk in text for tk in tokens)):
					r.append(tf)
		return r
	# @used-by :meth:`DiffCoverage.evaluate_collected()`
	@staticmethod
	def __find_uncovered(repo_root: Path, added_funcs: dict[str, list[dict[str, Any]]], hits: set[tuple[str, int]]) -> tuple[list[str], int]:
		uncovered: list[str] = []
		checked = 0
		for rel, funcs in sorted(added_funcs.items()):
			norm_f = os.path.normcase(os.path.realpath(str(repo_root / rel)))
			for fn in funcs:
				checked += 1
				if not any(((norm_f, ln) in hits for ln in range(fn['start_line'], fn['end_line'] + 1))):
					uncovered.append(f"{rel}:{fn['name']} (L{fn['start_line']})")
		return (uncovered, checked)
	# @used-by :meth:`DiffCoverage.__changed_py_files()`
	# @used-by :meth:`DiffCoverage.__git_show_text()`
	@staticmethod
	def __git_read(repo_root: Path, *args: str) -> subprocess.CompletedProcess:
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		return subprocess.run(['git', '--no-optional-locks', '-c', 'core.quotepath=false', '-C', str(repo_root), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15, creationflags=_NO_WINDOW, check=False)
	# @used-by :meth:`DiffCoverage.find_added_production_functions()`
	@staticmethod
	def __git_show_text(repo_root: Path, ref: str, rel: str) -> str:
		proc = DiffCoverage.__git_read(repo_root, 'show', f'{ref}:{rel}')
		return proc.stdout if 0 == proc.returncode else ''
	# @used-by :meth:`DiffCoverage.__changed_test_paths()`
	# @used-by :meth:`DiffCoverage.find_added_production_functions()`
	@staticmethod
	def __is_test_py(rel: str) -> bool:
		low = rel.replace('\\', '/').lower()
		name = Path(low).name
		return low.startswith('tests/') or '/tests/' in low or name.startswith('test_') or 'conftest.py' == name
	# @used-by :meth:`DiffCoverage.run_trace()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	@staticmethod
	def __pytest_argv(test_modules: list[Path], *, workers: int | None=None) -> list[str]:
		# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
		use_xdist = 1 < len(test_modules) and None is not importlib.util.find_spec('xdist') and (None is workers or 1 < workers)
		w_arg = str(workers) if None is not workers else 'auto'
		extra = ['-n', w_arg, '--dist', 'worksteal'] if use_xdist else []
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		return [sys.executable, '-m', 'pytest', '-q', '--no-header', '-o', 'addopts=', '-o', f'python_classes={TestLayoutSpecification.PYTEST_CLASSES_GLOB}', '-o', f'python_files={TestLayoutSpecification.PYTEST_FILES_GLOB}', '-p', 'no:cacheprovider', *extra, *(str(m) for m in test_modules)]
	# @used-by :meth:`DiffCoverage.enrich_tdd_check_report()`
	@staticmethod
	def __touched_git_repos(root_p: Path, turn_obj: dict[str, Any]) -> list[Path]:
		from agent_tools.git_gate import is_issue_tracked_code_repo
		from agent_tools.worktree_flow import resolve_touched_repo_file
		repos: list[Path] = []
		seen: set[str] = set()
		cands = [Path(str(tf)) for tf in (turn_obj.get('touched_files') or ()) if tf]
		cands.append(root_p)
		for cand in cands:
			resolved = cand.resolve() if cand.is_absolute() else (root_p / cand).resolve()
			hit = resolve_touched_repo_file(resolved, is_issue_tracked_code_repo)
			repo = hit[0] if None is not hit else (resolved if (resolved / '.git').exists() else None)
			if None is not repo and repo.as_posix().lower() not in seen:
				seen.add(repo.as_posix().lower())
				repos.append(repo)
		return repos
	# @used-by :func:`agent_tools.tdd.diff_coverage.enrich_tdd_check_report()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_diff_contract_executability_and_coverage_end_to_end()`
	@staticmethod
	def enrich_tdd_check_report(root_p: Path, role: str, turn_key: str, turn_obj: dict[str, Any], tdd_chk: dict[str, Any]) -> dict[str, Any]:
		repos = DiffCoverage.__touched_git_repos(root_p, turn_obj)
		uncovered: list[str] = []
		checked = 0
		for repo in repos:
			cov = DiffCoverage.verify_repo(repo)
			checked += int(cov.get('checked_functions') or 0)
			uncovered.extend(cov.get('uncovered') or ())
		cov_summary = {'valid': not uncovered, 'checked_functions': checked, 'uncovered': uncovered}
		return {'valid': bool(tdd_chk.get('verified', True)) and cov_summary['valid'], 'read_only': True, 'role': role, 'turn_key': turn_key, 'tdd_check': tdd_chk, 'diff_coverage': cov_summary, 'event_count': len(turn_obj.get('tdd_events') or ())}
	# @used-by :func:`agent_tools.tdd.diff_coverage.evaluate_collected_diff_coverage()`
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__eval_cov()`
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__fallback_cov_run()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__eval_subset_cov()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`DiffCoverage.run_trace()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_diff_executability_and_coverage()`
	@staticmethod
	def evaluate_collected(repo_root: Path, added_funcs: dict[str, list[dict[str, Any]]], cov_dir: Path, *, exit_code: int=0, timed_out: bool=False, trace_backend: str='auto', targeted_modules: list[str] | None=None) -> dict[str, Any]:
		hits = DiffCoverage.__collect_hit_lines(cov_dir)
		uncovered, checked = DiffCoverage.__find_uncovered(repo_root, added_funcs, hits)
		return {'valid': 0 == exit_code and (not uncovered), 'exit_code': exit_code, 'timed_out': timed_out, 'backend': DiffCoverageHook.resolve_trace_backend(trace_backend), 'checked_functions': checked, 'uncovered': uncovered, 'targeted_modules': list(targeted_modules or ())}
	# @used-by :func:`agent_tools.tdd.diff_coverage.find_added_production_functions()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`DiffCoverage.verify_repo()`
	# @used-by :meth:`DiffCoverage.verify_worktree()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	@staticmethod
	def find_added_production_functions(repo_root: Path, *, base_ref: str='HEAD', include_working_tree: bool=False) -> dict[str, list[dict[str, Any]]]:
		added: dict[str, list[dict[str, Any]]] = {}
		for rel in DiffCoverage.__changed_py_files(repo_root, base_ref=base_ref, include_working_tree=include_working_tree):
			if DiffCoverage.__is_test_py(rel):
				continue
			fpath = repo_root / rel
			if not fpath.is_file():
				continue
			cur_fns = DiffCoverage.parse_module_functions(fpath.read_text(encoding='utf-8', errors='replace'))
			base_fns = DiffCoverage.parse_module_functions(DiffCoverage.__git_show_text(repo_root, base_ref, rel))
			new_list = [info for name, info in cur_fns.items() if name not in base_fns]
			if new_list:
				added[rel] = new_list
		return added
	# @used-by :meth:`DiffCoverage.find_added_production_functions()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_diff_executability_and_coverage()`
	@staticmethod
	def parse_module_functions(source: str) -> dict[str, dict[str, Any]]:
		out: dict[str, dict[str, Any]] = {}
		if source.strip():
			try:
				tree = ast.parse(source)
				DiffCoverage.__collect_ast_defs(tree.body, '', out)
			except SyntaxError:
				out = {}
		return out
	# @used-by :func:`agent_tools.tdd.diff_coverage._prod_match_tokens()`
	# @used-by :meth:`DiffCoverage.select_targeted_test_modules()`
	@staticmethod
	def prod_match_tokens(changed_prod_rels: list[str]) -> set[str]:
		r: set[str] = set()
		for rel in changed_prod_rels:
			p = Path(rel)
			if p.stem and p.stem not in ('__init__', '.py'):
				r.add(p.stem)
			parent = p.parent.name
			if 3 <= len(parent) and parent not in DiffCoverage.__GENERIC_PROD_DIRS:
				r.add(parent)
		return r
	# @used-by :func:`agent_tools.tdd.diff_coverage.run_trace_diff_coverage()`
	# @used-by :meth:`DiffCoverage.verify_repo()`
	# @used-by :meth:`DiffCoverage.verify_worktree()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_04_diff_coverage_hook_overlay_strips_host_env_and_bounds_run_trace()`
	@staticmethod
	def run_trace(repo_root: Path, added_funcs: dict[str, list[dict[str, Any]]], test_modules: list[Path], *, timeout: float=240.0, trace_backend: str='auto') -> dict[str, Any]:
		timed_out = False
		with tempfile.TemporaryDirectory() as td:
			# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
			base_env = PytestWorkstealRunner.strip_host_env(os.environ)
			overlay, cov_dir = DiffCoverageHook(repo_root, added_funcs, Path(td), trace_backend=trace_backend).prepare_env_overlay(base_pythonpath=base_env.get('PYTHONPATH', ''))
			env = {**base_env, **overlay}
			req_w = max(1, min(len(test_modules), WorkerSemaphore.default_max_slots()))
			with WorkerSemaphore.slot_budget(req_w) as lease:
				try:
					exit_code = subprocess.run(DiffCoverage.__pytest_argv(test_modules, workers=int(lease.get('granted') or 1)), cwd=str(repo_root), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=_NO_WINDOW, check=False).returncode
				except subprocess.TimeoutExpired:
					timed_out = True
					exit_code = -1
			r = DiffCoverage.evaluate_collected(repo_root, added_funcs, cov_dir, exit_code=exit_code, timed_out=timed_out, trace_backend=trace_backend, targeted_modules=[m.name for m in test_modules])
		return r
	# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
	# @used-by :func:`agent_tools.tdd.diff_coverage.select_targeted_test_modules()`
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__fallback_cov_run()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__related_test_stems()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__select_preflight_tests()`
	# @used-by :meth:`DiffCoverage.verify_repo()`
	# @used-by :meth:`DiffCoverage.verify_worktree()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_tdd_diff_contract_coverage_and_executability()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_05_diff_coverage_select_targeted_test_modules_finds_tests_live_modules()`
	@staticmethod
	def select_targeted_test_modules(repo_root: Path, changed_prod_rels: list[str], *, base_ref: str='HEAD', include_working_tree: bool=False) -> list[Path]:
		tests_dir = repo_root / 'tests'
		if not tests_dir.is_dir():
			r: list[Path] = []
		else:
			# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
			all_tests = TestLayoutSpecification.discover_test_files(tests_dir, include_live=True)
			if 5 >= len(all_tests):
				r = all_tests
			else:
				direct = DiffCoverage.__changed_test_paths(repo_root, all_tests, base_ref=base_ref, include_working_tree=include_working_tree)
				tokens = DiffCoverage.prod_match_tokens(changed_prod_rels)
				if not direct:
					r = DiffCoverage.__filter_tests_by_tokens(all_tests, tokens)
				else:
					narrowed = DiffCoverage.__filter_tests_by_tokens(direct, tokens) if 5 < len(direct) else direct
					r = narrowed or direct
		return r
	# @used-by :func:`agent_tools.tdd.diff_coverage.verify_repo_diff_coverage()`
	# @used-by :meth:`DiffCoverage.enrich_tdd_check_report()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_diff_contract_executability_and_coverage_end_to_end()`
	@staticmethod
	def verify_repo(repo_root: Path, *, base_ref: str='HEAD') -> dict[str, Any]:
		added = DiffCoverage.find_added_production_functions(repo_root, base_ref=base_ref, include_working_tree=True)
		if not added:
			r: dict[str, Any] = {'valid': True, 'checked_functions': 0, 'uncovered': [], 'targeted_modules': []}
		else:
			mods = DiffCoverage.select_targeted_test_modules(repo_root, list(added), base_ref=base_ref, include_working_tree=True)
			r = DiffCoverage.run_trace(repo_root, added, mods) if mods else {'valid': False, 'checked_functions': sum((len(v) for v in added.values())), 'uncovered': [f"{rel}:{fn['name']} (L{fn['start_line']})" for rel, v in sorted(added.items()) for fn in v], 'targeted_modules': []}
		return r
	# @used-by :func:`agent_tools.tdd.diff_coverage.verify_worktree_diff_coverage()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_diff_contract_executability_and_coverage_end_to_end()`
	@staticmethod
	def verify_worktree(wt_path: Path, target_branch: str) -> dict[str, Any]:
		added = DiffCoverage.find_added_production_functions(wt_path, base_ref=target_branch, include_working_tree=False)
		if not added:
			r: dict[str, Any] = {'valid': True, 'checked_functions': 0, 'uncovered': [], 'targeted_modules': []}
		else:
			mods = DiffCoverage.select_targeted_test_modules(wt_path, list(added), base_ref=target_branch, include_working_tree=False)
			r = DiffCoverage.run_trace(wt_path, added, mods) if mods else {'valid': False, 'checked_functions': sum((len(v) for v in added.values())), 'uncovered': [f"{rel}:{fn['name']} (L{fn['start_line']})" for rel, v in sorted(added.items()) for fn in v], 'targeted_modules': []}
		return r
