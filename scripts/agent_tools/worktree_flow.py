# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Core.lib.text.trim import df_trim_text_left
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
from Df.Harness.Git.WorktreeCleaner import WorktreeCleaner
from Df.Harness.Git.WorktreeCreator import WorktreeCreator
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Git.WorktreePathResolver import WorktreePathResolver
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Git.WorktreeStatusInspector import WorktreeStatusInspector
from Df.Harness.lib.worktree import dfh_attach_land_telemetry, dfh_fail_land, dfh_git_config_file, dfh_git_exec
from . import polyglot_land, worktree_guard
from .git_gate import GitRepoGate
from .git_ignore import ensure_worktree_dir_ignored
from .path_registry import project_paths
import json
import subprocess
LAND_STAGE_POLICIES: dict[str, str] = {
	'diff_coverage': 'executable_only',
	'ff_merge': 'always',
	'polyglot_tests': 'executable_only',
	'post_land_health': 'executable_only',
	'push': 'always',
	'python_integrity': 'always',
	'rebase': 'always',
	'snapshot_canary': 'executable_only',
	'snapshot_promote': 'always',
	'tag': 'always',
	'tests': 'executable_only',
	'worktree_cleanup': 'always',
	'xref_integrity': 'always',
}
# @used-by unused
def _apply_porcelain_line(cur: dict, line: str) -> None:
	if line.startswith('worktree '):
		cur['path'] = Path(line[9:].strip()).resolve().as_posix()
	elif line.startswith('HEAD '):
		cur['head'] = line[5:].strip()
	elif line.startswith('branch '):
		cur['branch'] = str(df_trim_text_left(line[7:].strip(), 'refs/heads/'))
	elif 'detached' == line:
		cur['detached'] = True
# @used-by unused
def _attach_land_telemetry(result: dict, plan: dict | None) -> dict:
	return dfh_attach_land_telemetry(result, plan)
# @used-by :func:`_dispatch_single_with_budget()`
# @used-by :func:`worktree_land()`
def _current_branch(repo: Path) -> str:
	proc = GitRepoGate(repo).run_read(['rev-parse', '--abbrev-ref', 'HEAD'], check=False)
	return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
# 2026-12-29
# "Expose resumable cooperative worktree-land CLI ticket options":
# https://github.com/dmitry-ai/harness/issues/1273
# @used-by :func:`dispatch_worktree_land()`
def _dispatch_single_with_budget(worktree: Path, kw: dict) -> dict:
	from .worktree_land_flow import execute_worktree_land_opts
	wt_path = Path(worktree).resolve()
	if not is_linked_worktree(wt_path):
		raise ValueError(f'Not a linked git worktree: {wt_path}')
	main_repo = GitRepoGate(wt_path).main_repo()
	ensure_worktree_dir_ignored(project_paths(main_repo).data_dir / 'repo-leases')
	return execute_worktree_land_opts(main_repo, wt_path, _current_branch(wt_path), _runtime_land_opts(kw))
# @used-by unused
def _fail_land(main_repo: Path, wt_path: Path, branch: str, stage: str, error: str, *, test_runs: int=0, test_result: dict | None=None, plan: dict | None=None) -> dict:
	return dfh_fail_land(main_repo, wt_path, branch, stage, error, test_runs=test_runs, test_result=test_result, plan=plan)
# 2026-12-29
# "Expose resumable cooperative worktree-land CLI ticket options":
# https://github.com/dmitry-ai/harness/issues/1273
# @used-by :func:`_resolve_wait_ticket_repo()`
def _find_ticket_repo(base: Path, ticket_id: str) -> tuple[Path, Path] | None:
	r: tuple[Path, Path] | None = None
	for anc in (base, *base.parents):
		ldir = anc / 'ꘖ/data/repo-leases'
		if ldir.is_dir():
			hit = next(ldir.glob(f'*-tickets/{ticket_id}.json'), None)
			if None is not hit:
				try:
					raw = json.loads(hit.read_text(encoding='utf-8'))
					if isinstance(raw, dict) and raw.get('repo'):
						r = (Path(str(raw['repo'])).resolve(), ldir)
						break
				except (OSError, ValueError):
					pass
	return r
# @used-by :func:`_merge_and_finalize()`
# @used-by :func:`_rebase_and_test()`
# @used-by :func:`_runtime_land_opts()`
# @used-by :func:`worktree_begin()`
# @used-by :func:`worktree_cleanup()`
# @used-by :func:`worktree_land()`
# @used-by :func:`worktree_land_batch()`
# @used-by tests/61–80/78.py::T78::t7
# @used-by tests/61–80/78.py::T78::t8
def _git_exec(repo: Path, *args: str) -> subprocess.CompletedProcess:
	return dfh_git_exec(repo, *args)
# @used-by unused
def _merge_and_finalize(main_repo: Path, wt_path: Path, branch: str, target_branch: str, *, run_tests: bool=True, push: bool, remove: bool, test_runs: int, test_res: dict | None, post_merge_fn, promote_snapshot: bool | None=None, snapshot_store: Path | None=None, tag: bool=False, plan: dict | None=None) -> dict:
	return WorktreeMerger(main_repo, wt_path, branch, target_branch, run_tests=run_tests, push=push, remove=remove, test_runs=test_runs, test_res=test_res, post_merge_fn=post_merge_fn, promote_snapshot=promote_snapshot, snapshot_store=snapshot_store, tag=tag, plan=plan, git_exec_fn=_git_exec, cleanup_fn=worktree_cleanup, health_fn=polyglot_land.run_repo_health_check).merge()
# @used-by unused
def _rebase_and_test(main_repo: Path, wt_path: Path, branch: str, target_branch: str, *, run_tests: bool, workers: int | None, no_tests_reason: str | None=None) -> tuple[dict | None, int, dict | None, dict | None]:
	return WorktreeRebaseVerifier(main_repo, wt_path, branch, target_branch, run_tests=run_tests, workers=workers, no_tests_reason=no_tests_reason, git_exec_fn=_git_exec, polyglot_test_fn=polyglot_land.run_polyglot_land_tests).verify()
# 2026-12-29
# "Expose resumable cooperative worktree-land CLI ticket options":
# https://github.com/dmitry-ai/harness/issues/1273
# @used-by :func:`dispatch_worktree_land()`
def _resolve_wait_ticket_repo(args, wts: list[Path], ticket_id: str) -> tuple[Path, Path | None]:
	raw_repo = getattr(args, 'repo', None)
	if None is not raw_repo:
		p = Path(raw_repo).resolve()
		repo = GitRepoGate(p).main_repo() if (p / '.git').exists() else p
		r: tuple[Path, Path | None] = (repo, project_paths(repo).data_dir / 'repo-leases')
	elif wts and (Path(wts[0]).resolve() / '.git').exists():
		repo = GitRepoGate(Path(wts[0]).resolve()).main_repo()
		r = (repo, project_paths(repo).data_dir / 'repo-leases')
	else:
		probe = Path(wts[0]).resolve() if wts else Path.cwd().resolve()
		found = _find_ticket_repo(probe, ticket_id)
		if None is not found:
			r = found
		elif (probe / '.git').exists():
			repo = GitRepoGate(probe).main_repo()
			r = (repo, project_paths(repo).data_dir / 'repo-leases')
		else:
			raise ValueError(f'Cannot resolve repository for --wait-ticket {ticket_id}; pass --repo <path>')
	return r
# 2026-12-29
# "Expose resumable cooperative worktree-land CLI ticket options":
# https://github.com/dmitry-ai/harness/issues/1273
# @used-by :func:`_dispatch_single_with_budget()`
# @used-by :func:`dispatch_worktree_land()`
def _runtime_land_opts(kw: dict) -> dict:
	return {'cleanup_fn': worktree_cleanup, 'git_exec_fn': _git_exec, 'health_fn': polyglot_land.run_repo_health_check, 'leases_dir': None, 'polyglot_test_fn': polyglot_land.run_polyglot_land_tests, 'post_merge_fn': None, 'promote_snapshot': None, 'snapshot_store': None, **kw}
# 2026-12-31
# "Expose explicit --batch flag on worktree-land CLI": https://github.com/dmitry-ai/harness/issues/1558
# @used-by :func:`dispatch_worktree_land()`
def _validate_land_args(args, wts: list[Path], wt_id: str) -> None:
	if bool(getattr(args, 'keep', False)) and bool(getattr(args, 'remove', False)):
		raise ValueError('Cannot combine --keep and --remove in worktree-land')
	if bool(getattr(args, 'batch', False)):
		if wt_id:
			raise ValueError('Cannot combine --batch and --wait-ticket in worktree-land')
		if 2 > len(wts):
			raise ValueError('worktree-land --batch requires at least two worktree paths')
# 2026-12-29
# "Expose resumable cooperative worktree-land CLI ticket options":
# https://github.com/dmitry-ai/harness/issues/1273
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_worktree_land()`
# @used-by tests/121–140/139.py::T139::t13
# @used-by tests/121–140/139.py::T139::t14
# @used-by tests/121–140/139.py::T139::t15
# @used-by tests/201–220/208.py::T208::t10
def dispatch_worktree_land(args) -> dict:
	from .worktree_land_flow import execute_wait_ticket
	raw = getattr(args, 'worktree', None)
	wts = [Path(w) for w in raw] if isinstance(raw, (list, tuple)) else ([Path(raw)] if None is not raw else [])
	kw = {'no_tests_reason': args.no_tests_reason, 'owner': args.owner, 'push': bool(args.push), 'record_impact': bool(getattr(args, 'record_impact', False)), 'remove': not bool(args.keep), 'run_tests': not args.no_tests, 'suite_timeout': getattr(args, 'suite_timeout', None), 'tag': bool(args.tag), 'target_branch': args.target, 'wait_timeout': args.timeout, 'workers': args.workers}
	budget, wt_id = (getattr(args, 'shell_wait_budget', None), str(getattr(args, 'wait_ticket', None) or '').strip())
	# 2026-12-31
	# "Expose explicit --batch flag on worktree-land CLI":
	# https://github.com/dmitry-ai/harness/issues/1558
	_validate_land_args(args, wts, wt_id)
	if wt_id:
		repo, ldir = _resolve_wait_ticket_repo(args, wts, wt_id)
		r = execute_wait_ticket(repo, wt_id, _runtime_land_opts({**kw, 'leases_dir': ldir, 'shell_wait_budget': budget}))
	elif not wts:
		raise ValueError('worktree-land requires at least one worktree path unless --wait-ticket is specified')
	elif 1 == len(wts):
		r = _dispatch_single_with_budget(wts[0], {**kw, 'shell_wait_budget': budget}) if None is not budget else worktree_land(wts[0], **kw)
	else:
		r = worktree_land_batch(wts, **kw)
	return r
# @used-by :meth:`Df.Harness.Gate.RepoTagGate.RepoTagGate.__resolve_origin_push_target()`
def git_config_file(code_repo: Path) -> Path:
	return dfh_git_config_file(code_repo)
# @used-by :func:`_dispatch_single_with_budget()`
# @used-by :func:`prioritized_worktree_candidates()`
# @used-by :func:`worktree_land()`
# @used-by :func:`worktree_land_batch()`
# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.check()`
# @used-by tests/41–60/42.py
# @used-by tests/41–60/53.py
def is_linked_worktree(path: Path | str) -> bool:
	return (Path(path).resolve() / '.git').is_file()
# @used-by unused
def prioritized_worktree_candidates(repo_root: str | Path | None=None, cwd: Path | None=None) -> list[Path]:
	cands: list[Path] = []
	if None is not repo_root and str(repo_root).strip():
		cands.append(Path(repo_root).resolve())
	eff_cwd = Path(cwd).resolve() if None is not cwd else Path.cwd().resolve()
	for anc in (eff_cwd, *eff_cwd.parents):
		if is_linked_worktree(anc):
			cands.append(anc)
			break
	return cands
# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.__touched_git_repos()`
def resolve_touched_repo_file(path: Path, is_tracked_fn) -> tuple[Path, str] | None:
	return WorktreePathResolver(path, is_tracked_fn).resolve()
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_worktree_begin()`
def worktree_begin(repo: Path | str, task_id: str, *, base_ref: str='main', worktrees_dir: Path | str | None=None) -> dict:
	return WorktreeCreator(repo, task_id, base_ref=base_ref, worktrees_dir=worktrees_dir, git_exec_fn=_git_exec).begin()
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_worktree_cleanup()`
# @used-by :func:`_merge_and_finalize()`
# @used-by :func:`_runtime_land_opts()`
# @used-by :func:`worktree_land()`
# @used-by :func:`worktree_land_batch()`
# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__remove_worktree()`
def worktree_cleanup(repo: Path | str, target: Path | str, *, force: bool=False) -> dict:
	return WorktreeCleaner(repo, target, force=force, git_exec_fn=_git_exec, lock_finder_fn=worktree_guard.find_worktree_lock_holders).cleanup()
# @used-by :func:`dispatch_worktree_land()`
def worktree_land(worktree: Path | str, *, target_branch: str='main', run_tests: bool=True, push: bool=False, remove: bool=True, owner: str | None=None, wait_timeout: float=600.0, leases_dir: Path | None=None, workers: int | None=None, post_merge_fn=None, promote_snapshot: bool | None=None, snapshot_store: Path | None=None, tag: bool=False, max_optimistic_retries: int=2, no_tests_reason: str | None=None, record_impact: bool=False, suite_timeout: float | None=None) -> dict:
	from .worktree_land_flow import execute_optimistic_worktree_land
	wt_path = Path(worktree).resolve()
	if not is_linked_worktree(wt_path):
		raise ValueError(f'Not a linked git worktree: {wt_path}')
	main_repo = GitRepoGate(wt_path).main_repo()
	branch = _current_branch(wt_path)
	if None is leases_dir:
		ensure_worktree_dir_ignored(project_paths(main_repo).data_dir / 'repo-leases')
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	return execute_optimistic_worktree_land(main_repo, wt_path, branch, target_branch=target_branch, run_tests=run_tests, push=push, remove=remove, owner=owner, wait_timeout=wait_timeout, leases_dir=leases_dir, workers=workers, post_merge_fn=post_merge_fn, promote_snapshot=promote_snapshot, snapshot_store=snapshot_store, tag=tag, max_optimistic_retries=max_optimistic_retries, no_tests_reason=no_tests_reason, git_exec_fn=_git_exec, cleanup_fn=worktree_cleanup, health_fn=polyglot_land.run_repo_health_check, polyglot_test_fn=polyglot_land.run_polyglot_land_tests, record_impact=record_impact, suite_timeout=suite_timeout)
# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
# @used-by :func:`dispatch_worktree_land()`
def worktree_land_batch(worktrees: Sequence[Path | str], *, target_branch: str='main', run_tests: bool=True, push: bool=False, remove: bool=True, owner: str | None=None, wait_timeout: float=600.0, leases_dir: Path | None=None, workers: int | None=None, post_merge_fn=None, promote_snapshot: bool | None=None, snapshot_store: Path | None=None, tag: bool=False, max_optimistic_retries: int=2, no_tests_reason: str | None=None, worktrees_dir: Path | str | None=None, record_impact: bool=False, suite_timeout: float | None=None) -> dict:
	if worktrees and None is leases_dir:
		first = Path(worktrees[0]).resolve()
		if is_linked_worktree(first):
			ensure_worktree_dir_ignored(project_paths(GitRepoGate(first).main_repo()).data_dir / 'repo-leases')
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	cfg = {'cleanup_fn': worktree_cleanup, 'git_exec_fn': _git_exec, 'health_fn': polyglot_land.run_repo_health_check, 'leases_dir': leases_dir, 'no_tests_reason': no_tests_reason, 'owner': owner, 'polyglot_test_fn': polyglot_land.run_polyglot_land_tests, 'post_merge_fn': post_merge_fn, 'promote_snapshot': promote_snapshot, 'push': push, 'record_impact': bool(record_impact), 'remove': remove, 'run_tests': run_tests, 'snapshot_store': snapshot_store, 'suite_timeout': suite_timeout, 'tag': tag, 'target_branch': target_branch, 'wait_timeout': wait_timeout, 'workers': workers, 'worktrees_dir': worktrees_dir}
	return BatchWorktreeLander(worktrees, cfg, max_optimistic_retries=max_optimistic_retries).land()
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_worktree_status()`
def worktree_status(repo: Path | str) -> dict:
	return WorktreeStatusInspector(repo).inspect()
