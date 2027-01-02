# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
import json
# 2027-01-01
# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
# https://github.com/dmitry-ai/harness/issues/1646
from Df.Harness.Gate.EmergencyBypassRecorder import EmergencyBypassRecorder
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Git.RepoGate import RepoGate
# 2026-12-27
# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1129
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.lib.worktree import dfh_fail_land
class LandTimeoutEscalationSpecification:
	AWAITING_REPAIR_STAGE = 'awaiting_active_repair_worktree'
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	DISJOINT_DURATION_ESCALATION_THRESHOLD = 4
	ESCALATION_STAGE = 'exec1_harness_defect_escalation'
	REPEAT_THRESHOLD = 2
	TRANSIENT_CONTENTION_STAGE = 'transient_host_contention'
	# 2026-12-29
	# "Harden PerTestDurationGate isolated confirmation against single-sample jitter":
	# https://github.com/dmitry-ai/harness/issues/1296
	__REPAIR_PREFIXES = ('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'scripts/Df/Harness/TestRunner/', 'scripts/Df/Harness/Text/Browser/')
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	__SKIP_RECORD_STAGES = frozenset({'awaiting_active_repair_worktree', 'dirty_worktree', 'exec1_harness_defect_escalation', 'lease_timeout', 'queued_pending', 'tdd_parity', 'transient_host_contention', 'worker_slot_timeout'})
	__TRACKED_TEST_STAGES = frozenset({'', 'duration_ratchet', 'tests'})
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__classify_disjoint_result()`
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
	# 2027-01-01
	# "Honor unrestricted CLI policy in LandTimeoutEscalationSpecification preflight":
	# https://github.com/dmitry-ai/harness/issues/1639
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __apply_policy_override(cls, main_repo: Path, res: dict[str, Any] | None, turn_key: str | None) -> dict[str, Any] | None:
		r = res
		if None is not res:
			tk = str(turn_key or '').strip()
			cid = cls.__resolve_turn_cid(main_repo, tk) if tk else None
			if ((not tk) or cid):
				from Df.Harness.Aspect.StageAdapter import StageAdapter
				# 2027-01-01
				# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
				# https://github.com/dmitry-ai/harness/issues/1646
				pol = StageAdapter.resolve_live_policy(main_repo, conversation_id=cid, allow_fallback=False)
				if pol.is_unrestricted_cli():
					r = EmergencyBypassRecorder.record_if_emergency(pol, main_repo, EmergencyBypassRecorder.GATE_LAND_ESCALATION, conversation_id=cid)
		return r
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__collect_scope()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__landed_row_paths()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__sibling_changed_paths()`
	# @used-by tests/61–80/78.py::T78::t6
	@staticmethod
	def __changed_paths(wt_path: Path, target_branch: str) -> list[str]:
		# 2026-12-27
		# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
		# https://github.com/dmitry-ai/harness/issues/1129
		base = WorktreeDiffBaseSpecification(wt_path, target_branch).resolve()
		proc = RepoGate(wt_path).run_read(['diff', '--name-only', f'{base}...HEAD'], check=False)
		return [ln.strip().replace('\\', '/') for ln in proc.stdout.decode('utf-8', errors='replace').splitlines() if ln.strip()] if 0 == proc.returncode else []
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.run_guarded()`
	@classmethod
	def __classify_disjoint_result(cls, main_repo: Path, res: dict[str, Any], entry: dict[str, Any], ctx: tuple[Path, Sequence[Path], str, Path | None, int | None]) -> dict[str, Any]:
		r = res
		if (not bool(res.get('valid'))) and cls.__is_pure_untouched_duration_row(entry):
			wt_path, extra_worktrees, target_branch, ledger_path, workers = ctx
			rows = LandAttemptLedger.read_recent(main_repo, ledger_path=ledger_path, limit=LandAttemptLedger.MAX_ENTRIES)
			target_wts = {Path(w).resolve().as_posix() for w in (wt_path, *extra_worktrees)}
			streak = cls.__active_failure_streak(main_repo, rows, target_wts, target_branch)
			_, related = cls.__collect_scope(main_repo, (wt_path, *extra_worktrees), target_branch)
			unrelated = [row for row in streak if cls.__is_unrelated_row(row, related)]
			dur = [row for row in unrelated if cls.__is_duration_ratchet_row(row)]
			if cls.__is_unrelated_row(entry, related) and cls.REPEAT_THRESHOLD <= len(dur) < cls.DISJOINT_DURATION_ESCALATION_THRESHOLD and None is cls.__escalation_message(unrelated, workers, related):
				r = {**res, 'stage': cls.TRANSIENT_CONTENTION_STAGE}
		return r
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`LandTimeoutEscalationSpecification.__classify_disjoint_result()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	# @used-by tests/1–20/1.py::T1::t4
	@classmethod
	def __collect_scope(cls, main_repo: Path, worktrees: Sequence[Path], target_branch: str) -> tuple[list[str], set[str]]:
		_ = main_repo
		changed_all: list[str] = []
		related_all: set[str] = set()
		for wt in worktrees:
			ch = cls.__changed_paths(wt, target_branch)
			changed_all.extend(ch)
			related_all.update(cls.__related_test_stems(wt, target_branch, ch))
		return (changed_all, related_all)
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__landed_row_paths()`
	@staticmethod
	def __diff_commit_range(main_repo: Path, base_sha: str, head_sha: str) -> list[str]:
		proc = RepoGate(main_repo).run_read(['diff', '--name-only', f'{base_sha}..{head_sha}'], check=False)
		return [ln.strip().replace('\\', '/') for ln in proc.stdout.decode('utf-8', errors='replace').splitlines() if ln.strip()] if 0 == proc.returncode else []
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__classify_disjoint_result()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__evaluate_unrelated()`
	@classmethod
	def __escalation_message(cls, unrelated: list[dict[str, Any]], workers: int | None, related: set[str]) -> str | None:
		prev_w = cls.__prev_timeout_workers(unrelated)
		dur = [row for row in unrelated if cls.__is_duration_ratchet_row(row)]
		hard_n = len(unrelated) - len(dur)
		mods = ', '.join(sorted({m for row in unrelated for m in (cls.__unrelated_modules(row, related) or {'unknown'})})[:4])
		ov = cls.__overlapping_modules(dur, related)
		if isinstance(workers, int) and (not isinstance(workers, bool)) and None is not prev_w and workers < prev_w:
			r: str | None = f'EXEC-1 escalation: worker downgrade ({prev_w} -> {workers}) blocked after unrelated timeout ({mods}); repair the Harness defect in a separate worktree and run install-global'
		elif cls.REPEAT_THRESHOLD <= hard_n:
			r = f'EXEC-1 escalation: {hard_n} repeated unrelated land test failures ({mods}); repair the Harness defect in a separate worktree and run install-global'
		elif ov:
			r = f"EXEC-1 escalation: repeated overlapping duration_ratchet failures ({', '.join(ov[:4])}); repair the Harness defect in a separate worktree and run install-global"
		elif cls.DISJOINT_DURATION_ESCALATION_THRESHOLD <= len(dur):
			r = f'EXEC-1 escalation: {len(dur)} consecutive disjoint untouched duration_ratchet failures ({mods}); repair PerTestDurationGate or TestRunner in a separate worktree and run install-global'
		else:
			r = None
		return r
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@staticmethod
	def __evaluate_unrelated(main_repo: Path, wt_path: Path, branch: str, unrelated: list[dict[str, Any]], ctx: tuple[int | None, set[str]]) -> dict[str, Any] | None:
		# 2027-01-01
		# "Require module overlap for untouched duration_ratchet landing escalation":
		# https://github.com/dmitry-ai/harness/issues/1636
		msg = LandTimeoutEscalationSpecification.__escalation_message(unrelated, ctx[0], ctx[1])
		return dfh_fail_land(main_repo, wt_path, branch, LandTimeoutEscalationSpecification.ESCALATION_STAGE, msg) if None is not msg else None
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# @used-by :meth:`LandTimeoutEscalationSpecification.__sibling_wait_or_err()`
	@classmethod
	def __find_active_sibling_repair(cls, main_repo: Path, excluded: set[str], timed_stems: set[str], target_branch: str) -> tuple[Path, str] | None:
		r: tuple[Path, str] | None = None
		for sib_path, sib_br in cls.__list_linked_worktrees(main_repo):
			norm = sib_path.resolve().as_posix()
			if norm in excluded or (not sib_path.is_dir()):
				continue
			# 2027-01-02
			# "Replace ACTIVE_REPAIR_TTL_SECONDS with owner passport and LivenessProbe in LandTimeoutEscalationSpecification (Slice S6)":
			# https://github.com/dmitry-ai/harness/issues/1689
			if cls.__sibling_owner_is_live(main_repo, sib_path):
				paths = cls.__sibling_changed_paths(sib_path, target_branch)
				if paths and cls.__is_repair_worktree(paths, timed_stems):
					r = (sib_path, sib_br)
					break
		return r
	# @used-by :meth:`LandTimeoutEscalationSpecification.run_guarded()`
	@staticmethod
	def __git_rev(repo: Path, rev: str) -> str:
		proc = RepoGate(repo).run_read(['rev-parse', '--verify', rev], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__classify_disjoint_result()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__escalation_message()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_pure_untouched_duration_row()`
	@classmethod
	def __is_duration_ratchet_row(cls, row: dict[str, Any]) -> bool:
		return 'duration_ratchet' == str(row.get('stage') or '').strip() and (not bool(row.get('timed_out'))) and (not bool(row.get('timeout_signature'))) and bool(cls.__row_failed_modules(row))
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__classify_disjoint_result()`
	@classmethod
	def __is_pure_untouched_duration_row(cls, row: dict[str, Any]) -> bool:
		return cls.__is_duration_ratchet_row(row) and (not bool(row.get('has_touched_breaches')))
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__active_failure_streak()`
	@classmethod
	def __is_repair_landing(cls, main_repo: Path, row: dict[str, Any], streak: list[dict[str, Any]], target_branch: str) -> bool:
		r = False
		if streak and bool(row.get('landed')):
			files = cls.__landed_row_paths(main_repo, row, target_branch)
			# 2027-01-01
			# "Require module overlap for untouched duration_ratchet landing escalation":
			# https://github.com/dmitry-ai/harness/issues/1636
			stems = {m for it in streak for m in cls.__row_failed_modules(it)}
			r = bool(files) and cls.__is_repair_worktree(files, stems)
		return r
	# @used-by :meth:`LandTimeoutEscalationSpecification.__find_active_sibling_repair()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_repair_landing()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	# @used-by tests/1–20/4.py::T4::t13
	@classmethod
	def __is_repair_worktree(cls, changed: list[str], timed_out_stems: set[str]) -> bool:
		return any((p.startswith(cls.__REPAIR_PREFIXES) or Path(p).stem in timed_out_stems or any((Path(p).stem in m for m in timed_out_stems if 3 <= len(Path(p).stem))) for p in changed))
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__active_failure_streak()`
	@classmethod
	def __is_trackable_test_failure(cls, row: dict[str, Any]) -> bool:
		stage = str(row.get('stage') or '').strip()
		# 2026-12-29
		# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
		# https://github.com/dmitry-ai/harness/issues/1272
		return bool(row.get('timed_out')) or bool(row.get('timeout_signature')) or 'duration_ratchet' == stage or (stage in cls.__TRACKED_TEST_STAGES and bool(cls.__row_failed_modules(row)))
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__classify_disjoint_result()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __is_unrelated_row(cls, row: dict[str, Any], related: set[str]) -> bool:
		mods = cls.__row_failed_modules(row)
		return not (mods and mods <= related)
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
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# @used-by :meth:`LandTimeoutEscalationSpecification.__find_active_sibling_repair()`
	@staticmethod
	def __list_linked_worktrees(main_repo: Path) -> list[tuple[Path, str]]:
		proc = RepoGate(main_repo).run_read(['worktree', 'list', '--porcelain'], check=False)
		out: list[tuple[Path, str]] = []
		if 0 == proc.returncode:
			cur_p: Path | None = None
			cur_br = ''
			for ln in proc.stdout.decode('utf-8', errors='replace').splitlines():
				if ln.startswith('worktree '):
					if None is not cur_p:
						out.append((cur_p, cur_br))
					cur_p, cur_br = (Path(ln[9:].strip()), '')
				elif ln.startswith('branch refs/heads/'):
					cur_br = ln[18:].strip()
			if None is not cur_p:
				out.append((cur_p, cur_br))
		return out
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__escalation_message()`
	@classmethod
	def __overlapping_modules(cls, rows: list[dict[str, Any]], related: set[str]) -> list[str]:
		counts: dict[str, int] = {}
		for row in rows:
			for stem in cls.__unrelated_modules(row, related):
				counts[stem] = counts.get(stem, 0) + 1
		return sorted((stem for stem, cnt in counts.items() if cls.REPEAT_THRESHOLD <= cnt))
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__escalation_message()`
	@staticmethod
	def __prev_timeout_workers(unrelated: list[dict[str, Any]]) -> int | None:
		return max((int(row['workers']) for row in unrelated if (bool(row.get('timed_out')) or bool(row.get('timeout_signature'))) and isinstance(row.get('workers'), int) and (not isinstance(row.get('workers'), bool))), default=None)
	# 2027-01-02
	# "Replace ACTIVE_REPAIR_TTL_SECONDS with owner passport and LivenessProbe in LandTimeoutEscalationSpecification (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1689
	# @used-by :meth:`LandTimeoutEscalationSpecification.__resolve_turn_cid()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__sibling_owner_is_live()`
	@staticmethod
	def __read_turn_doc(main_repo: Path, turn_key: str) -> dict[str, Any] | None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		res = Path(main_repo).resolve()
		tdir = StageAdapter.turns_dir_for_root(RepoOwnerResolver.resolve_repo_owner(res, allow_registry_scan=False, standalone_fallback=False) or res)
		sf = tdir / f'{turn_key}.json' if None is not tdir else None
		try:
			doc = json.loads(sf.read_text(encoding='utf-8')) if None is not sf and sf.is_file() and (not sf.is_symlink()) else None
		except (OSError, ValueError):
			doc = None
		return doc if isinstance(doc, dict) else None
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`LandTimeoutEscalationSpecification.__collect_scope()`
	# @used-by tests/1–20/1.py::T1::t4
	@staticmethod
	def __related_test_stems(wt_path: Path, target_branch: str, changed: list[str]) -> set[str]:
		stems = {Path(p).stem for p in changed if p.startswith('tests/') and p.endswith('.py')}
		prod_py = [p for p in changed if p.endswith('.py') and (not p.startswith('tests/'))]
		if prod_py:
			# 2026-12-27
			# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
			# https://github.com/dmitry-ai/harness/issues/1129
			base = WorktreeDiffBaseSpecification(wt_path, target_branch).resolve()
			stems.update((p.stem for p in DiffCoverage.select_targeted_test_modules(wt_path, prod_py, base_ref=base, include_working_tree=False)))
		return stems
	# 2027-01-01
	# "Honor unrestricted CLI policy in LandTimeoutEscalationSpecification preflight":
	# https://github.com/dmitry-ai/harness/issues/1639
	# @used-by :meth:`LandTimeoutEscalationSpecification.__apply_policy_override()`
	@staticmethod
	def __resolve_turn_cid(main_repo: Path, turn_key: str) -> str | None:
		# 2027-01-02
		# "Replace ACTIVE_REPAIR_TTL_SECONDS with owner passport and LivenessProbe in LandTimeoutEscalationSpecification (Slice S6)":
		# https://github.com/dmitry-ai/harness/issues/1689
		doc = LandTimeoutEscalationSpecification.__read_turn_doc(main_repo, turn_key)
		return str(doc.get('actor_conversation_id') or doc.get('conversation_id') or '').strip() or None if isinstance(doc, dict) else None
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_duration_ratchet_row()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_repair_landing()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_trackable_test_failure()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__is_unrelated_row()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__unrelated_modules()`
	@staticmethod
	def __row_failed_modules(row: dict[str, Any]) -> set[str]:
		raw = row.get('failed_modules')
		if isinstance(raw, (list, tuple)) and raw:
			r = {Path(str(m).strip()).stem for m in raw if str(m).strip()}
		elif row.get('failed_module'):
			r = {Path(str(row['failed_module']).strip()).stem}
		else:
			r = set()
		return {s for s in r if s}
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandTimeoutEscalationSpecification.__active_failure_streak()`
	@staticmethod
	def __row_worktrees(row: dict[str, Any]) -> set[str]:
		raw = (*(row.get('worktrees') or ()), row.get('worktree'))
		return {Path(str(w)).resolve().as_posix() for w in raw if isinstance(w, (str, Path)) and str(w).strip()}
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# @used-by :meth:`LandTimeoutEscalationSpecification.__find_active_sibling_repair()`
	@classmethod
	def __sibling_changed_paths(cls, wt_path: Path, target_branch: str) -> list[str]:
		committed = cls.__changed_paths(wt_path, target_branch)
		proc = RepoGate(wt_path).run_read(['status', '--porcelain'], check=False)
		raw_st = proc.stdout.decode('utf-8', errors='replace').splitlines() if 0 == proc.returncode else ()
		dirty = [ln[3:].split(' -> ')[-1].strip().strip('"').replace('\\', '/') for ln in raw_st if 3 < len(ln)]
		return list(dict.fromkeys((*committed, *(p for p in dirty if p))))
	# 2027-01-02
	# "Replace ACTIVE_REPAIR_TTL_SECONDS with owner passport and LivenessProbe in LandTimeoutEscalationSpecification (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1689
	# @used-by :meth:`LandTimeoutEscalationSpecification.__find_active_sibling_repair()`
	@classmethod
	def __sibling_owner_is_live(cls, main_repo: Path, sib_path: Path) -> bool:
		r = False
		own_f = sib_path / '.harness-owner.json'
		try:
			own = json.loads(own_f.read_text(encoding='utf-8')) if own_f.is_file() and (not own_f.is_symlink()) else None
		except (OSError, ValueError):
			own = None
		tk = str(own.get('owner_turn_key') or '').strip() if isinstance(own, dict) else ''
		tdoc = cls.__read_turn_doc(main_repo, tk) if tk else None
		if isinstance(tdoc, dict) and 'open' == tdoc.get('status'):
			cid = str(tdoc.get('actor_conversation_id') or tdoc.get('conversation_id') or own.get('owner_conversation_id') or '').strip()
			plat = str(tdoc.get('platform') or own.get('platform') or '').strip().lower()
			if (not cid) or plat not in ('antigravity', 'opencode'):
				r = True
			else:
				from Df.Harness.Journal.LivenessProbe import LivenessProbe
				r = LivenessProbe.STATE_MISSING_OR_KILLED != LivenessProbe.classify_platform_liveness({**own, **tdoc, 'platform': plat}, cid)
		return r
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# 2027-01-01
	# "Honor unrestricted CLI policy in LandTimeoutEscalationSpecification preflight":
	# https://github.com/dmitry-ai/harness/issues/1639
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __sibling_wait_or_err(cls, main_repo: Path, wt_path: Path, branch: str, ctx: tuple[dict[str, Any], set[str], set[str], str]) -> dict[str, Any]:
		err, target_wts, timed_stems, target_branch = ctx
		excluded = target_wts | {Path(main_repo).resolve().as_posix()}
		sib = cls.__find_active_sibling_repair(main_repo, excluded, timed_stems, target_branch)
		if None is sib:
			r = err
		else:
			sib_p, sib_br = sib
			msg = f'Active sibling repair worktree ({sib_br or sib_p.name}) already repairing failing stem(s); awaiting main advance'
			r = {**dfh_fail_land(main_repo, wt_path, branch, cls.AWAITING_REPAIR_STAGE, msg), 'active_repair_branch': sib_br or None, 'active_repair_worktree': sib_p.as_posix()}
		return r
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandTimeoutEscalationSpecification.__escalation_message()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.__overlapping_modules()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.check_preflight()`
	@classmethod
	def __unrelated_modules(cls, row: dict[str, Any], related: set[str]) -> set[str]:
		return cls.__row_failed_modules(row) - related
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__preflight()`
	# @used-by :meth:`LandTimeoutEscalationSpecification.run_guarded()`
	# @used-by tests/121–140/135.py::T135::t11
	# @used-by tests/181–200/182.py::T182::t15
	# @used-by tests/181–200/182.py::T182::t16
	# @used-by tests/181–200/182.py::T182::t17
	# @used-by tests/181–200/182.py::T182::t18
	# @used-by tests/181–200/182.py::T182::t5
	# @used-by tests/181–200/182.py::T182::t6
	# @used-by tests/241–260/251.py::T251::t2
	# @used-by tests/241–260/259.py::T259::t6
	@classmethod
	def check_preflight(cls, main_repo: Path, wt_path: Path, branch: str, *, target_branch: str, workers: int | None, ledger_path: Path | None=None, turn_key: str | None=None, extra_worktrees: Sequence[Path]=()) -> dict[str, Any] | None:
		rows = LandAttemptLedger.read_recent(main_repo, ledger_path=ledger_path, limit=LandAttemptLedger.MAX_ENTRIES)
		target_wts = {Path(w).resolve().as_posix() for w in (wt_path, *extra_worktrees)}
		streak = cls.__active_failure_streak(main_repo, rows, target_wts, target_branch)
		r: dict[str, Any] | None = None
		if streak:
			changed, related = cls.__collect_scope(main_repo, (wt_path, *extra_worktrees), target_branch)
			# 2027-01-01
			# "Require module overlap for untouched duration_ratchet landing escalation":
			# https://github.com/dmitry-ai/harness/issues/1636
			unrelated = [row for row in streak if cls.__is_unrelated_row(row, related)]
			timed_stems = {m for row in unrelated for m in cls.__unrelated_modules(row, related)}
			if unrelated and (not cls.__is_repair_worktree(changed, timed_stems)):
				r = cls.__evaluate_unrelated(main_repo, wt_path, branch, unrelated, (workers, related))
				# 2027-01-01
				# "Honor unrestricted CLI policy in LandTimeoutEscalationSpecification preflight":
				# https://github.com/dmitry-ai/harness/issues/1639
				r = cls.__apply_policy_override(main_repo, r, turn_key)
				if None is not r:
					r = cls.__sibling_wait_or_err(main_repo, wt_path, branch, (r, target_wts, timed_stems, target_branch))
		return r
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.land_single_under_lease()`
	# @used-by tests/121–140/135.py::T135::t10
	# @used-by tests/121–140/139.py::T139::t6
	# @used-by tests/181–200/182.py::T182::t15
	# @used-by tests/181–200/182.py::T182::t16
	# @used-by tests/181–200/182.py::T182::t17
	# @used-by tests/181–200/182.py::T182::t5
	# @used-by tests/181–200/182.py::T182::t6
	@classmethod
	def run_guarded(cls, main_repo: Path, wt_path: Path, branch: str, *, target_branch: str, workers: int | None, run_fn: Callable[[], dict[str, Any]], ledger_path: Path | None=None, turn_key: str | None=None, extra_fail_fields: dict[str, Any] | None=None, extra_worktrees: Sequence[Path]=()) -> dict[str, Any]:
		pre_err = cls.check_preflight(main_repo, wt_path, branch, target_branch=target_branch, workers=workers, ledger_path=ledger_path, turn_key=turn_key, extra_worktrees=extra_worktrees)
		if None is not pre_err:
			r: dict[str, Any] = {**pre_err, **(extra_fail_fields or {})}
		else:
			main_head = cls.__git_rev(main_repo, target_branch)
			cand_tree = '+'.join((cls.__git_rev(w, 'HEAD^{tree}') for w in (wt_path, *extra_worktrees)))
			r = run_fn()
			if str(r.get('stage') or '') not in cls.__SKIP_RECORD_STAGES:
				entry = LandAttemptLedger.record(main_repo, worktree=wt_path, extra_worktrees=extra_worktrees, candidate_tree_sha=cand_tree, main_head_sha=main_head, workers=workers, res=r, ledger_path=ledger_path, turn_key=turn_key)
				# 2027-01-01
				# "Require module overlap for untouched duration_ratchet landing escalation":
				# https://github.com/dmitry-ai/harness/issues/1636
				r = cls.__classify_disjoint_result(main_repo, r, entry, (wt_path, extra_worktrees, target_branch, ledger_path, workers))
		return r
