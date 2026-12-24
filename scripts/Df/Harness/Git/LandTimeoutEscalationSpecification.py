# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from Df.Harness.lib.worktree import dfh_fail_land
class LandTimeoutEscalationSpecification:
	ESCALATION_STAGE = 'exec1_harness_defect_escalation'
	REPEAT_THRESHOLD = 2
	__REPAIR_PREFIXES = ('scripts/Df/Harness/TestRunner/', 'scripts/Df/Harness/Text/Browser/')
	__SKIP_RECORD_STAGES = frozenset({'dirty_worktree', 'exec1_harness_defect_escalation', 'lease_timeout', 'tdd_parity'})
	__TRACKED_TEST_STAGES = frozenset({'', 'tests'})
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __active_failure_streak(cls, main_repo: Path, rows: list[dict[str, Any]], target_wts: set[str], target_branch: str) -> list[dict[str, Any]]:
		streak: list[dict[str, Any]] = []
		for row in rows:
			hit = bool(cls.__row_worktrees(row) & target_wts)
			if bool(row.get('valid')):
				if hit or cls.__is_repair_landing(main_repo, row, streak, target_branch):
					streak.clear()
			elif hit and cls.__is_trackable_test_failure(row):
				streak.append(row)
		return streak
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__collect_scope()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__landed_row_paths()`
	@staticmethod
	def __changed_paths(wt_path: Path, target_branch: str) -> list[str]:
		proc = RepoGate(wt_path).run_read(['diff', '--name-only', f'{target_branch}...HEAD'], check=False)
		return [ln.strip().replace('\\', '/') for ln in proc.stdout.decode('utf-8', errors='replace').splitlines() if ln.strip()] if 0 == proc.returncode else []
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __collect_scope(cls, main_repo: Path, worktrees: Sequence[Path], target_branch: str, impact_index_path: Path | None) -> tuple[list[str], set[str]]:
		idx_p = Path(impact_index_path) if None is not impact_index_path else TestImpactIndex.default_path(main_repo)
		idx_data = TestImpactIndex.load(idx_p)
		changed_all: list[str] = []
		related_all: set[str] = set()
		for wt in worktrees:
			ch = cls.__changed_paths(wt, target_branch)
			changed_all.extend(ch)
			related_all.update(cls.__related_test_stems(wt, target_branch, ch, idx_p, idx_data))
		return (changed_all, related_all)
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__landed_row_paths()`
	@staticmethod
	def __diff_commit_range(main_repo: Path, base_sha: str, head_sha: str) -> list[str]:
		proc = RepoGate(main_repo).run_read(['diff', '--name-only', f'{base_sha}..{head_sha}'], check=False)
		return [ln.strip().replace('\\', '/') for ln in proc.stdout.decode('utf-8', errors='replace').splitlines() if ln.strip()] if 0 == proc.returncode else []
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@staticmethod
	def __evaluate_unrelated(main_repo: Path, wt_path: Path, branch: str, unrelated: list[dict[str, Any]], workers: int | None) -> dict[str, Any] | None:
		t_rows = [row for row in unrelated if bool(row.get('timed_out')) or bool(row.get('timeout_signature'))]
		prev_w = max((int(row['workers']) for row in t_rows if isinstance(row.get('workers'), int) and (not isinstance(row.get('workers'), bool))), default=None)
		mods = ', '.join(sorted({str(row.get('failed_module') or 'unknown') for row in unrelated})[:4])
		if isinstance(workers, int) and (not isinstance(workers, bool)) and None is not prev_w and workers < prev_w:
			msg = f'EXEC-1 escalation: worker downgrade ({prev_w} -> {workers}) blocked after unrelated timeout ({mods}); repair the Harness defect in a separate worktree and run install-global'
			r: dict[str, Any] | None = dfh_fail_land(main_repo, wt_path, branch, LandTimeoutEscalationSpecification.ESCALATION_STAGE, msg)
		elif LandTimeoutEscalationSpecification.REPEAT_THRESHOLD <= len(unrelated):
			msg = f'EXEC-1 escalation: {len(unrelated)} repeated unrelated land test failures ({mods}); repair the Harness defect in a separate worktree and run install-global'
			r = dfh_fail_land(main_repo, wt_path, branch, LandTimeoutEscalationSpecification.ESCALATION_STAGE, msg)
		else:
			r = None
		return r
	# @used-by :meth:`LandTimeoutEscalationSpecification.run_guarded()`
	@staticmethod
	def __git_rev(repo: Path, rev: str) -> str:
		proc = RepoGate(repo).run_read(['rev-parse', '--verify', rev], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__active_failure_streak()`
	@classmethod
	def __is_repair_landing(cls, main_repo: Path, row: dict[str, Any], streak: list[dict[str, Any]], target_branch: str) -> bool:
		r = False
		if streak and bool(row.get('landed')):
			files = cls.__landed_row_paths(main_repo, row, target_branch)
			stems = {Path(str(it['failed_module'])).stem for it in streak if it.get('failed_module')}
			r = bool(files) and cls.__is_repair_worktree(files, stems)
		return r
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_repair_landing()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __is_repair_worktree(cls, changed: list[str], timed_out_stems: set[str]) -> bool:
		return any((p.startswith(cls.__REPAIR_PREFIXES) or Path(p).stem in timed_out_stems or any((Path(p).stem in m for m in timed_out_stems if 3 <= len(Path(p).stem))) for p in changed))
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__active_failure_streak()`
	@classmethod
	def __is_trackable_test_failure(cls, row: dict[str, Any]) -> bool:
		stage = str(row.get('stage') or '').strip()
		return bool(row.get('timed_out')) or bool(row.get('timeout_signature')) or (stage in cls.__TRACKED_TEST_STAGES and bool(row.get('failed_module')))
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_repair_landing()`
	@classmethod
	def __landed_row_paths(cls, main_repo: Path, row: dict[str, Any], target_branch: str) -> list[str]:
		r = [str(p).replace('\\', '/') for p in (row.get('executable_files') or ()) if str(p).strip()]
		base_sha, head_sha = (str(row.get('main_head_sha') or '').strip(), str(row.get('landed_head_sha') or '').strip())
		if base_sha and head_sha and (not (0 < len(r) < DiffExecutability.DEFAULT_MAX_REPORTED_FILES)):
			git_files = cls.__diff_commit_range(main_repo, base_sha, head_sha)
			if git_files:
				r = list(dict.fromkeys((*r, *git_files)))
		raw_wt = str(row.get('worktree') or '').strip()
		if (not r) and raw_wt and Path(raw_wt).is_dir():
			r = cls.__changed_paths(Path(raw_wt), target_branch)
		return r
	# @used-by :meth:`LandTimeoutEscalationSpecification.__collect_scope()`
	@staticmethod
	def __related_test_stems(wt_path: Path, target_branch: str, changed: list[str], idx_p: Path, idx_data: dict[str, Any] | None) -> set[str]:
		stems = {Path(p).stem for p in changed if p.startswith('tests/') and p.endswith('.py')}
		sel = AstDiffImpactSelector.select(wt_path, target_branch, index_path=idx_p)
		stems.update((Path(m).stem for m in (*sel.tier1_modules, *sel.live_modules)))
		if None is not idx_data and sel.changed_aspects:
			stems.update((Path(n.split('::', 1)[0]).stem for n in TestImpactIndex.tests_for_aspects(idx_data, set(sel.changed_aspects))))
		prod_py = [p for p in changed if p.endswith('.py') and (not p.startswith('tests/'))]
		if prod_py:
			stems.update((p.stem for p in DiffCoverage.select_targeted_test_modules(wt_path, prod_py, base_ref=target_branch, include_working_tree=False)))
		return stems
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__active_failure_streak()`
	@staticmethod
	def __row_worktrees(row: dict[str, Any]) -> set[str]:
		raw = (*(row.get('worktrees') or ()), row.get('worktree'))
		return {Path(str(w)).resolve().as_posix() for w in raw if isinstance(w, (str, Path)) and str(w).strip()}
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.run_guarded()`
	# @used-by :meth:`test_land_escalation_cross_branch.LandEscalationCrossBranchTests.test_02_streak_survives_foreign_landings_and_escalates_repeated_unrelated_test_failures()`
	# @used-by :meth:`test_land_escalation_cross_branch.LandEscalationCrossBranchTests.test_03_r2_batch_worktrees_full_window_and_cross_turn_deleted_repair_recovery()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_02_escalation_blocks_repeat_unrelated_timeout_and_worker_downgrade_but_allows_related_and_repair()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
	@classmethod
	def check_preflight(cls, main_repo: Path, wt_path: Path, branch: str, *, target_branch: str, workers: int | None, ledger_path: Path | None=None, turn_key: str | None=None, extra_worktrees: Sequence[Path]=(), impact_index_path: Path | None=None) -> dict[str, Any] | None:
		_ = turn_key
		rows = LandAttemptLedger.read_recent(main_repo, ledger_path=ledger_path, limit=LandAttemptLedger.MAX_ENTRIES)
		target_wts = {Path(w).resolve().as_posix() for w in (wt_path, *extra_worktrees)}
		streak = cls.__active_failure_streak(main_repo, rows, target_wts, target_branch)
		r: dict[str, Any] | None = None
		if streak:
			changed, related = cls.__collect_scope(main_repo, (wt_path, *extra_worktrees), target_branch, impact_index_path)
			unrelated = [row for row in streak if not (row.get('failed_module') and Path(str(row['failed_module'])).stem in related)]
			timed_stems = {Path(str(row['failed_module'])).stem for row in unrelated if row.get('failed_module')}
			if unrelated and (not cls.__is_repair_worktree(changed, timed_stems)):
				r = cls.__evaluate_unrelated(main_repo, wt_path, branch, unrelated, workers)
		return r
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.land()`
	# @used-by :meth:`test_land_escalation_cross_branch.LandEscalationCrossBranchTests.test_03_r2_batch_worktrees_full_window_and_cross_turn_deleted_repair_recovery()`
	@classmethod
	def run_guarded(cls, main_repo: Path, wt_path: Path, branch: str, *, target_branch: str, workers: int | None, run_fn: Callable[[], dict[str, Any]], ledger_path: Path | None=None, turn_key: str | None=None, extra_fail_fields: dict[str, Any] | None=None, extra_worktrees: Sequence[Path]=(), impact_index_path: Path | None=None) -> dict[str, Any]:
		pre_err = cls.check_preflight(main_repo, wt_path, branch, target_branch=target_branch, workers=workers, ledger_path=ledger_path, turn_key=turn_key, extra_worktrees=extra_worktrees, impact_index_path=impact_index_path)
		if None is not pre_err:
			r: dict[str, Any] = {**pre_err, **(extra_fail_fields or {})}
		else:
			main_head = cls.__git_rev(main_repo, target_branch)
			cand_tree = '+'.join((cls.__git_rev(w, 'HEAD^{tree}') for w in (wt_path, *extra_worktrees)))
			r = run_fn()
			if str(r.get('stage') or '') not in cls.__SKIP_RECORD_STAGES:
				LandAttemptLedger.record(main_repo, worktree=wt_path, extra_worktrees=extra_worktrees, candidate_tree_sha=cand_tree, main_head_sha=main_head, workers=workers, res=r, ledger_path=ledger_path, turn_key=turn_key)
		return r
