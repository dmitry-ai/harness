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
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from Df.Harness.lib.worktree import dfh_fail_land
class LandTimeoutEscalationSpecification:
	ESCALATION_STAGE = 'exec1_harness_defect_escalation'
	REPEAT_THRESHOLD = 2
	__REPAIR_PREFIXES = ('scripts/Df/Harness/TestRunner/', 'scripts/Df/Harness/Text/Browser/')
	__SKIP_RECORD_STAGES = frozenset({'dirty_worktree', 'exec1_harness_defect_escalation', 'lease_timeout', 'tdd_parity'})
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@staticmethod
	def __active_timeout_streak(rows: list[dict[str, Any]], main_head: str) -> list[dict[str, Any]]:
		tail: list[dict[str, Any]] = []
		for row in reversed(rows):
			if bool(row.get('valid')):
				break
			if (not main_head) or (not row.get('main_head_sha')) or main_head == str(row.get('main_head_sha')):
				if bool(row.get('timed_out')) or bool(row.get('timeout_signature')):
					tail.append(row)
		tail.reverse()
		return tail
	# @used-by :meth:`LandTimeoutEscalationSpecification.__collect_scope()`
	@staticmethod
	def __changed_paths(wt_path: Path, target_branch: str) -> list[str]:
		proc = RepoGate(wt_path).run_read(['diff', '--name-only', f'{target_branch}..HEAD'], check=False)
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
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@staticmethod
	def __evaluate_unrelated(main_repo: Path, wt_path: Path, branch: str, unrelated: list[dict[str, Any]], workers: int | None) -> dict[str, Any] | None:
		prev_w = max((int(r['workers']) for r in unrelated if isinstance(r.get('workers'), int) and (not isinstance(r.get('workers'), bool))), default=None)
		mods = ', '.join(sorted({str(r.get('failed_module') or 'unknown') for r in unrelated})[:4])
		if isinstance(workers, int) and (not isinstance(workers, bool)) and None is not prev_w and workers < prev_w:
			msg = f'EXEC-1 escalation: worker downgrade ({prev_w} -> {workers}) blocked after unrelated timeout ({mods}); repair the Harness defect in a separate worktree and run install-global'
			r: dict[str, Any] | None = dfh_fail_land(main_repo, wt_path, branch, LandTimeoutEscalationSpecification.ESCALATION_STAGE, msg)
		elif LandTimeoutEscalationSpecification.REPEAT_THRESHOLD <= len(unrelated):
			msg = f'EXEC-1 escalation: {len(unrelated)} repeated unrelated land timeouts ({mods}); repair the Harness defect in a separate worktree and run install-global'
			r = dfh_fail_land(main_repo, wt_path, branch, LandTimeoutEscalationSpecification.ESCALATION_STAGE, msg)
		else:
			r = None
		return r
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.run_guarded()`
	@staticmethod
	def __git_rev(repo: Path, rev: str) -> str:
		proc = RepoGate(repo).run_read(['rev-parse', '--verify', rev], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __is_repair_worktree(cls, changed: list[str], timed_out_stems: set[str]) -> bool:
		return any((p.startswith(cls.__REPAIR_PREFIXES) or Path(p).stem in timed_out_stems or any((Path(p).stem in m for m in timed_out_stems if 3 <= len(Path(p).stem))) for p in changed))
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
	# @used-by :meth:`LandTimeoutEscalationSpecification.run_guarded()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_02_escalation_blocks_repeat_unrelated_timeout_and_worker_downgrade_but_allows_related_and_repair()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
	@classmethod
	def check_preflight(cls, main_repo: Path, wt_path: Path, branch: str, *, target_branch: str, workers: int | None, ledger_path: Path | None=None, turn_key: str | None=None, extra_worktrees: Sequence[Path]=(), impact_index_path: Path | None=None) -> dict[str, Any] | None:
		main_head = cls.__git_rev(main_repo, target_branch)
		rows = LandAttemptLedger.read_recent(main_repo, ledger_path=ledger_path, turn_key=turn_key)
		streak = cls.__active_timeout_streak(rows, main_head)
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
				LandAttemptLedger.record(main_repo, worktree=wt_path, candidate_tree_sha=cand_tree, main_head_sha=main_head, workers=workers, res=r, ledger_path=ledger_path, turn_key=turn_key)
		return r
