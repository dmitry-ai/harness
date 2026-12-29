# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
from __future__ import annotations
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
import re
import uuid
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeCleaner import WorktreeCleaner
from Df.Harness.Git.WorktreeCreator import WorktreeCreator
# 2026-12-27
# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1129
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.Xref.Engine import Engine
# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
from Df.Harness.Xref.Python.Tags import Tags
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.shell import dfh_extract_issue_urls
from Df.Harness.lib.worktree import dfh_fail_land, dfh_git_exec
class BatchWorktreeLander:
	__AUTO_USED_BY_RE = re.compile(r'^\s*(?:#\s*@used-by\s+:(?:class|func|meth|mod):`[^`]+`|(?://|\*)\s*(?:-\s*)?@used-by\s+\{@link\s+[^}]+\}(?:\s+\(local\))?)\s*$')
	__DOCBLOCK_EDGE_RE = re.compile(r'^\s*(?:/\*\*|\*/)\s*$')
	__UNUSED_USED_BY_RE = re.compile(r'^\s*(?:#|//|\*)\s*(?:-\s*)?@used-by\s+unused\s*$')
	# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
	# @used-by tests/1–20/6.py::T6::t9
	# @used-by tests/61–80/78.py::T78::t6
	# @used-by tests/61–80/78.py::T78::t7
	def __init__(self, worktrees: Sequence[Path | str], cfg: dict, *, max_optimistic_retries: int=2) -> None:
		self.__raw_wts = tuple((Path(w) for w in worktrees))
		self.__cfg = cfg
		self.__retries = max(0, int(max_optimistic_retries))
		self.__git_exec = cfg.get('git_exec_fn') if None is not cfg.get('git_exec_fn') else dfh_git_exec
	# @used-by :meth:`BatchWorktreeLander.__phase2_commit()`
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	@staticmethod
	def __branch_sha(main_repo: Path, target_branch: str) -> str:
		return RepoGate(main_repo).git('rev-parse', target_branch).decode('utf-8', errors='replace').strip()
	# @used-by :meth:`BatchWorktreeLander.__replay_single_commit()`
	def __cherry_pick_three_way(self, staging: Path, sha: str, skip_paths: set[str], touched: set[str]) -> str | None:
		cp = self.__git_exec(staging, 'cherry-pick', '--no-commit', sha)
		unmerged = {u.replace('\\', '/') for u in RepoGate(staging).git('diff', '--name-only', '--diff-filter=U').decode('utf-8', errors='replace').splitlines() if u.strip()}
		if any((u not in skip_paths for u in unmerged)) or (0 != cp.returncode and (not unmerged)):
			self.__git_exec(staging, 'reset', '--hard', 'HEAD')
			self.__git_exec(staging, 'clean', '-fd')
			r: str | None = cp.stderr.strip() or cp.stdout.strip() or f'3-way cherry-pick conflict on {sha[:12]}'
		else:
			for rel in sorted((skip_paths & touched) | unmerged):
				self.__git_exec(staging, 'checkout', 'HEAD', '--', rel)
			r = None
		return r
	# @used-by :meth:`BatchWorktreeLander.__inspect_commits()`
	# @used-by tests/1–20/6.py::T6::t9
	def __classify_files(self, main_repo: Path, mb: str, branch: str) -> tuple[set[str], set[str]]:
		# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
		entries = self.__diff_entries(main_repo, f'{mb}..{branch}')
		specs = [s for st, p, _ in entries if 'M' == st[:1].upper() for s in (f'{mb}:{p}', f'{branch}:{p}')]
		blobs = GitBatchBlobReader.read_batch_text(main_repo, specs) if specs else {}
		xref_only = {p for st, p, _ in entries if 'M' == st[:1].upper() and self.__is_xref_comment_only(main_repo, mb, branch, p, blobs=blobs)}
		return ({p for _, path, old_p in entries for p in (path, old_p) if None is not p and path not in xref_only}, xref_only)
	# @used-by :meth:`BatchWorktreeLander.__finalize_success()`
	def __cleanup_originals(self, main_repo: Path, items: list[dict]) -> tuple[bool, list[dict]]:
		cleanups: list[dict] = []
		if self.__cfg['remove']:
			cleanup_fn = self.__cfg.get('cleanup_fn')
			with WorktreeCleaner.merged_cleanup_context():
				cleanups = [cleanup_fn(main_repo, it['wt'], force=True) if None is not cleanup_fn else WorktreeCleaner(main_repo, it['wt'], force=True, merged=True, git_exec_fn=self.__git_exec).cleanup() for it in items]
		return (all((bool(c.get('valid')) for c in cleanups)), cleanups)
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	def __cleanup_staging(self, main_repo: Path, staging: Path | None) -> None:
		if None is not staging and staging.exists():
			with WorktreeCleaner.merged_cleanup_context():
				WorktreeCleaner(main_repo, staging, force=True, merged=True, git_exec_fn=self.__git_exec).cleanup()
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	def __commit_verified(self, main_repo: Path, staging: Path, st_branch: str, items: list[dict], tips: list[str], *, tested_sha: str, under_lease: bool, attempt: int, total_runs: int, test_res: dict | None, plan: dict | None) -> tuple[bool, dict | None]:
		if under_lease:
			r: tuple[bool, dict | None] = (False, self.__merge_under_lease(main_repo, staging, st_branch, items, tips, total_runs=total_runs, test_res=test_res, plan=plan, land_mode='fifo_fallback', attempt=attempt))
		else:
			r = self.__phase2_commit(main_repo, staging, st_branch, items, tips, tested_sha=tested_sha, total_runs=total_runs, test_res=test_res, plan=plan, attempt=attempt)
		return r
	# @used-by :meth:`BatchWorktreeLander.__preflight_overlap()`
	@staticmethod
	def __detect_overlaps(items: list[dict]) -> list[str]:
		sem_c: dict[str, int] = {}
		for it in items:
			for p in it['semantic']:
				sem_c[p] = sem_c.get(p, 0) + 1
		return sorted((p for p, c in sem_c.items() if 2 <= c))
	# @used-by :meth:`BatchWorktreeLander.__classify_files()`
	# @used-by :meth:`BatchWorktreeLander.__replay_single_commit()`
	@staticmethod
	def __diff_entries(repo: Path, spec: str) -> list[tuple[str, str, str | None]]:
		proc = RepoGate(repo).run_read(['diff', '--name-status', '-z', '-M', spec], check=False)
		toks = [t for t in (proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode else '').split('\x00') if t]
		idx, out = (0, [])
		while idx + 1 < len(toks):
			st = toks[idx]
			step = 3 if st[:1].upper() in ('R', 'C') and idx + 2 < len(toks) else 2
			out.append((st, toks[idx + step - 1].replace('\\', '/'), toks[idx + 1].replace('\\', '/') if 3 == step else None))
			idx += step
		return out
	# @used-by :meth:`BatchWorktreeLander.__fifo_fallback()`
	# @used-by :meth:`BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`BatchWorktreeLander.__phase2_commit()`
	# @used-by :meth:`BatchWorktreeLander.__preflight()`
	# @used-by :meth:`BatchWorktreeLander.__preflight_overlap()`
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`BatchWorktreeLander.land()`
	@staticmethod
	def __fail(main_repo: Path, wt: Path, branch: str, stage: str, err: str, *, worktrees: Sequence[Path]=(), test_runs: int=0, test_res: dict | None=None, plan: dict | None=None) -> dict:
		out = dfh_fail_land(main_repo, wt, branch, stage, err, test_runs=test_runs, test_result=test_res, plan=plan)
		out.update(batch=True, worktrees=[w.as_posix() for w in worktrees], tip_shas=[], tags=[])
		return out
	# @used-by :meth:`BatchWorktreeLander.__run_optimistic_loop()`
	def __fifo_fallback(self, main_repo: Path, items: list[dict], *, prior_runs: int) -> dict:
		cfg = self.__cfg
		lease = LandingLease(main_repo, owner=cfg['owner'], leases_dir=cfg['leases_dir']).acquire(wait=True, timeout=cfg['wait_timeout'])
		if not lease['acquired']:
			r = self.__fail(main_repo, items[0]['wt'], items[0]['branch'], 'lease_timeout', 'Timed out waiting for FIFO landing lease', worktrees=[i['wt'] for i in items], test_runs=prior_runs)
		else:
			try:
				r = self.__stage_and_verify(main_repo, items, under_lease=True, attempt=self.__retries, prior_runs=prior_runs)[1] or self.__fail(main_repo, items[0]['wt'], items[0]['branch'], 'ff_merge', 'FIFO batch land failed', worktrees=[i['wt'] for i in items], test_runs=prior_runs)
			finally:
				LandingLease(main_repo, owner=lease['owner'], leases_dir=cfg['leases_dir']).release()
		r['land_mode'] = 'fifo_fallback'
		return r
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`BatchWorktreeLander.__merge_under_lease()`
	def __finalize_success(self, main_repo: Path, items: list[dict], merged: dict, tip_shas: list[str], land_mode: str, attempt: int) -> dict:
		# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
		ok_clean, cleanups = self.__cleanup_originals(main_repo, items)
		merged.update(valid=bool(merged.get('valid')) and ok_clean, batch=True, worktrees=[i['wt'].as_posix() for i in items], branches=[i['branch'] for i in items], tip_shas=tip_shas, removed=bool(self.__cfg['remove'] and ok_clean), land_mode=land_mode, optimistic_retries=attempt, **({k: merged['test_result'][k] for k in ('selection_mode',) if isinstance(merged.get('test_result'), dict) and merged['test_result'].get(k)}))
		if (not ok_clean) and cleanups:
			merged.update(stage='worktree_cleanup', error='One or more batch worktrees failed cleanup', cleanups=cleanups)
		return merged
	# @used-by :meth:`BatchWorktreeLander.__inspect_worktree()`
	# @used-by tests/61–80/78.py::T78::t6
	def __inspect_commits(self, main_repo: Path, wt: Path, branch: str, target_branch: str) -> tuple[str | None, str | None, dict | None]:
		parity = Enforcement.verify_worktree_land_parity(main_repo, wt, target_branch=target_branch)
		if not parity['verified']:
			r: tuple[str | None, str | None, dict | None] = ('tdd_parity', '; '.join(parity['violations'][:3]), None)
		else:
			# 2026-12-27
			# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
			# https://github.com/dmitry-ai/harness/issues/1129
			base = WorktreeDiffBaseSpecification(wt, target_branch, head_ref=branch, git_exec_fn=self.__git_exec).resolve()
			mb = RepoGate(main_repo).git('merge-base', base, branch).decode('utf-8', errors='replace').strip()
			shas = [s.strip() for s in RepoGate(main_repo).git('rev-list', '--reverse', f'{mb}..{branch}').decode('utf-8', errors='replace').splitlines() if s.strip()]
			if not shas:
				r = ('empty_worktree', f'Worktree branch {branch} has no commits ahead of {base}', None)
			else:
				sem, xref = self.__classify_files(main_repo, mb, branch)
				r = (None, None, {'branch': branch, 'commits': shas, 'main_repo': main_repo, 'mb': mb, 'semantic': sem, 'wt': wt, 'xref_only': xref})
		return r
	# @used-by :meth:`BatchWorktreeLander.__preflight()`
	def __inspect_worktree(self, raw_wt: Path, target_branch: str) -> tuple[str | None, str | None, dict | None]:
		wt = raw_wt.resolve()
		if dfh_is_linked(raw_wt):
			r: tuple[str | None, str | None, dict | None] = ('linked_worktree', f'Linked/junction worktree refused: {raw_wt}', None)
		elif not (wt / '.git').is_file():
			r = ('not_worktree', f'Not a linked git worktree: {wt}', None)
		elif RepoGate(wt).git('status', '--porcelain').strip():
			r = ('dirty_worktree', f'Worktree has uncommitted changes: {wt}', None)
		else:
			br = RepoGate(wt).git('rev-parse', '--abbrev-ref', 'HEAD').decode('utf-8', errors='replace').strip()
			r = ('branch_mismatch', f'Invalid worktree branch "{br}" for {wt}', None) if (not br) or br in ('HEAD', target_branch) else self.__inspect_commits(RepoGate(wt).main_repo(), wt, br, target_branch)
		return r
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by :meth:`BatchWorktreeLander.__classify_files()`
	# @used-by tests/1–20/1.py::T1::t8
	@classmethod
	def __is_xref_comment_only(cls, repo: Path, old_ref: str, new_ref: str, path: str, *, blobs: dict[str, str | None] | None=None) -> bool:
		src = blobs if None is not blobs else GitBatchBlobReader.read_batch_text(repo, (f'{old_ref}:{path}', f'{new_ref}:{path}'))
		old_txt, new_txt = (src.get(f'{old_ref}:{path}'), src.get(f'{new_ref}:{path}'))
		if None is old_txt or None is new_txt or CommentDiff(path, old_txt, new_txt).classify() not in ('comment_only', 'unchanged', 'whitespace_only'):
			r = False
		else:
			# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
			old_l, new_l, is_auto = (old_txt.splitlines(), new_txt.splitlines(), lambda ln: bool(cls.__AUTO_USED_BY_RE.match(ln)) or Tags.is_auto_used_by_line(ln))
			old_core, new_core = ([ln for ln in old_l if not (is_auto(ln) or cls.__DOCBLOCK_EDGE_RE.match(ln) or cls.__UNUSED_USED_BY_RE.match(ln))], [ln for ln in new_l if not (is_auto(ln) or cls.__DOCBLOCK_EDGE_RE.match(ln))])
			r = old_core == new_core and [ln for ln in old_l if is_auto(ln) or cls.__UNUSED_USED_BY_RE.match(ln)] != [ln for ln in new_l if is_auto(ln)]
		return r
	# @used-by :meth:`BatchWorktreeLander.__commit_verified()`
	# @used-by :meth:`BatchWorktreeLander.__phase2_commit()`
	def __merge_under_lease(self, main_repo: Path, staging: Path, st_branch: str, items: list[dict], tip_shas: list[str], *, total_runs: int, test_res: dict | None, plan: dict | None, land_mode: str, attempt: int) -> dict:
		cfg = self.__cfg
		if DirtyMainChecker(main_repo, [st_branch, *(i['branch'] for i in items)]).find_blocking():
			r = self.__fail(main_repo, staging, st_branch, 'dirty_main', 'Main checkout has uncommitted changes', worktrees=[i['wt'] for i in items], test_runs=total_runs, test_res=test_res, plan=plan)
		else:
			eff_health = bool(plan['should_run_post_health']) if None is not plan else cfg['run_tests']
			merged = WorktreeMerger(main_repo, staging, st_branch, cfg['target_branch'], run_tests=eff_health, push=cfg['push'], remove=False, test_runs=total_runs, test_res=test_res, post_merge_fn=cfg['post_merge_fn'], promote_snapshot=cfg['promote_snapshot'], snapshot_store=cfg['snapshot_store'], tag=cfg['tag'], plan=plan, git_exec_fn=self.__git_exec, cleanup_fn=cfg.get('cleanup_fn'), health_fn=cfg.get('health_fn'), extra_tag_commits=tip_shas[:-1]).merge()
			r = self.__finalize_success(main_repo, items, merged, tip_shas, land_mode, attempt) if merged.get('landed') else {**merged, 'batch': True, 'worktrees': [i['wt'].as_posix() for i in items], 'tip_shas': [], 'tags': []}
		return r
	# @used-by :meth:`BatchWorktreeLander.__commit_verified()`
	def __phase2_commit(self, main_repo: Path, staging: Path, st_branch: str, items: list[dict], tip_shas: list[str], *, tested_sha: str, total_runs: int, test_res: dict | None, plan: dict | None, attempt: int) -> tuple[bool, dict | None]:
		cfg = self.__cfg
		lease = LandingLease(main_repo, owner=cfg['owner'], leases_dir=cfg['leases_dir']).acquire(wait=True, timeout=cfg['wait_timeout'])
		if not lease['acquired']:
			r: tuple[bool, dict | None] = (False, self.__fail(main_repo, staging, st_branch, 'lease_timeout', 'Timed out waiting for FIFO landing lease', worktrees=[i['wt'] for i in items], test_runs=total_runs, test_res=test_res, plan=plan))
		else:
			try:
				r = (True, None) if self.__branch_sha(main_repo, cfg['target_branch']) != tested_sha else (False, self.__merge_under_lease(main_repo, staging, st_branch, items, tip_shas, total_runs=total_runs, test_res=test_res, plan=plan, land_mode='optimistic', attempt=attempt))
			finally:
				LandingLease(main_repo, owner=lease['owner'], leases_dir=cfg['leases_dir']).release()
		return r
	# @used-by :meth:`BatchWorktreeLander.land()`
	def __preflight(self) -> tuple[dict | None, Path | None, list[dict]]:
		if 2 > len(self.__raw_wts):
			raise ValueError('BatchWorktreeLander requires at least 2 linked worktrees')
		target_br, items, seen, err_res = (self.__cfg['target_branch'], [], set(), None)
		for raw_wt in self.__raw_wts:
			stage, msg, info = self.__inspect_worktree(raw_wt, target_br)
			if None is not stage or None is info:
				err_res = self.__fail(items[0]['main_repo'] if items else raw_wt.resolve().parent, raw_wt.resolve(), '', stage or 'preflight', msg or 'Invalid worktree', worktrees=self.__raw_wts)
				break
			key = info['wt'].as_posix().casefold()
			if key in seen or (items and info['main_repo'] != items[0]['main_repo']):
				st_k, err_m = (('duplicate_worktree', f"Duplicate worktree in batch: {info['wt']}") if key in seen else ('repo_mismatch', 'All batch worktrees must share the same main repository'))
				err_res = self.__fail(items[0]['main_repo'] if items else info['main_repo'], info['wt'], info['branch'], st_k, err_m, worktrees=self.__raw_wts)
				break
			seen.add(key)
			items.append(info)
		return self.__preflight_overlap(err_res, items)
	# @used-by :meth:`BatchWorktreeLander.__preflight()`
	def __preflight_overlap(self, err_res: dict | None, items: list[dict]) -> tuple[dict | None, Path | None, list[dict]]:
		if None is not err_res:
			r: tuple[dict | None, Path | None, list[dict]] = (err_res, None, [])
		else:
			overlaps = self.__detect_overlaps(items)
			main_repo = items[0]['main_repo']
			r = (self.__fail(main_repo, items[0]['wt'], items[0]['branch'], 'batch_overlap', f"Semantically overlapping files across batch worktrees: {', '.join(overlaps[:8])}", worktrees=[i['wt'] for i in items]), None, []) if overlaps else (None, main_repo, items)
		return r
	# @used-by :meth:`BatchWorktreeLander.land()`
	# @used-by tests/101–120/106.py::T106::t14
	@staticmethod
	def __record_batch_receipts(main_repo: Path, items: list[dict], res: dict, *, started_ts: str) -> None:
		# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
		# 2026-12-29
		# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
		# https://github.com/dmitry-ai/harness/issues/1210
		if (verified := OutcomeParser.is_verified_land_result(res)) or (isinstance(res, dict) and True is res.get('valid') and True is res.get('landed')):
			from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
			kind, test_runs, tr = (ExecutionReceiptRepository.WORKTREE_LAND_KIND if verified else ExecutionReceiptRepository.WORKTREE_MERGE_KIND, int(res.get('test_runs') or 0), res['test_result'] if verified else {})
			for it in items:
				tdir = ExecutionReceiptRepository.resolve_turns_dir(it['wt'])
				# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
				LandedRepoResolutionSpecification.mirror_landing(tdir or ExecutionReceiptRepository.resolve_turns_dir(main_repo), ExecutionReceiptRepository.record(kind, {'main_repo': str(main_repo), 'worktree_path': str(it['wt']), 'branch': it['branch'], 'ok': True, 'test_runs': test_runs, 'exit_code': 0, 'batch': True, 'started_ts': started_ts, **({k: tr[k] for k in ('selection_mode',) if tr.get(k)})}, target_path=it['wt'] if None is not tdir else main_repo, from_runner=True))
	# @used-by :meth:`BatchWorktreeLander.__replay_worktrees()`
	def __replay_item_commits(self, main_repo: Path, staging: Path, item: dict) -> tuple[str | None, int]:
		err, n_commits, skip = (None, 0, item['xref_only'])
		for sha in item['commits']:
			err, committed = self.__replay_single_commit(main_repo, staging, sha, skip)
			if None is not err:
				break
			n_commits += 1 if committed else 0
		if None is err and 0 == n_commits:
			err = f"Worktree {item['branch']} produced 0 replayed commits after skipping auto-generated xref-only diffs"
		return (err, n_commits)
	# @used-by :meth:`BatchWorktreeLander.__replay_item_commits()`
	def __replay_single_commit(self, main_repo: Path, staging: Path, sha: str, skip_paths: set[str]) -> tuple[str | None, bool]:
		entries = self.__diff_entries(main_repo, f'{sha}^..{sha}')
		msg = RepoGate(main_repo).git('show', '-s', '--format=%B', sha).decode('utf-8', errors='replace').rstrip('\r\n')
		has_kept = any((p not in skip_paths or 'M' != st[:1].upper() for st, p, _ in entries))
		if not has_kept:
			r: tuple[str | None, bool] = (f'Cannot drop xref-only issue commit {sha[:12]}', False) if dfh_extract_issue_urls(msg) else (None, False)
		else:
			err = self.__cherry_pick_three_way(staging, sha, skip_paths, {p for _, p, _ in entries})
			if None is not err:
				r = (err, False)
			elif not RepoGate(staging).git('diff', '--cached', '--name-only').strip():
				r = (f'Cannot drop empty replayed issue commit {sha[:12]}', False) if dfh_extract_issue_urls(msg) else (None, False)
			else:
				cp = self.__git_exec(staging, 'commit', '--no-verify', '-m', msg or sha)
				r = (None, True) if 0 == cp.returncode else (cp.stderr.strip() or cp.stdout.strip() or f'git commit failed for {sha[:12]}', False)
		return r
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	def __replay_worktrees(self, main_repo: Path, staging: Path, items: list[dict], base: str) -> tuple[str | None, list[int]]:
		err, counts = (None, [])
		for it in items:
			err, n_commits = self.__replay_item_commits(main_repo, staging, it)
			if None is not err:
				break
			counts.append(n_commits)
		if None is err:
			# 2026-12-27
			# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
			# https://github.com/dmitry-ai/harness/issues/1129
			err = self.__sync_combined_xref(staging, base)
		return (err, counts)
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	@staticmethod
	def __resolve_tip_shas(staging: Path, target_branch: str, counts: list[int]) -> list[str]:
		shas = [s.strip() for s in RepoGate(staging).git('rev-list', '--reverse', f'{target_branch}..HEAD').decode('utf-8', errors='replace').splitlines() if s.strip()]
		tips, idx = ([], 0)
		for cnt in counts:
			if 0 < cnt and idx + cnt <= len(shas):
				tips.append(shas[idx + cnt - 1])
			idx += cnt
		return tips
	# @used-by :meth:`BatchWorktreeLander.land()`
	def __run_optimistic_loop(self, main_repo: Path, items: list[dict]) -> dict:
		total_runs, r = (0, None)
		for attempt in range(self.__retries):
			collided, outcome, runs = self.__stage_and_verify(main_repo, items, under_lease=False, attempt=attempt, prior_runs=total_runs)
			total_runs += runs
			if not collided:
				r = outcome
				break
		return r if None is not r else self.__fifo_fallback(main_repo, items, prior_runs=total_runs)
	# @used-by :meth:`BatchWorktreeLander.__fifo_fallback()`
	# @used-by :meth:`BatchWorktreeLander.__run_optimistic_loop()`
	# @used-by tests/61–80/78.py::T78::t7
	def __stage_and_verify(self, main_repo: Path, items: list[dict], *, under_lease: bool, attempt: int, prior_runs: int) -> tuple[bool, dict | None, int]:
		cfg, staging, runs, tested_sha = (self.__cfg, None, 0, self.__branch_sha(main_repo, self.__cfg['target_branch']))
		# 2026-12-27
		# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
		# https://github.com/dmitry-ai/harness/issues/1129
		base = next((b for i in items if (b := WorktreeDiffBaseSpecification(i['wt'], cfg['target_branch'], head_ref=i['branch'], git_exec_fn=self.__git_exec).resolve()) != cfg['target_branch']), cfg['target_branch'])
		try:
			created = WorktreeCreator(main_repo, f'batch-land-{uuid.uuid4().hex[:8]}', base_ref=base, worktrees_dir=cfg.get('worktrees_dir'), git_exec_fn=self.__git_exec).begin()
			staging, st_branch = (Path(created['worktree']), created['branch'])
			rep_err, counts = self.__replay_worktrees(main_repo, staging, items, base)
			if None is not rep_err:
				r: tuple[bool, dict | None, int] = (False, self.__fail(main_repo, staging, st_branch, 'batch_replay', rep_err, worktrees=[i['wt'] for i in items], test_runs=prior_runs), 0)
			else:
				# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
				v_err, runs, test_res, plan = WorktreeRebaseVerifier(main_repo, staging, st_branch, cfg['target_branch'], run_tests=cfg['run_tests'], workers=cfg['workers'], no_tests_reason=cfg['no_tests_reason'], git_exec_fn=self.__git_exec, polyglot_test_fn=cfg.get('polyglot_test_fn'), suite_timeout=cfg.get('suite_timeout')).verify()
				if None is not v_err:
					r = (False, {**v_err, 'batch': True, 'worktrees': [i['wt'].as_posix() for i in items], 'tip_shas': [], 'tags': [], 'test_runs': prior_runs + runs}, runs)
				else:
					col, out = self.__commit_verified(main_repo, staging, st_branch, items, self.__resolve_tip_shas(staging, base, counts), tested_sha=tested_sha, under_lease=under_lease, attempt=attempt, total_runs=prior_runs + runs, test_res=test_res, plan=plan)
					r = (col, out, runs)
		finally:
			self.__cleanup_staging(main_repo, staging)
		return r
	# @used-by :meth:`BatchWorktreeLander.__replay_worktrees()`
	def __sync_combined_xref(self, staging: Path, target_branch: str) -> str | None:
		r: str | None = None
		Engine.sync_repo(staging, lang='all', apply=True)
		if RepoGate(staging).git('status', '--porcelain').strip():
			head_sha = RepoGate(staging).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip()
			base_sha = RepoGate(staging).git('rev-parse', target_branch).decode('utf-8', errors='replace').strip()
			if head_sha == base_sha:
				r = f'Refusing to amend {target_branch} HEAD with combined xref sync'
			else:
				self.__git_exec(staging, 'add', '-A')
				am = self.__git_exec(staging, 'commit', '--amend', '--no-edit', '--no-verify')
				if 0 != am.returncode:
					r = am.stderr.strip() or am.stdout.strip() or 'Failed to amend combined xref sync'
		return r
	# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
	def land(self) -> dict:
		started_ts = datetime.now(timezone.utc).isoformat()
		err, main_repo, items = self.__preflight()
		if None is not err or None is main_repo:
			r = err if None is not err else self.__fail(self.__raw_wts[0].resolve(), self.__raw_wts[0].resolve(), '', 'preflight', 'Batch preflight failed', worktrees=self.__raw_wts)
		else:
			# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			r = LandTimeoutEscalationSpecification.run_guarded(main_repo, items[0]['wt'], items[0]['branch'], target_branch=self.__cfg['target_branch'], workers=self.__cfg['workers'], run_fn=lambda: self.__run_optimistic_loop(main_repo, items), ledger_path=self.__cfg.get('land_attempts_path'), turn_key=self.__cfg.get('turn_key'), extra_fail_fields={'batch': True, 'worktrees': [i['wt'].as_posix() for i in items], 'tip_shas': [], 'tags': []}, extra_worktrees=[i['wt'] for i in items[1:]])
			self.__record_batch_receipts(main_repo, items, r, started_ts=started_ts)
		return r
