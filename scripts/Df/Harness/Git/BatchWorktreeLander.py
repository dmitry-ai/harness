# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import uuid
# 2026-12-29
# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
# https://github.com/dmitry-ai/harness/issues/1272
from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.LandingLease import LandingLease
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
from Df.Harness.Git.MainGeneratedManifestCleaner import MainGeneratedManifestCleaner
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
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.worktree import dfh_fail_land, dfh_git_exec
class BatchWorktreeLander:
	# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_batch_land()`
	# @used-by tests/121–140/139.py::T139::t10
	# @used-by tests/121–140/139.py::T139::t11
	# @used-by tests/1–20/6.py::T6::t9
	# @used-by tests/201–220/208.py::T208::t8
	# @used-by tests/61–80/78.py::T78::t6
	# @used-by tests/61–80/78.py::T78::t7
	def __init__(self, worktrees: Sequence[Path | str], cfg: dict, *, max_optimistic_retries: int=2) -> None:
		_ = max_optimistic_retries
		self.__raw_wts = tuple((Path(w) for w in worktrees))
		self.__cfg = cfg
		self.__git_exec = cfg.get('git_exec_fn') if None is not cfg.get('git_exec_fn') else dfh_git_exec
	# @used-by :meth:`BatchWorktreeLander.__inspect_commits()`
	# @used-by tests/1–20/6.py::T6::t9
	def __classify_files(self, main_repo: Path, mb: str, branch: str) -> tuple[set[str], set[str]]:
		# 2026-12-29
		# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
		# https://github.com/dmitry-ai/harness/issues/1272
		return BatchReplayEngine(main_repo, git_exec_fn=self.__git_exec).classify_files(mb, branch, diff_entries_fn=self.__diff_entries)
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
		_ = (tested_sha, under_lease)
		# 2026-12-29
		# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
		# https://github.com/dmitry-ai/harness/issues/1272
		mode = str(self.__cfg.get('land_mode') or 'cooperative_batch')
		return (False, self.__merge_under_lease(main_repo, staging, st_branch, items, tips, total_runs=total_runs, test_res=test_res, plan=plan, land_mode=mode, attempt=attempt))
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
	# @used-by :meth:`BatchWorktreeLander.__commit_verified()`
	def __merge_under_lease(self, main_repo: Path, staging: Path, st_branch: str, items: list[dict], tip_shas: list[str], *, total_runs: int, test_res: dict | None, plan: dict | None, land_mode: str, attempt: int) -> dict:
		cfg = self.__cfg
		# 2026-12-31
		# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
		# https://github.com/dmitry-ai/harness/issues/1490
		MainGeneratedManifestCleaner(main_repo, git_exec_fn=self.__git_exec).clean_dirty_generated()
		if DirtyMainChecker(main_repo, [st_branch, *(i['branch'] for i in items)]).find_blocking():
			r = self.__fail(main_repo, staging, st_branch, 'dirty_main', 'Main checkout has uncommitted changes', worktrees=[i['wt'] for i in items], test_runs=total_runs, test_res=test_res, plan=plan)
		else:
			eff_health = bool(plan['should_run_post_health']) if None is not plan else cfg['run_tests']
			merged = WorktreeMerger(main_repo, staging, st_branch, cfg['target_branch'], run_tests=eff_health, push=cfg['push'], remove=False, test_runs=total_runs, test_res=test_res, post_merge_fn=cfg['post_merge_fn'], promote_snapshot=cfg['promote_snapshot'], snapshot_store=cfg['snapshot_store'], tag=cfg['tag'], plan=plan, git_exec_fn=self.__git_exec, cleanup_fn=cfg.get('cleanup_fn'), health_fn=cfg.get('health_fn'), extra_tag_commits=tip_shas[:-1]).merge()
			r = self.__finalize_success(main_repo, items, merged, tip_shas, land_mode, attempt) if merged.get('landed') else {**merged, 'batch': True, 'worktrees': [i['wt'].as_posix() for i in items], 'tip_shas': [], 'tags': []}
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
			# 2026-12-29
			# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
			# https://github.com/dmitry-ai/harness/issues/1272
			overlaps = BatchReplayEngine.detect_overlaps(items)
			main_repo = items[0]['main_repo']
			r = (self.__fail(main_repo, items[0]['wt'], items[0]['branch'], 'batch_overlap', f"Semantically overlapping files across batch worktrees: {', '.join(overlaps[:8])}", worktrees=[i['wt'] for i in items]), None, []) if overlaps else (None, main_repo, items)
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchWorktreeLander.land()`
	def __record_success_ledger(self, main_repo: Path, items: list[dict], main_head: str, res: dict) -> None:
		if isinstance(res, dict) and True is res.get('valid') and True is res.get('landed'):
			LandAttemptLedger.record(main_repo, worktree=items[0]['wt'], extra_worktrees=[i['wt'] for i in items[1:]], candidate_tree_sha='', main_head_sha=main_head, workers=self.__cfg.get('workers'), res=res, ledger_path=self.__cfg.get('land_attempts_path'), turn_key=self.__cfg.get('turn_key'))
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	def __replay_worktrees(self, main_repo: Path, staging: Path, items: list[dict], base: str) -> tuple[str | None, list[int]]:
		# 2026-12-29
		# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
		# https://github.com/dmitry-ai/harness/issues/1272
		return BatchReplayEngine(main_repo, git_exec_fn=self.__git_exec).replay_worktrees(staging, items, base)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchWorktreeLander.land()`
	def __run_leased(self, main_repo: Path, items: list[dict]) -> dict:
		cfg, wts = (self.__cfg, [i['wt'] for i in items])
		if cfg.get('under_lease'):
			out = self.__stage_and_verify(main_repo, items, under_lease=True, attempt=0, prior_runs=0)[1]
			r = out or self.__fail(main_repo, items[0]['wt'], items[0]['branch'], 'ff_merge', 'Batch land failed', worktrees=wts)
		else:
			lease_mgr = LandingLease(main_repo, owner=cfg.get('owner'), leases_dir=cfg.get('leases_dir'), clock=cfg.get('clock'))
			try:
				with lease_mgr.hold(timeout=float(cfg.get('wait_timeout', 600.0))):
					out = self.__stage_and_verify(main_repo, items, under_lease=True, attempt=0, prior_runs=0)[1]
					r = out or self.__fail(main_repo, items[0]['wt'], items[0]['branch'], 'ff_merge', 'Batch land failed', worktrees=wts)
			except TimeoutError as exc:
				r = self.__fail(main_repo, items[0]['wt'], items[0]['branch'], 'lease_timeout', str(exc), worktrees=wts)
		return r
	# @used-by :meth:`BatchWorktreeLander.__run_leased()`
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
	# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_batch_land()`
	# @used-by tests/121–140/139.py::T139::t10
	# @used-by tests/121–140/139.py::T139::t11
	# @used-by tests/201–220/208.py::T208::t8
	def land(self) -> dict:
		started_ts = datetime.now(timezone.utc).isoformat()
		err, main_repo, items = self.__preflight()
		if None is not err or None is main_repo:
			r = err if None is not err else self.__fail(self.__raw_wts[0].resolve(), self.__raw_wts[0].resolve(), '', 'preflight', 'Batch preflight failed', worktrees=self.__raw_wts)
		else:
			# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			# 2026-12-29
			# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
			# https://github.com/dmitry-ai/harness/issues/1272
			if False is self.__cfg.get('record_ledger', True):
				proc = RepoGate(main_repo).run_read(['rev-parse', '--verify', self.__cfg['target_branch']], check=False)
				main_head = proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
				r = self.__run_leased(main_repo, items)
				self.__record_success_ledger(main_repo, items, main_head, r)
			else:
				r = LandTimeoutEscalationSpecification.run_guarded(main_repo, items[0]['wt'], items[0]['branch'], target_branch=self.__cfg['target_branch'], workers=self.__cfg['workers'], run_fn=lambda: self.__run_leased(main_repo, items), ledger_path=self.__cfg.get('land_attempts_path'), turn_key=self.__cfg.get('turn_key'), extra_fail_fields={'batch': True, 'worktrees': [i['wt'].as_posix() for i in items], 'tip_shas': [], 'tags': []}, extra_worktrees=[i['wt'] for i in items[1:]])
			BatchWorktreeLander.record_batch_receipts(main_repo, items, r, {'started_ts': started_ts, 'ticket_meta': self.__cfg.get('ticket_meta')})
		return r
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	@staticmethod
	def __branch_sha(main_repo: Path, target_branch: str) -> str:
		return RepoGate(main_repo).git('rev-parse', target_branch).decode('utf-8', errors='replace').strip()
	# @used-by :meth:`BatchWorktreeLander.__classify_files()`
	@staticmethod
	def __diff_entries(repo: Path, spec: str) -> list[tuple[str, str, str | None]]:
		return BatchReplayEngine.diff_entries(repo, spec)
	# @used-by :meth:`BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`BatchWorktreeLander.__preflight()`
	# @used-by :meth:`BatchWorktreeLander.__preflight_overlap()`
	# @used-by :meth:`BatchWorktreeLander.__run_leased()`
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`BatchWorktreeLander.land()`
	@staticmethod
	def __fail(main_repo: Path, wt: Path, branch: str, stage: str, err: str, *, worktrees: Sequence[Path]=(), test_runs: int=0, test_res: dict | None=None, plan: dict | None=None) -> dict:
		out = dfh_fail_land(main_repo, wt, branch, stage, err, test_runs=test_runs, test_result=test_res, plan=plan)
		out.update(batch=True, worktrees=[w.as_posix() for w in worktrees], tip_shas=[], tags=[])
		return out
	# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
	# @used-by tests/1–20/1.py::T1::t8
	@classmethod
	def __is_xref_comment_only(cls, repo: Path, old_ref: str, new_ref: str, path: str, *, blobs: dict[str, str | None] | None=None) -> bool:
		_ = cls
		return BatchReplayEngine.is_xref_comment_only(repo, (old_ref, new_ref), path, blobs=blobs)
	# @used-by tests/101–120/106.py::T106::t14
	@staticmethod
	def __record_batch_receipts(main_repo: Path, items: list[dict], res: dict, *, started_ts: str) -> None:
		BatchWorktreeLander.record_batch_receipts(main_repo, items, res, {'started_ts': started_ts})
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchWorktreeLander.record_batch_receipts()`
	@staticmethod
	def __record_one_receipt(main_repo: Path, it: dict, info: Mapping[str, Any], tm: Mapping[str, Any]) -> None:
		from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
		wt_p = Path(it['wt']).resolve()
		tdir = ExecutionReceiptRepository.resolve_turns_dir(wt_p)
		id_kw = {'actor_conversation_id': tm.get('actor_conversation_id') or None, 'conversation_id': tm.get('conversation_id') or None, 'platform': tm.get('platform') or None, 'skip_session_lookup': True, 'turn_key': tm.get('turn_key') or None} if tm.get('conversation_id') else {}
		payload = {'batch': True, 'branch': it['branch'], 'exit_code': 0, 'main_repo': str(main_repo), 'ok': True, 'started_ts': info['started_ts'], 'test_runs': info['test_runs'], 'worktree_path': str(wt_p)}
		if info.get('selection_mode'):
			payload['selection_mode'] = info['selection_mode']
		rec = ExecutionReceiptRepository.record(info['kind'], payload, target_path=wt_p if None is not tdir else main_repo, from_runner=True, **id_kw)
		LandedRepoResolutionSpecification.mirror_landing(tdir or ExecutionReceiptRepository.resolve_turns_dir(main_repo), rec)
	# @used-by :meth:`BatchWorktreeLander.__stage_and_verify()`
	@staticmethod
	def __resolve_tip_shas(staging: Path, target_branch: str, counts: list[int]) -> list[str]:
		return BatchReplayEngine.resolve_tip_shas(staging, target_branch, counts)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`BatchWorktreeLander.__record_batch_receipts()`
	# @used-by :meth:`BatchWorktreeLander.land()`
	# @used-by tests/121–140/139.py::T139::t5
	@staticmethod
	def record_batch_receipts(main_repo: Path, items: list[dict], res: dict, ctx: Mapping[str, Any] | None=None) -> None:
		verified = OutcomeParser.is_verified_land_result(res)
		if verified or (isinstance(res, dict) and True is res.get('valid') and True is res.get('landed')):
			meta_ctx = ctx if isinstance(ctx, Mapping) else {}
			meta_map = meta_ctx.get('ticket_meta') if isinstance(meta_ctx.get('ticket_meta'), Mapping) else {}
			tr = res['test_result'] if verified else {}
			info = {'kind': ExecutionReceiptRepository.WORKTREE_LAND_KIND if verified else ExecutionReceiptRepository.WORKTREE_MERGE_KIND, 'selection_mode': tr.get('selection_mode'), 'started_ts': str(meta_ctx.get('started_ts') or ''), 'test_runs': int(res.get('test_runs') or 0)}
			for it in items:
				tm = meta_map.get(Path(it['wt']).resolve().as_posix().casefold()) or {}
				BatchWorktreeLander.__record_one_receipt(main_repo, it, info, tm)