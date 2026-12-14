# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class ReceiptEventAdapter:
	# @used-by :meth:`ReceiptEventAdapter.load_tdd_receipts()`
	@staticmethod
	def __dedup_tdd_receipts(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
		by_rid: dict[str, dict[str, Any]] = {}
		out: list[dict[str, Any]] = []
		for rec in rows:
			rid = str(rec.get('run_id') or '').strip()
			if not rid:
				out.append(rec)
			elif rid not in by_rid or 'watchdog' == by_rid[rid].get('runner'):
				by_rid[rid] = rec
		out.extend(by_rid.values())
		out.sort(key=lambda item: str(item.get('ts') or ''))
		return out
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __issue_action_key(ev: Mapping[str, Any]) -> tuple[str, str, int | None, str]:
		num = ev.get('number')
		num_i = int(num) if isinstance(num, int) and (not isinstance(num, bool)) else None
		return (str(ev.get('action') or '').strip().lower(), str(ev.get('repo') or '').strip().lower(), num_i, str(ev.get('state') or '').strip().lower())
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __project_issue_receipt(rec: Mapping[str, Any], step: int, sub_step: int | None=None) -> dict[str, Any] | None:
		act, repo, num = (str(rec.get('action') or '').strip().lower(), str(rec.get('repo') or '').strip(), rec.get('number'))
		r: dict[str, Any] | None = None
		if act and repo and isinstance(num, int) and (not isinstance(num, bool)) and 0 == int(rec.get('exit_code', 0)):
			ev: dict[str, Any] = {'kind': 'issue_action', 'step': int(step), 'action': act, 'repo': repo, 'number': int(num), 'url': str(rec.get('url') or f'https://github.com/{repo}/issues/{int(num)}'), 'state': rec.get('state'), 'from_receipt': True}
			pnum = rec.get('parent_number')
			if isinstance(pnum, int) and (not isinstance(pnum, bool)):
				ev['parent_number'] = int(pnum)
			if None is not sub_step:
				ev['sub_step'] = int(sub_step)
			actor = str(rec.get('actor_conversation_id') or '').strip()
			prim = str(rec.get('conversation_id') or '').strip()
			if actor and prim and actor.lower() != prim.lower():
				ev['subagent_id'] = actor
			r = ev
		return r
	# @used-by :meth:`ReceiptEventAdapter.__project_tdd_receipt()`
	@staticmethod
	def __project_test_run(rec: Mapping[str, Any], step: int, sub_step: int) -> dict[str, Any]:
		rc = int(rec.get('exit_code', 1))
		passed, failed = (rec.get('passed'), rec.get('failed'))
		if isinstance(passed, int) or isinstance(failed, int):
			p_cnt, f_cnt = (int(passed or 0), int(failed or 0))
			is_pass = (0 == rc) and (0 == f_cnt) and (0 < p_cnt or None is passed)
			is_fail = (0 != rc) and (5 != rc) and (0 < f_cnt or 0 == p_cnt)
		else:
			is_pass = (0 == rc) and (not bool(rec.get('timed_out')))
			is_fail = (0 != rc) and (5 != rc)
		is_full = bool(rec.get('is_full_suite'))
		targets = [str(t) for t in (rec.get('targets') or ()) if str(t).strip()]
		cmd_s = str(rec.get('command_text') or ' '.join((str(a) for a in (rec.get('argv') or ()))) or str(rec.get('runner') or 'test'))
		return {'cmd': cmd_s, 'commit_scope': None, 'cwd': str(rec.get('scope_root') or ''), 'from_receipt': True, 'is_git_commit': False, 'kind': 'command', 'outcome': {'exit_code': rc, 'has_fail_log': is_fail, 'is_failure': is_fail, 'is_pass': is_pass, 'status': 'pass' if is_pass else ('fail' if is_fail else 'unknown')}, 'step': int(step), 'sub_step': int(sub_step), 'test_info': {'has_ordinary_test': True, 'has_worktree_land': False, 'is_full_suite': is_full, 'is_test_cmd': True, 'ordinary_full_suite': is_full, 'rigged_failure': False, 'target_paths': targets, 'worktree_land_only': False}}
	# @used-by :meth:`ReceiptEventAdapter.merge_tdd_events()`
	@classmethod
	def __project_tdd_receipt(cls, rec: Mapping[str, Any], step: int, sub_step: int) -> dict[str, Any] | None:
		kind = str(rec.get('kind') or '')
		if 'worktree_land' == kind:
			r: dict[str, Any] | None = cls.__project_worktree_land(rec, step, sub_step)
		elif 'test_run' == kind:
			r = cls.__project_test_run(rec, step, sub_step)
		else:
			r = None
		if None is not r:
			actor = str(rec.get('actor_conversation_id') or '').strip()
			prim = str(rec.get('conversation_id') or '').strip()
			if actor and prim and actor.lower() != prim.lower():
				r['subagent_id'] = actor
		return r
	# @used-by :meth:`ReceiptEventAdapter.__project_tdd_receipt()`
	@staticmethod
	def __project_worktree_land(rec: Mapping[str, Any], step: int, sub_step: int) -> dict[str, Any]:
		ok = bool(rec.get('ok')) and 0 == int(rec.get('exit_code', 0))
		main_r, wt_p = (str(rec.get('main_repo') or ''), str(rec.get('worktree_path') or ''))
		targets = [t for t in (wt_p, main_r) if t]
		return {'cmd': f'harness.py worktree-land {wt_p or main_r}', 'commit_scope': None, 'cwd': main_r or wt_p, 'from_receipt': True, 'is_git_commit': False, 'kind': 'command', 'outcome': {'exit_code': 0 if ok else 1, 'has_fail_log': not ok, 'is_failure': not ok, 'is_pass': ok, 'status': 'pass' if ok else 'fail', 'worktree_land_failed': not ok, 'worktree_land_full_green': ok, 'worktree_land_main_repo': main_r or None}, 'step': int(step), 'sub_step': int(sub_step), 'test_info': {'has_ordinary_test': False, 'has_worktree_land': True, 'is_full_suite': True, 'is_test_cmd': True, 'ordinary_full_suite': False, 'rigged_failure': False, 'target_paths': targets, 'worktree_land_only': True}}
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	# @used-by :meth:`ReceiptEventAdapter.merge_tdd_events()`
	@staticmethod
	def __resolve_step_for_receipt(rec_ts: float | None, step_ts_pairs: list[tuple[int, float]], default_step: int) -> int:
		r = default_step
		if None is not rec_ts and step_ts_pairs:
			earlier = [st for st, ts in step_ts_pairs if ts <= rec_ts]
			if earlier:
				r = earlier[-1]
			else:
				r = max(0, step_ts_pairs[0][0] - 1)
		return r
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	# @used-by :meth:`ReceiptEventAdapter.merge_tdd_events()`
	@staticmethod
	def __sorted_step_ts(step_timestamps: Mapping[Any, Any] | None) -> list[tuple[int, float]]:
		pairs: list[tuple[int, float]] = []
		for k, v in (step_timestamps or {}).items():
			ts = ExecutionReceiptRepository.parse_iso_ts(v)
			if None is not ts:
				try:
					pairs.append((int(k), ts))
				except (TypeError, ValueError):
					continue
		pairs.sort(key=lambda item: (item[1], item[0]))
		return pairs
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.extract_antigravity_events()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_06_f2_receipt_cache_invalidates_when_backup_file_changes()`
	@staticmethod
	def load_issue_receipts(*, target_path: Path | None=None, turns_dir: Path | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, turn_key: str | None=None, start_ts: str | float | None=None, end_ts: str | float | None=None) -> list[dict[str, Any]]:
		if not (conversation_id or actor_conversation_id or turn_key):
			r: list[dict[str, Any]] = []
		else:
			r = ExecutionReceiptRepository.query(turns_dir=turns_dir, target_path=target_path, kind='issue_action', conversation_id=conversation_id, actor_conversation_id=actor_conversation_id, turn_key=turn_key, start_ts=start_ts, end_ts=end_ts)
		return r
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_tdd_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__merge_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__extract_events()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append()`
	@classmethod
	def load_tdd_receipts(cls, *, target_path: Path | None=None, turns_dir: Path | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, turn_key: str | None=None, start_ts: str | float | None=None, end_ts: str | float | None=None) -> list[dict[str, Any]]:
		if not (conversation_id or actor_conversation_id or turn_key):
			r: list[dict[str, Any]] = []
		else:
			# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
			rows = ExecutionReceiptRepository.query(turns_dir=turns_dir, target_path=target_path, kinds=('test_run', 'worktree_land'), conversation_id=conversation_id, actor_conversation_id=actor_conversation_id, turn_key=turn_key, start_ts=start_ts, end_ts=end_ts)
			r = cls.__dedup_tdd_receipts(rows)
		return r
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.extract_antigravity_events()`
	@classmethod
	def merge_issue_first_events(cls, events: Sequence[dict[str, Any]], receipts: Sequence[Mapping[str, Any]], *, step_timestamps: Mapping[Any, Any] | None=None, has_run_command: bool=True, default_step: int=0) -> list[dict[str, Any]]:
		merged = list(events or ())
		if receipts and has_run_command:
			seen = {cls.__issue_action_key(ev) for ev in merged if 'issue_action' == ev.get('kind')}
			ts_pairs = cls.__sorted_step_ts(step_timestamps)
			for rec in receipts:
				key = cls.__issue_action_key(rec)
				if key not in seen:
					rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
					step = cls.__resolve_step_for_receipt(rec_ts, ts_pairs, default_step)
					ev = cls.__project_issue_receipt(rec, step)
					if None is not ev:
						seen.add(key)
						merged.append(ev)
			merged.sort(key=lambda item: (int(item.get('step', 0)), int(item.get('sub_step', -1)), 0 if 'issue_action' == item.get('kind') else 1))
		return merged
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_tdd_status()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._merge_oc_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__merge_receipts()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__extract_events()`
	@classmethod
	def merge_tdd_events(cls, events: Sequence[dict[str, Any]], receipts: Sequence[Mapping[str, Any]], *, step_timestamps: Mapping[Any, Any] | None=None, has_run_command: bool=True, default_step: int=0) -> list[dict[str, Any]]:
		merged = list(events or ())
		if receipts and has_run_command:
			ts_pairs = cls.__sorted_step_ts(step_timestamps)
			for idx, rec in enumerate(receipts):
				rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
				step = cls.__resolve_step_for_receipt(rec_ts, ts_pairs, default_step)
				ev = cls.__project_tdd_receipt(rec, step, 900 + idx)
				if None is not ev:
					merged.append(ev)
		return merged
